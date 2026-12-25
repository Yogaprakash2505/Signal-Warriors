"""Rehearse the IBM run without IBM: same compile step, IBM's published noise model of one chip, simulated by Aer.

This is NOT a hardware result. It shows what noise is likely to do before any
IBM time is used. Saved apart from the results, in results/quantum_benchmarks/rehearsal.
"""

import time

from agents.quantum_engine import _bitstring
from experiments import ibm, store
from experiments.problems import GOAL_INFO, SIZES, build
from experiments.quantum import circuit_facts, config, final_circuit, grade, now, seed_for, total_variation
from experiments.workbooks import load_all

SHOTS, DATASET = 1024, "tokyo__tokyo"


def rehearse() -> int:
    from qiskit_aer import AerSimulator
    from qiskit_ibm_runtime.fake_provider import FakeFez

    device, samples, done = FakeFez(), load_all()[DATASET][1], 0
    aer = {(r["goal"], r["qubits"]): r for _, r in store.runs(backend="aer") if r["shots"] == SHOTS and r["dataset"] == DATASET}
    for qubits in SIZES:
        for goal in GOAL_INFO:
            path = store.ROOT / "rehearsal" / f"{goal}_{DATASET}_q{qubits:02d}_s{SHOTS}_noise_model.json"
            if path.exists():
                continue
            problem, ideal = build(goal, DATASET, samples, qubits), aer[goal, qubits]
            circuit, started = final_circuit(problem, ideal["bias_fields"]), time.perf_counter()
            native = ibm.compile_for(device, circuit)
            simulator = AerSimulator.from_backend(device, seed_simulator=seed_for(problem, SHOTS), max_parallel_threads=2)
            raw = simulator.run(native, shots=SHOTS).result().get_counts()
            counts = {int(k, 2): int(v) for k, v in raw.items()}
            named = {_bitstring(s, qubits): v for s, v in sorted(counts.items(), key=lambda i: (-i[1], i[0]))}
            store.write_json(path, {
                **config(problem, SHOTS, "noise_model"), "run_id": path.stem, "status": "completed", "started_at": now(),
                "backend_name": "Simulated noise of the IBM Fez chip (qiskit-ibm-runtime FakeFez) - not real hardware",
                "circuit": {**circuit_facts(circuit), **ibm.native_facts(native)}, "aer_run": ideal["run_id"],
                "timing": {"execution_ms": round(1000 * (time.perf_counter() - started), 1)},
                "ideal_success_probability": ideal["result"]["success_probability"], "distribution_distance": total_variation(named, ideal["counts"]),
                "result": grade(problem, counts), "counts": named,
            })
            done += 1
    return done


if __name__ == "__main__":
    print(rehearse(), "new rehearsal runs")
