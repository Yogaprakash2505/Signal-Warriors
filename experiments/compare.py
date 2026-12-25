"""Compare Aer, IBM hardware, the AI plan, the greedy rule and the exact answer.

Every number is read from saved files. Missing results stay missing.
"""

import csv
import json
import statistics
from functools import lru_cache

import numpy as np

from experiments import store
from experiments.problems import GOAL_INFO, SIZES
from experiments.quantum import SHOTS, TOLERANCE_PCT, now, total_variation

KEY_METRIC = {  # the main full-model number per goal: (name, higher is better)
    "kpi": ("bad_kpis_repaired", True), "routing": ("average_delay_ms", False),
    "placement": ("coverage_with_plan_pct", True), "spectrum": ("fairness_score", True),
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def references(root=store.ROOT) -> list[dict]:
    return [_read(path) for path in sorted((root / "references").glob("*/*/q*.json"))]


def latest(root=store.ROOT) -> dict:
    """The newest run of every case and backend."""
    found = {}
    for path, run in store.runs(root):
        key = (run["goal"], run["dataset"], run["qubits"], run["shots"], run["backend"])
        if key not in found or run["started_at"] >= found[key][1]["started_at"]:
            found[key] = (path, run)
    return found


@lru_cache(maxsize=256)
def _gaps(problem: str) -> np.ndarray:
    """Gap of every possible answer to the best one, smallest first."""
    n, linear, quadratic = json.loads(problem)
    bits = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(float)
    energy = bits @ np.array(linear) + ((bits @ np.array(quadratic)) * bits).sum(axis=1)
    return np.sort(100 * (energy - energy.min()) / (energy.max() - energy.min()))


def guessing(ref: dict, shots: int) -> dict:
    """What pure random guessing gives with the same number of shots, worked out exactly.

    With many shots and few answers, luck alone finds good plans. A quantum
    result means something only when it is better than this.
    """
    n = ref["qubits"]
    gaps = _gaps(json.dumps([n, ref["linear"], ref["quadratic"]]))
    at_least = (1 - np.arange(2 ** n) / 2 ** n) ** shots  # chance that the best guess has rank k or worse
    return {"guess_finds_best": round(1 - (1 - float((gaps <= TOLERANCE_PCT).mean())) ** shots, 4),
            "guess_gap_pct": round(float((np.diff(gaps, prepend=0) * at_least).sum()), 3)}


def rows(root=store.ROOT, newest=None) -> list[dict]:
    table, newest = [], newest or latest(root)
    for ref in references(root):
        metric = KEY_METRIC[ref["goal"]][0]
        for shots in SHOTS:
            key = (ref["goal"], ref["dataset"], ref["qubits"], shots)
            row = {"goal": key[0], "dataset": key[1], "qubits": key[2], "shots": shots, "metric": metric,
                   "exact_objective": ref["exact"]["objective"], "exact_metric": ref["exact"]["outcome"][metric], "exact_feasible": ref["exact"]["feasible"],
                   "exact_decisions": ref["exact"]["bits"].count("1"),
                   "nothing_metric": ref["nothing"]["outcome"][metric], "problem_hash": ref["problem_hash"], **guessing(ref, shots)}
            for name in ("greedy", "ai"):
                plan = ref[name]
                row |= {f"{name}_objective": plan and plan["objective"], f"{name}_gap_pct": plan and plan["gap_pct"], f"{name}_feasible": plan and plan["feasible"],
                        f"{name}_equals_exact": plan and plan["equals_exact"], f"{name}_metric": plan and plan["outcome"][metric], f"{name}_runtime_ms": plan and plan["runtime_ms"]}
            for name in ("aer", "ibm"):
                run = newest.get((*key, name), (None, None))[1]
                if run and run["problem_hash"] != ref["problem_hash"]:
                    raise ValueError(f"{run['run_id']} solved a different problem than its reference.")
                result = run and run["result"]
                row |= {f"{name}_run": run and run["run_id"]}
                row |= {f"{name}_{field}": result and result[field] for field in
                        ("objective", "gap_pct", "equals_exact", "feasible", "success_probability", "average_objective", "feasible_share", "most_common_is_best")}
                row |= {f"{name}_metric": result and result["outcome"][metric],
                        f"{name}_runtime_ms": run and round(run["timing"].get("learning_ms", 0) + (run["timing"]["execution_ms"] or 0), 1),
                        f"{name}_job": run and (run.get("ibm") or {}).get("job_id")}
                if result:
                    row |= {"random_success_probability": result["random_success_probability"], "random_chance_to_find_best": result["random_chance_to_find_best"]}
            pair = [newest.get((*key, name), (None, None))[1] for name in ("aer", "ibm")]
            row["same_objective"] = abs(row["aer_gap_pct"] - row["ibm_gap_pct"]) <= 0.1 if all(pair) else None
            row["distribution_distance"] = total_variation(pair[0]["counts"], pair[1]["counts"]) if all(pair) else None
            table.append(row)
    return table


def _group(items: list[dict], name: str) -> dict | None:
    have = [r for r in items if r[f"{name}_objective"] is not None]
    if not have:
        return None
    result = {"cases": len(have), "best_found": sum(r[f"{name}_equals_exact"] for r in have), "feasible": sum(r[f"{name}_feasible"] for r in have),
              "average_gap_pct": round(statistics.fmean(r[f"{name}_gap_pct"] for r in have), 3), "worst_gap_pct": max(r[f"{name}_gap_pct"] for r in have),
              "median_runtime_ms": round(statistics.median(r[f"{name}_runtime_ms"] for r in have), 2)}
    if name in ("aer", "ibm"):
        result |= {"average_success_probability": round(statistics.fmean(r[f"{name}_success_probability"] for r in have), 4),
                   "average_random_success_probability": round(statistics.fmean(r["random_success_probability"] for r in have), 6),
                   "average_random_chance_to_find_best": round(statistics.fmean(r["random_chance_to_find_best"] for r in have), 4),
                   "guess_would_find": round(sum(r["guess_finds_best"] for r in have), 1), "guess_gap_pct": round(statistics.fmean(r["guess_gap_pct"] for r in have), 3),
                   "most_common_is_best": sum(r[f"{name}_most_common_is_best"] for r in have)}
    return result


def _duel(items: list[dict], a: str, b: str) -> dict:
    """Goal score of a against b; equal means within 0.1% of the range."""
    pairs = [(r[f"{a}_gap_pct"], r[f"{b}_gap_pct"]) for r in items if r[f"{a}_gap_pct"] is not None and r[f"{b}_gap_pct"] is not None]
    return {"problems": len(pairs), "better": sum(x < y - TOLERANCE_PCT for x, y in pairs), "equal": sum(abs(x - y) <= TOLERANCE_PCT for x, y in pairs),
            "worse": sum(x > y + TOLERANCE_PCT for x, y in pairs)}


def summarise(root=store.ROOT, table=None) -> dict:
    table = table or rows(root)
    problems = [r for r in table if r["shots"] == SHOTS[0]]  # AI and greedy do not depend on shots
    pick = lambda items, **want: [r for r in items if all(r[k] == v for k, v in want.items())]  # noqa: E731
    block = lambda **want: {"aer": _group(pick(table, **want), "aer"), "ibm": _group(pick(table, **want), "ibm"),  # noqa: E731
                            "ai": _group(pick(problems, **{k: v for k, v in want.items() if k != "shots"}), "ai"),
                            "greedy": _group(pick(problems, **{k: v for k, v in want.items() if k != "shots"}), "greedy")}
    planned = len(table)
    return {
        "written_at": now(), "planned_quantum_runs": planned, "problems": len(problems),
        "aer_done": sum(r["aer_run"] is not None for r in table), "ibm_done": sum(r["ibm_run"] is not None for r in table),
        "ai_done": sum(r["ai_objective"] is not None for r in problems),
        "all": block(), "by_goal": {goal: block(goal=goal) for goal in GOAL_INFO},
        "by_shots": {str(s): block(shots=s) for s in SHOTS}, "by_qubits": {str(q): block(qubits=q) for q in SIZES},
        "by_goal_and_qubits": {f"{g}_{q}": block(goal=g, qubits=q) for g in GOAL_INFO for q in SIZES},
        "simple_answers": sum(r["exact_decisions"] in (0, r["qubits"]) for r in problems),
        "head_to_head": {"problems": sum(r["ai_objective"] is not None for r in problems),
                         "aer_better_than_ai": sum(r["ai_objective"] is not None and r["aer_objective"] is not None and r["aer_gap_pct"] < r["ai_gap_pct"] - 0.1 for r in pick(table, shots=1024)),
                         "equal": sum(r["ai_objective"] is not None and r["aer_objective"] is not None and abs(r["aer_gap_pct"] - r["ai_gap_pct"]) <= 0.1 for r in pick(table, shots=1024)),
                         "ai_better_than_aer": sum(r["ai_objective"] is not None and r["aer_objective"] is not None and r["ai_gap_pct"] < r["aer_gap_pct"] - 0.1 for r in pick(table, shots=1024)),
                         "note": "Aer with 1024 shots against the AI plan, on objective score; equal means within 0.1% of the range."},
        "duels_1024_shots": {f"{a}_{b}": _duel(pick(table, shots=1024), a, b) for a, b in (("ibm", "aer"), ("ibm", "ai"), ("ibm", "greedy"), ("ibm", "guess"), ("aer", "ai"))},
        "same_objective_aer_ibm": sum(bool(r["same_objective"]) for r in table),
        "distribution_distance": {str(q): round(statistics.fmean(d), 3) for q in SIZES if (d := [r["distribution_distance"] for r in table if r["qubits"] == q and r["distribution_distance"] is not None])},
        "ibm_missing_cases": sum(r["ibm_run"] is None for r in table),
    }


def write_summary(root=store.ROOT) -> str:
    table = rows(root)
    summary = summarise(root, table)
    store.write_json(root / "summary.json", summary)
    with (root / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        columns = list(dict.fromkeys(k for r in table for k in r))
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    return json.dumps({k: summary[k] for k in ("planned_quantum_runs", "aer_done", "ibm_done", "ai_done", "all", "by_goal_and_qubits", "by_shots", "simple_answers", "head_to_head")}, indent=1)
