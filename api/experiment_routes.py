"""Quantum experiments page: recorded benchmark results, and live runs.

Recorded results are read from results/. A live run solves one case again on
Qiskit Aer while the page watches. An IBM run needs a signed-in team member and
IBM_QUANTUM_TOKEN in .env. Nothing here invents a result: what is missing is
reported as missing.
"""

import asyncio
import json
import threading
import uuid
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api.approver_auth import signed_in_role
from experiments import store
from experiments.compare import KEY_METRIC, latest, rows, summarise
from experiments.problems import GOAL_INFO, SIZES
from experiments.quantum import LEARNING_ROUNDS, SHOTS, now, total_variation, versions

router = APIRouter(prefix="/api/experiments")
Goal = Literal["kpi", "routing", "placement", "spectrum"]
LIVE_DIR = store.ROOT.parent / "live_runs"
PQC_DIR = store.ROOT.parent / "pqc"
RUN_PARTS = ("run_id", "backend", "backend_name", "status", "started_at", "seed", "learning", "circuit", "timing", "result", "counts", "method", "ibm",
             "versions", "problem_hash", "ideal_success_probability", "distribution_distance")


def _json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _stamp() -> tuple:
    """Changes when results change, so finished work shows up without a restart."""
    watched = [store.ROOT / "summary.json", *store.ROOT.glob("shots_*/run_manifest.json"), *store.ROOT.glob("references/*/*/*.json")]
    return tuple(sorted((str(p), p.stat().st_mtime_ns) for p in watched if p.is_file()))


@lru_cache(maxsize=1)
def _table(stamp: tuple) -> tuple[list[dict], dict, dict]:
    newest = latest()
    table = rows(newest=newest)
    return table, summarise(table=table), newest


def _pqc() -> dict | None:
    files = sorted(PQC_DIR.glob("pqc_*.json"))
    if not files:
        return None
    record = _json(files[-1])
    return {**record, "file": files[-1].name, "attacks": [{k: v for k, v in a.items() if k != "output"} for a in record["attacks"]]}


@router.get("/overview")
def overview():
    inventory = _json(store.ROOT / "inventory.json")
    if inventory is None:
        return {"ready": False, "message": "No benchmark has been run yet. Run python -m scripts.run_quantum_benchmarks inventory, references and aer.", "goals": GOAL_INFO}
    status = _json(store.ROOT / "ibm_status.json") or {}
    protocol = _json(store.ROOT / "protocol.json") or {}
    return {
        "ready": True, "goals": GOAL_INFO, "qubits": list(SIZES), "shots": list(SHOTS), "learning_rounds": LEARNING_ROUNDS, "key_metric": {g: m[0] for g, m in KEY_METRIC.items()},
        "inventory": inventory, "summary": _table(_stamp())[1], "protocol": {k: protocol.get(k) for k in ("written_at", "meaning_of_256_512_1024", "ibm_rule", "equal_answer_tolerance_pct_of_range", "method")},
        "ibm": {**{k: status.get(k) for k in ("checked_at", "key_present", "circuits_waiting", "estimated_quantum_seconds", "window_seconds", "fits_window", "backend", "problem")},
                "pending": len(status.get("pending_cases", []))},
        "jobs": [{k: job.get(k) for k in ("job_id", "backend_name", "shots", "status", "submitted_at", "queue_seconds", "execution_seconds", "quantum_seconds")} | {"circuits": len(job["cases"])}
                 for job in sorted(map(_json, (store.ROOT / "ibm_jobs").glob("*.json")), key=lambda j: j["submitted_at"])],
        "forecast": _json(store.ROOT / "forecast.json"), "pqc": _pqc(), "versions": versions(),
    }


@router.get("/matrix")
def matrix():
    keep = ("goal", "dataset", "qubits", "shots", "aer_run", "ibm_run", "aer_success_probability", "ibm_success_probability", "aer_gap_pct", "ibm_gap_pct",
            "aer_equals_exact", "ibm_equals_exact", "ai_gap_pct", "ai_equals_exact", "random_success_probability")
    return [{k: row.get(k) for k in keep} for row in _table(_stamp())[0]]


@router.get("/case")
def case(goal: Goal, dataset: str = Query(max_length=80), qubits: int = Query(), shots: int = Query()):
    reference = next((r for r in map(_json, (store.ROOT / "references" / goal).glob(f"*/q{qubits:02d}.json")) if r["dataset"] == dataset), None) if qubits in SIZES else None
    if reference is None or shots not in SHOTS:
        raise HTTPException(status_code=404, detail="Unknown experiment. Choose a sheet, 9 or 12 qubits and 256, 512 or 1024 shots.")
    newest = _table(_stamp())[2]
    found = {name: newest.get((goal, dataset, qubits, shots, name), (None, None))[1] for name in ("aer", "ibm")}
    found["noise_model"] = _json(store.ROOT / "rehearsal" / f"{goal}_{dataset}_q{qubits:02d}_s{shots}_noise_model.json")
    runs = {name: run and {k: run.get(k) for k in RUN_PARTS} for name, run in found.items()}
    distance = total_variation(found["aer"]["counts"], found["ibm"]["counts"]) if found["aer"] and found["ibm"] else None
    return {"reference": reference, "scene": _json(store.scene_path(goal, dataset, qubits)), "runs": runs, "distribution_distance": distance, "key_metric": KEY_METRIC[goal][0]}


