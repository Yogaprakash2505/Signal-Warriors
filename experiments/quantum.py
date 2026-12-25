"""Run one problem on Qiskit Aer or prepare the identical circuit for IBM hardware.

Method: BF-DCQO, the project's own quantum method (agents/quantum_engine.py),
with 2 Trotter steps. Eight learning rounds on Aer set the bias fields; the
final circuit is then measured once with the chosen number of shots. The
answer is decoded from that final measurement only. IBM hardware gets the
SAME final circuit, so Aer and IBM solve the same problem in the same way.
"""

import hashlib
import json
import math
import platform
import time
from datetime import datetime, timezone

import numpy as np

from agents.qiskit_backend import SIM_BASIS, bfdcqo_circuit
from agents.quantum_engine import BF_CVAR, _bitstring, _gap, _Space
from experiments.problems import Problem

SHOTS = (256, 512, 1024)
TROTTER_STEPS = 2
LEARNING_ROUNDS = 8
SEED = 2026
TOLERANCE_PCT = 0.1  # fixed before the runs: two answers are "equal" within 0.1% of the objective range


def versions() -> dict:
    import importlib.metadata as meta

    found = {"python": platform.python_version(), "system": platform.system()}
    for name in ("qiskit", "qiskit-aer", "qiskit-ibm-runtime", "numpy"):
        try:
            found[name] = meta.version(name)
        except meta.PackageNotFoundError:
            found[name] = None
    return found


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed_for(problem: Problem, shots: int) -> int:
    text = f"{SEED}|{problem.goal}|{problem.dataset}|{problem.qubits}|{shots}"
    return int(hashlib.sha256(text.encode()).hexdigest()[:8], 16) % 2 ** 31


def problem_hash(problem: Problem) -> str:
    """Identifies the exact mathematical problem, to prove two backends solved the same one."""
    q = problem.qubo
    data = json.dumps([np.round(q.linear, 9).tolist(), np.round(q.quadratic, 9).tolist(), round(q.constant, 9)])
    return hashlib.sha256(data.encode()).hexdigest()[:16]


def _measure(circuit, shots: int, seed: int) -> dict[int, int]:
    from qiskit_aer import AerSimulator

    simulator = AerSimulator(seed_simulator=seed, max_parallel_threads=1)
    result = simulator.run(circuit, shots=shots).result()
    if not result.success:
        raise RuntimeError(f"Aer failed: {result.status}")
    return {int(key, 2): int(value) for key, value in result.get_counts().items()}


def learn(problem: Problem, shots: int, space: _Space | None = None, progress=None) -> tuple[np.ndarray, list[dict]]:
    """Bias fields after the learning rounds. The exact optimum is never used to steer."""
    space = space or _Space(problem.qubo)
    seed, bias, history = seed_for(problem, shots), np.zeros(problem.qubits), []
    for number in range(LEARNING_ROUNDS):
        counts = _measure(bfdcqo_circuit(space, bias, steps=TROTTER_STEPS), shots, seed + number)
        states = np.repeat(np.array(sorted(counts), int), [counts[s] for s in sorted(counts)])
        order = np.argsort(space.energies[states], kind="stable")[: max(1, int(BF_CVAR * shots))]
        history.append({"round": number + 1, "best_objective": round(-float(space.energies[states].min()), 6),
                        "best_answer_share": round(float(space.optimal[states].mean()), 4)})
        bias = -space.z[states[order]].mean(axis=0)
        if progress:
            progress(history)
    return bias, history


def final_circuit(problem: Problem, bias, space: _Space | None = None):
    return bfdcqo_circuit(space or _Space(problem.qubo), np.asarray(bias), steps=TROTTER_STEPS)


def circuit_facts(circuit) -> dict:
    from qiskit import transpile

    plain = circuit.remove_final_measurements(inplace=False)
    native = transpile(plain, basis_gates=SIM_BASIS, optimization_level=1, seed_transpiler=SEED)
    two = lambda c: sum(int(v) for k, v in c.count_ops().items() if k in {"cz", "cx", "ecr", "rzz", "swap"})  # noqa: E731
    return {"depth": plain.depth(), "two_qubit_gates": two(plain), "native_depth": native.depth(), "native_two_qubit_gates": two(native)}


