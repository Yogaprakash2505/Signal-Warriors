"""IBM Quantum hardware: prepare, submit and collect the same circuits as Aer.

The key is read from IBM_QUANTUM_TOKEN in .env by the project's settings and
is never printed or stored. Nothing is sent without an explicit "confirm".
Jobs and their ids are written to disk at once, so results can be collected
later, also after a restart.
"""

import os
from datetime import datetime

from agents.qiskit_backend import IBM_CHANNEL, _quantum_seconds, _safe_error
from agents.quantum_engine import _bitstring, _Space
from experiments.problems import Problem
from experiments.quantum import SEED, config, final_circuit, grade, now
from experiments.store import ROOT, save_run, write_json

WINDOW_SECONDS = 600  # the requested 10-minute hardware window
# IBM's own quick estimate: 2 s per job + 0.35 ms per shot
# https://quantum.cloud.ibm.com/docs/en/guides/estimate-job-run-time
JOB_SECONDS, SHOT_SECONDS = 2.0, 0.00035
SAFETY = 1.5  # our circuits are deeper than average
JOBS = ROOT / "ibm_jobs"
KEY_HELP = "No IBM key is set. Add IBM_QUANTUM_TOKEN to .env yourself, then run the command again."


def has_key() -> bool:
    return bool(os.getenv("IBM_QUANTUM_TOKEN", "").strip())


def service():
    if not has_key():
        raise RuntimeError(KEY_HELP)
    from qiskit_ibm_runtime import QiskitRuntimeService

    return QiskitRuntimeService(channel=IBM_CHANNEL, token=os.environ["IBM_QUANTUM_TOKEN"].strip(),
                                instance=os.getenv("IBM_QUANTUM_INSTANCE", "").strip() or None)


def pick_backend(client, qubits: int):
    name = os.getenv("IBM_QUANTUM_BACKEND", "").strip()
    return client.backend(name) if name else client.least_busy(operational=True, simulator=False, min_num_qubits=qubits)


def compile_for(backend, circuit):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

    return generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=SEED).run(circuit)


def native_facts(circuit) -> dict:
    ops = {k: int(v) for k, v in circuit.count_ops().items()}
    return {"optimization_level": 3, "seed_transpiler": SEED, "native_depth": circuit.depth(), "gates": ops,
            "native_two_qubit_gates": sum(ops.get(k, 0) for k in ("cz", "ecr", "cx", "rzz")),
            "physical_qubits": [int(q) for q in circuit.layout.final_index_layout()] if circuit.layout else None}


def estimate_seconds(shots: list[int]) -> float:
    return round(SAFETY * (JOB_SECONDS + SHOT_SECONDS * sum(shots)), 1) if shots else 0.0


def calibration(backend, qubits: list[int] | None) -> dict:
    """Error rates of the qubits that were used, when the device reports them."""
    try:
        properties = backend.properties()
        used = sorted(set(qubits or []))
        middle = lambda values: sorted(values)[len(values) // 2] if values else None  # noqa: E731
        return {"calibrated_at": str(properties.last_update_date), "qubits": used,
                "median_readout_error": middle([properties.readout_error(q) for q in used]),
                "median_t1_us": middle([round(properties.t1(q) * 1e6, 1) for q in used]),
                "median_t2_us": middle([round(properties.t2(q) * 1e6, 1) for q in used])}
    except Exception as exc:
        return {"note": f"Not available: {_safe_error(exc)[:120]}"}


def submit(cases: list[tuple[Problem, dict]], shots: int, client, backend, seconds_left: float, folder=JOBS) -> dict:
    """One job for one shot count. cases = (problem, its saved Aer run)."""
    from qiskit_ibm_runtime import SamplerV2

    natives = [compile_for(backend, final_circuit(problem, aer["bias_fields"])) for problem, aer in cases]
    sampler = SamplerV2(mode=backend)
    sampler.options.max_execution_time = max(1, int(seconds_left))  # IBM stops the job at this limit
    job = sampler.run([(circuit,) for circuit in natives], shots=shots)
    record = {
        "job_id": job.job_id(), "backend_name": backend.name, "backend_qubits": backend.num_qubits, "shots": shots,
        "submitted_at": now(), "status": "submitted", "max_execution_seconds": int(seconds_left),
        "estimated_seconds": estimate_seconds([shots] * len(cases)),
        "cases": [{"goal": p.goal, "dataset": p.dataset, "qubits": p.qubits, "aer_run": aer["run_id"], "transpiled": native_facts(c)}
                  for (p, aer), c in zip(cases, natives)],
        "calibration": calibration(backend, [q for c in natives for q in (native_facts(c)["physical_qubits"] or [])]),
    }
    write_json(folder / f"{record['job_id']}.json", record)
    return record


def _seconds(start, end) -> float | None:
    try:
        parse = lambda v: datetime.fromisoformat(str(v).replace("Z", "+00:00"))  # noqa: E731
        return round((parse(end) - parse(start)).total_seconds(), 2)
    except (ValueError, TypeError):
        return None


def collect(record: dict, client, problems: dict, aer_runs: dict, folder=None) -> dict:
    """Fetch one job. Saves every case only when IBM returned real measurements."""
    if record["status"] == "completed":
        return record
    job = client.job(record["job_id"])
    raw = job.status()
    state = str(getattr(raw, "name", raw)).upper()
    record["status"] = {"DONE": "completed", "ERROR": "failed", "CANCELLED": "cancelled", "RUNNING": "running"}.get(state, "queued")
    if state != "DONE":
        if state == "ERROR":
            record["error"] = _safe_error(RuntimeError(str(job.error_message())))
        write_json((folder or JOBS) / f"{record['job_id']}.json", record)
        return record
    result, times = job.result(), (job.metrics() or {}).get("timestamps", {})
    record["timestamps"] = {k: str(v) for k, v in times.items() if v}
    record["queue_seconds"] = _seconds(times.get("created"), times.get("running"))
    record["execution_seconds"] = _seconds(times.get("running"), times.get("finished"))
    record["quantum_seconds"] = _quantum_seconds(job)
    for case, item in zip(record["cases"], result):
        problem, aer = problems[case["goal"], case["dataset"], case["qubits"]], aer_runs[case["aer_run"]]
        counts = {int(k, 2): int(v) for k, v in item.data.meas.get_counts().items()}
        save_run({
            **config(problem, record["shots"], "ibm"), "backend_name": f"IBM {record['backend_name']} (real hardware)", "status": "completed",
            "started_at": record["submitted_at"], "bias_fields": aer["bias_fields"], "circuit": {**aer["circuit"], **case["transpiled"]},
            "timing": {"queue_ms": _ms(record["queue_seconds"]), "execution_ms": _ms(record["execution_seconds"]),
                       "note": "Queue and execution time are for the whole job, which holds many circuits."},
            "ibm": {"job_id": record["job_id"], "timestamps": record["timestamps"], "quantum_seconds_of_job": record["quantum_seconds"],
                    "calibration": record["calibration"], "aer_run": case["aer_run"]},
            "result": grade(problem, counts, _Space(problem.qubo)),
            "counts": {_bitstring(s, problem.qubits): v for s, v in sorted(counts.items(), key=lambda i: (-i[1], i[0]))},
        }, folder or ROOT)
    write_json((folder or JOBS) / f"{record['job_id']}.json", record)
    return record


def _ms(seconds: float | None) -> float | None:
    return None if seconds is None else round(seconds * 1000, 1)