@router.get("/export")
def export():
    path = store.ROOT / "summary.csv"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No summary yet.")
    return FileResponse(path, media_type="text/csv", filename="signal_warriors_quantum_benchmarks.csv")


# ---------- live runs ----------
class LiveRequest(BaseModel):
    goal: Goal
    dataset: str
    qubits: Literal[9, 12]
    shots: Literal[256, 512, 1024]
    backend: Literal["aer", "ibm"] = "aer"


_live: dict[str, dict] = {}
_one_at_a_time = threading.Lock()


@lru_cache(maxsize=1)
def _samples() -> dict:
    from experiments.workbooks import load_all

    return {key: samples for key, (record, samples) in load_all().items() if record["included"]}


def _run_live(run: dict) -> None:
    from experiments import ibm
    from experiments.problems import build
    from experiments.quantum import run_aer

    try:
        with _one_at_a_time:
            run.update(status="running", step="Reading the workbooks")
            problem = build(run["goal"], run["dataset"], _samples()[run["dataset"]], run["qubits"])
            run["step"] = "Learning on Aer"
            record = run_aer(problem, run["shots"], lambda history: run.update(learning=list(history)))
            record |= {"run_id": f"live_{run['id']}", "backend_name": f"{record['backend_name']}, live run"}
            store.write_json(LIVE_DIR / f"{record['run_id']}.json", record)
            run["aer"] = {k: record.get(k) for k in RUN_PARTS}
            if run["backend"] == "ibm":
                run["step"] = "Sending the same circuit to IBM"
                client = ibm.service()
                job = ibm.submit([(problem, record)], run["shots"], client, ibm.pick_backend(client, run["qubits"]), 60, LIVE_DIR)
                run.update(status="queued", step="Waiting in IBM's queue", job_id=job["job_id"], _job=(job, client, problem, record))
                return
        run.update(status="completed", step="Finished", finished_at=now())
    except Exception as exc:
        run.update(status="failed", step="Stopped", error=ibm._safe_error(exc), finished_at=now())


def _refresh_ibm(run: dict) -> None:
    from experiments import ibm

    job, client, problem, record = run["_job"]
    try:
        job = ibm.collect(job, client, {(problem.goal, problem.dataset, problem.qubits): problem}, {record["run_id"]: record}, LIVE_DIR)
        run["_job"] = (job, client, problem, record)
        if job["status"] == "completed":
            saved = [r for _, r in store.runs(LIVE_DIR, "ibm") if r["ibm"]["job_id"] == job["job_id"]]
            run["ibm"] = {k: saved[0].get(k) for k in RUN_PARTS}
        run.update(status={"submitted": "queued", "cancelled": "failed"}.get(job["status"], job["status"]), error=job.get("error"))
    except Exception as exc:
        run.update(status="failed", error=ibm._safe_error(exc))


def _public(run: dict) -> dict:
    return {k: v for k, v in run.items() if not k.startswith("_")}


@router.post("/live")
async def start_live(request: LiveRequest, x_approver_role: str | None = Header(default=None), x_approver_code: str | None = Header(default=None)):
    from experiments import ibm

    if not (store.ROOT / "references" / request.goal).is_dir() or request.dataset not in {p.name for p in (store.ROOT / "references" / request.goal).iterdir()}:
        raise HTTPException(status_code=404, detail="Unknown workbook sheet.")
    if request.backend == "ibm":  # uses the team's IBM minutes
        signed_in_role(x_approver_role, x_approver_code)
        if not ibm.has_key():
            raise HTTPException(status_code=409, detail="IBM hardware is not available: no IBM key in .env.")
    if any(run["status"] == "running" for run in _live.values()):
        raise HTTPException(status_code=409, detail="Another live run is still working. Wait for it to finish.")
    run = {"id": uuid.uuid4().hex[:8], **request.model_dump(), "status": "running", "step": "Starting", "learning": [], "started_at": now(), "error": None}
    _live[run["id"]] = run
    for old in list(_live)[:-20]:
        _live.pop(old, None)
    threading.Thread(target=_run_live, args=(run,), daemon=True).start()
    return _public(run)


@router.get("/live/{run_id}")
async def live(run_id: str):
    run = _live.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="This live run is not known any more. The API may have restarted.")
    if "_job" in run and run["status"] in ("queued", "running"):
        await asyncio.to_thread(_refresh_ibm, run)
    return _public(run)
