"""Run the quantum benchmark matrix: 4 goals x every valid sheet x 9 and 12 qubits x 256, 512 and 1024 shots.

  python -m scripts.run_quantum_benchmarks inventory      check every workbook sheet
  python -m scripts.run_quantum_benchmarks references     exact answers and the greedy rule
  python -m scripts.run_quantum_benchmarks scenes         data for the live goal demo on the page
  python -m scripts.run_quantum_benchmarks aer            all Qiskit Aer runs (finished runs are skipped)
  python -m scripts.run_quantum_benchmarks ai             one AI plan per problem with the configured model (needs an AI key)
  python -m scripts.run_quantum_benchmarks forecast       MAE, RMSE and alerts of the classical forecast
  python -m scripts.run_quantum_benchmarks ibm-plan       IBM access check and time estimate; sends nothing
  python -m scripts.run_quantum_benchmarks ibm-submit --confirm
  python -m scripts.run_quantum_benchmarks ibm-collect    fetch finished IBM jobs
  python -m scripts.run_quantum_benchmarks summary        compare everything
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from experiments import ibm, store
from experiments.problems import GOAL_INFO, SIZES, build
from experiments.quantum import LEARNING_ROUNDS, SEED, SHOTS, TOLERANCE_PCT, TROTTER_STEPS, grade_bits, now, problem_hash, run_aer, versions
from experiments.workbooks import load_all


def datasets() -> dict:
    return {key: samples for key, (record, samples) in load_all().items() if record["included"]}


def cases():
    return list(product(GOAL_INFO, datasets(), SIZES))


def make(goal, dataset, qubits):
    return build(goal, dataset, datasets()[dataset], qubits)


def inventory() -> None:
    store.write_json(store.ROOT / "inventory.json", [record for record, _ in load_all().values()])
    path = store.ROOT / "protocol.json"
    if not path.exists():  # fixed before the first run, never changed afterwards
        store.write_json(path, {
            "written_at": now(), "goals": GOAL_INFO, "qubits": list(SIZES), "shots": list(SHOTS), "seed": SEED,
            "meaning_of_256_512_1024": "Shot counts: how many times the final circuit is measured. They are not data set sizes.",
            "method": f"BF-DCQO with {TROTTER_STEPS} Trotter steps; {LEARNING_ROUNDS} learning rounds on Aer with the same shot count, then one final circuit.",
            "ibm_rule": "IBM hardware measures the same final circuit as Aer. The learning rounds stay on Aer.",
            "equal_answer_tolerance_pct_of_range": TOLERANCE_PCT,
            "comparisons": ["best decision and objective", "feasibility", "gap to the exact answer", "success probability per shot against random guessing",
                            "distribution distance (total variation) between Aer and IBM"],
            "decoding": "The measured answer with the best objective. The most common answer is reported too.", "versions": versions(),
        })
    records = [record for record, _ in load_all().values()]
    print(f"{len({r['workbook'] for r in records})} workbooks, {len(records)} sheets, {sum(r['included'] for r in records)} included")


def references() -> None:
    from agents.quantum_engine import _Space

    for case in cases():
        path = store.reference_path(*case)
        if path.exists():
            continue
        problem = make(*case)
        space = _Space(problem.qubo)
        best, started = int(space.energies.argmin()), time.perf_counter()
        greedy = problem.greedy()
        store.write_json(path, {
            "goal": problem.goal, "dataset": problem.dataset, "qubits": problem.qubits, "problem_hash": problem_hash(problem),
            "variables": problem.variables, "context": problem.context, "unit": problem.unit,
            "linear": problem.qubo.linear.tolist(), "quadratic": problem.qubo.quadratic.tolist(), "constant": problem.qubo.constant,
            "answers": 2 ** problem.qubits, "optimal_answers": int(space.optimal.sum()),
            "nothing": grade_bits(problem, [0] * problem.qubits, space),
            "exact": {"source": "every answer checked", **grade_bits(problem, [best >> q & 1 for q in range(problem.qubits)], space)},
            "greedy": {"source": "simple rule", "runtime_ms": round(1000 * (time.perf_counter() - started), 3), **grade_bits(problem, greedy, space)},
            "ai": None,
        })
    print(f"{len(cases())} problems have an exact reference")


def scenes() -> None:
    """The network data behind every problem, so the page can redraw and recalculate it at once."""
    for case in cases():
        problem = make(*case)
        reference = json.loads(store.reference_path(*case).read_text(encoding="utf-8"))
        if reference["problem_hash"] != problem_hash(problem):
            raise SystemExit(f"{case} is not the problem that was benchmarked.")
        path = store.scene_path(*case)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"goal": problem.goal, **problem.scene}, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(cases())} scenes written")


def _aer_case(case) -> int:
    problem, done = make(*case), 0
    for shots in SHOTS:
        folder = store.run_dir({"shots": shots, "goal": problem.goal, "dataset": problem.dataset, "backend": "aer", "qubits": problem.qubits})
        if any(folder.glob("*.json")):
            continue
        store.save_run(run_aer(problem, shots))
        done += 1
    return done


def aer(workers: int) -> None:
    started, todo = time.time(), cases()
    if workers == 1:
        done = sum(map(_aer_case, todo))
    else:  # every worker loads the workbooks: about 0.4 GB each
        with ProcessPoolExecutor(workers, initializer=datasets) as pool:
            done = sum(pool.map(_aer_case, todo))
    print(f"{done} new Aer runs, {len(store.runs(backend='aer'))} in total, {time.time() - started:.0f} s")
    manifests()


def ai(limit_seconds: float) -> None:
    from config.settings import get_configured_model
    from experiments.ai_plan import ask

    started, new = time.time(), 0
    for case in cases():
        path = store.reference_path(*case)
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["ai"] and record["ai"]["model"] == get_configured_model():
            continue
        if time.time() - started > limit_seconds:
            break
        try:
            answer = ask(make(*case))
            if record["ai"]:  # another model answered before: keep that answer
                record.setdefault("ai_earlier", []).append(record["ai"])
            record["ai"] = answer
        except Exception as exc:
            print(f"{case}: {type(exc).__name__} {str(exc)[:160]}")
            if "429" in str(exc):
                break
            continue
        store.write_json(path, record)
        new += 1
        time.sleep(30)  # stay under the free tier's 8,000 tokens per minute
    have = sum(bool(json.loads(store.reference_path(*c).read_text(encoding="utf-8"))["ai"]) for c in cases())
    print(f"{new} new AI plans, {have} of {len(cases())} in total")


def forecast() -> None:
    from experiments.forecast_check import check

    store.write_json(store.ROOT / "forecast.json", {"measured_at": now(), "sheets": [check(key, samples) for key, samples in datasets().items()]})
    print("forecast.json written")


def manifests() -> None:
    inventory_by_id = {r["id"]: r for r, _ in load_all().values()}
    for shots in SHOTS:
        folder = store.ROOT / f"shots_{shots}"
        items = [{"run_id": r["run_id"], "file": path.relative_to(folder).as_posix(), "goal": r["goal"], "dataset": r["dataset"],
                  "workbook": inventory_by_id[r["dataset"]]["workbook"], "sheet": inventory_by_id[r["dataset"]]["sheet"],
                  "workbook_sha256": inventory_by_id[r["dataset"]]["sha256"], "backend": r["backend"], "qubits": r["qubits"], "shots": shots,
                  "seed": r.get("seed"), "problem_hash": r["problem_hash"], "config_hash": r["config_hash"], "started_at": r["started_at"],
                  "status": r["status"], "ibm_job": (r.get("ibm") or {}).get("job_id")}
                 for path, r in store.runs() if r["shots"] == shots]
        if items:
            store.write_json(folder / "run_manifest.json", {"shots": shots, "method": f"BF-DCQO, {TROTTER_STEPS} Trotter steps", "versions": versions(), "runs": items})


def _ibm_todo() -> dict[int, list]:
    """Cases without an IBM result or a job on the way, most useful first: 1024 shots, then 512, then 256."""
    done = {(r["goal"], r["dataset"], r["qubits"], r["shots"]) for _, r in store.runs(backend="ibm")}
    for path in ibm.JOBS.glob("*.json"):
        job = json.loads(path.read_text(encoding="utf-8"))
        if job.get("job_id") and job["status"] in ("submitted", "queued", "running"):
            done |= {(c["goal"], c["dataset"], c["qubits"], job["shots"]) for c in job["cases"]}
    return {shots: [c for c in cases() if (*c, shots) not in done] for shots in sorted(SHOTS, reverse=True)}


def ibm_plan(confirm: bool = False) -> None:
    todo = _ibm_todo()
    estimate = round(sum(ibm.estimate_seconds([s] * len(items)) for s, items in todo.items()), 1)
    plan = {"checked_at": now(), "key_present": ibm.has_key(), "circuits_waiting": {str(s): len(items) for s, items in todo.items()},
            "estimated_quantum_seconds": estimate, "window_seconds": ibm.WINDOW_SECONDS, "fits_window": estimate <= ibm.WINDOW_SECONDS,
            "backend": None, "problem": None}
    try:
        client = ibm.service()
        backend = ibm.pick_backend(client, max(SIZES))
        plan["backend"] = {"name": backend.name, "qubits": backend.num_qubits}
        runs = {r["run_id"]: r for _, r in store.runs(backend="aer")}
        sample = make(*cases()[-1])
        aer_run = next(r for r in runs.values() if (r["goal"], r["dataset"], r["qubits"]) == cases()[-1])
        plan["test_compile"] = ibm.native_facts(ibm.compile_for(backend, ibm.final_circuit(sample, aer_run["bias_fields"])))
        left = float(ibm.WINDOW_SECONDS)
        for shots, items in todo.items() if confirm else ():
            fitting = items
            while fitting and ibm.estimate_seconds([shots] * len(fitting)) > left:
                fitting = fitting[:-1]
            if not fitting:
                break
            by_case = {(r["goal"], r["dataset"], r["qubits"]): r for r in runs.values() if r["shots"] == shots}
            job = ibm.submit([(make(*c), by_case[c]) for c in fitting], shots, client, backend, left)
            left -= job["estimated_seconds"]
            print(f"Sent {len(fitting)} circuits with {shots} shots: job {job['job_id']} on {job['backend_name']}")
    except Exception as exc:
        plan["problem"] = ibm._safe_error(exc)
    plan["pending_cases"] = [{"goal": g, "dataset": d, "qubits": q, "shots": s} for s, items in _ibm_todo().items() for g, d, q in items]
    store.write_json(ibm.JOBS.parent / "ibm_status.json", plan)
    print(json.dumps({k: v for k, v in plan.items() if k != "pending_cases"}, indent=1))
    print(f"{len(plan['pending_cases'])} IBM runs are pending")


def ibm_collect() -> None:
    client = ibm.service()
    problems, aer_runs = {c: make(*c) for c in cases()}, {r["run_id"]: r for _, r in store.runs(backend="aer")}
    for path in sorted(ibm.JOBS.glob("*.json")):
        job = ibm.collect(json.loads(path.read_text(encoding="utf-8")), client, problems, aer_runs)
        print(job["job_id"], job["status"], f"quantum time {job.get('quantum_seconds')} s")
    manifests()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["inventory", "references", "scenes", "aer", "ai", "forecast", "ibm-plan", "ibm-submit", "ibm-collect", "summary"])
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=100, help="ai: stop asking after this time; run again to continue")
    parser.add_argument("--confirm", action="store_true", help="ibm-submit: really send jobs and use IBM time")
    args = parser.parse_args()
    if args.step == "ibm-submit" and not args.confirm:
        sys.exit("This uses IBM quantum time. Run ibm-plan first, then add --confirm.")
    if args.step == "summary":
        from experiments.compare import write_summary

        return print(write_summary())
    {"inventory": inventory, "references": references, "scenes": scenes, "aer": lambda: aer(args.workers), "ai": lambda: ai(args.seconds), "forecast": forecast,
     "ibm-plan": ibm_plan, "ibm-submit": lambda: ibm_plan(True), "ibm-collect": ibm_collect}[args.step]()


if __name__ == "__main__":
    main()