def grade(problem: Problem, counts: dict[int, int], space: _Space | None = None) -> dict:
    """Decode and score measured counts. The same code grades every quantum backend."""
    space = space or _Space(problem.qubo)
    shots, exact = sum(counts.values()), int(np.argmin(space.energies))
    best = min(counts, key=lambda s: (space.energies[s], s))
    common = max(counts, key=lambda s: (counts[s], -space.energies[s]))
    chance = float(space.optimal.sum()) / 2 ** problem.qubits
    hits = sum(v for s, v in counts.items() if space.optimal[s])
    return {
        **grade_bits(problem, [best >> q & 1 for q in range(problem.qubits)], space),
        "exact_bits": _bitstring(exact, problem.qubits), "exact_objective": round(-space.best_energy, 6),
        "success_probability": round(hits / shots, 6), "optimal_shots": hits,
        "random_success_probability": round(chance, 6),
        "random_chance_to_find_best": round(1 - (1 - chance) ** shots, 4),
        "average_objective": round(-float(sum(space.energies[s] * v for s, v in counts.items()) / shots), 6),
        "feasible_share": round(sum(v for s, v in counts.items() if not problem.violations([s >> q & 1 for q in range(problem.qubits)])) / shots, 4),
        "most_common_bits": _bitstring(common, problem.qubits), "most_common_is_best": bool(space.optimal[common]),
        "distinct_answers": len(counts),
    }


def grade_bits(problem: Problem, bits, space: _Space | None = None) -> dict:
    """Score one decision: used for quantum, AI, greedy and exact answers alike."""
    space = space or _Space(problem.qubo)
    bits = [int(b) for b in bits]
    energy = float(space.energies[sum(b << q for q, b in enumerate(bits))])
    problems = problem.violations(bits)
    gap = _gap(space, energy)
    return {
        "bits": "".join(map(str, bits)), "decision": [v["label"] for v, b in zip(problem.variables, bits) if b],
        "objective": round(-energy, 6), "gap_pct": gap, "equals_exact": gap <= TOLERANCE_PCT,
        "feasible": not problems, "violations": problems, "outcome": problem.outcome(np.array(bits)),
    }


def run_aer(problem: Problem, shots: int, progress=None) -> dict:
    if shots not in SHOTS:
        raise ValueError(f"Shots must be one of {', '.join(map(str, SHOTS))}.")
    started, wall = now(), time.perf_counter()
    space = _Space(problem.qubo)
    bias, history = learn(problem, shots, space, progress)
    learned = time.perf_counter()
    circuit = final_circuit(problem, bias, space)
    seed = seed_for(problem, shots) + 1000
    sampled = time.perf_counter()
    counts = _measure(circuit, shots, seed)
    measured = time.perf_counter()
    return {
        **config(problem, shots, "aer"), "backend_name": "Qiskit Aer (ideal, no noise)", "status": "completed", "started_at": started,
        "seed": seed, "learning": history, "bias_fields": [round(float(b), 6) for b in bias],
        "circuit": circuit_facts(circuit),
        "timing": {"learning_ms": round(1000 * (learned - wall), 1), "execution_ms": round(1000 * (measured - sampled), 1), "queue_ms": 0},
        "result": grade(problem, counts, space),
        "counts": {_bitstring(s, problem.qubits): v for s, v in sorted(counts.items(), key=lambda i: (-i[1], i[0]))},
    }


def config(problem: Problem, shots: int | None, backend: str) -> dict:
    return {
        "goal": problem.goal, "dataset": problem.dataset, "qubits": problem.qubits, "shots": shots, "backend": backend,
        "problem_hash": problem_hash(problem), "variables": problem.variables,
        "method": f"BF-DCQO, {TROTTER_STEPS} Trotter steps, {LEARNING_ROUNDS} learning rounds on Aer" if shots else None,
        "bit_order": "qubit 0 first", "versions": versions(),
    }


def total_variation(a: dict[str, int], b: dict[str, int]) -> float:
    """0 = the same distribution, 1 = nothing in common."""
    na, nb = sum(a.values()), sum(b.values())
    return round(0.5 * math.fsum(abs(a.get(k, 0) / na - b.get(k, 0) / nb) for k in set(a) | set(b)), 4)
