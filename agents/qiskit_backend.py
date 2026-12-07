"""Run an incident's BF-DCQO circuit with Qiskit, on IBM's simulator or a real IBM quantum computer.

agents/quantum_engine.py simulates BF-DCQO directly with numpy. This module
builds the very same circuit as a Qiskit QuantumCircuit, gate by gate:

* start:  RY on each qubit (ground state of -X + b Z, b = bias field)
* each of the Trotter steps:
    RZ  (bias fields and the problem's 1-body terms)
    RZZ (the problem's 2-body terms)
    RX  (transverse field)
    RY and S-H-RZZ-H-S (the counterdiabatic Y and YZ terms)
* measure every qubit

That gives three independent checks:

1. Same circuit: Qiskit's Statevector of the circuit is compared with the
   engine's state (fidelity 1.0 means identical).
2. Qiskit simulator: the whole bias-field loop runs with Qiskit's
   StatevectorSampler, then the final circuit is measured with the chosen
   number of shots.
3. IBM quantum computer: with IBM_QUANTUM_TOKEN in .env, the final circuit is
   transpiled for a real IBM device and sent there. Real hardware is noisy, so
   the share of shots that hit the best plan drops; that drop is the result.

Qiskit is imported lazily, so the rest of the app works without it.
"""

from __future__ import annotations

import math
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

import config.settings  # noqa: F401  (loads .env)
from agents.quantum_engine import (
    BF_CVAR, BF_ITERATIONS, BF_SHOTS_PER_ITERATION, BF_STALL, BF_TOTAL_TIME, BF_TROTTER_STEPS,
    Qubo, _bitstring, _schedule, _Space, bfdcqo_state, cd_alpha,
)

SHOT_CHOICES = (100, 250, 500, 1000, 2000, 4000)
SIM_BASIS = ["rz", "sx", "x", "cz"]  # IBM Heron native gates, for gate counts on the simulator
IBM_CHANNEL = "ibm_quantum_platform"


def qiskit_status() -> dict:
    """What can run here. Never returns the key itself."""
    status = {"qiskit": None, "ibm_runtime": None, "ibm_key": bool(os.getenv("IBM_QUANTUM_TOKEN", "").strip()),
              "ibm_backend": os.getenv("IBM_QUANTUM_BACKEND", "").strip() or None, "error": None}
    try:
        import qiskit
        status["qiskit"] = qiskit.__version__
    except Exception as exc:  # e.g. blocked by Windows Smart App Control
        status["error"] = f"Qiskit could not load: {exc}"
        return status
    try:
        import qiskit_ibm_runtime
        status["ibm_runtime"] = qiskit_ibm_runtime.__version__
    except Exception:
        pass
    return status


# ---------- the circuit ----------

def _start_angle(b: float) -> float:
    """RY angle that prepares the ground state of [[b, -1], [-1, -b]] (-X + b Z) from |0>."""
    _, vectors = np.linalg.eigh(np.array([[b, -1.0], [-1.0, -b]]))
    v0, v1 = vectors[:, 0]
    if v0 < 0:
        v0, v1 = -v0, -v1
    return 2 * math.atan2(v1, v0)


def bfdcqo_circuit(space: _Space, bias: np.ndarray, measure: bool = True,
                   steps: int = BF_TROTTER_STEPS, total: float = BF_TOTAL_TIME):
    """The engine's bfdcqo_state as a Qiskit circuit (qubit q = bit q, as in the engine)."""
    from qiskit import QuantumCircuit

    if space.higher_order_terms:
        raise ValueError("The Qiskit circuit supports 1- and 2-body (QUBO) problems only.")
    n = space.n
    j = space.j_sym
    qc = QuantumCircuit(n, name="BF-DCQO")
    for k in range(n):
        qc.ry(_start_angle(float(bias[k])), k)
    dt = total / steps
    pairs = [(a, b) for a in range(n) for b in range(a + 1, n) if abs(j[a, b]) > 1e-12]
    for step in range(steps):
        lam, dlam = _schedule((step + 0.5) * dt, total)
        alpha, _ = cd_alpha(space, bias, lam)
        qc.barrier(label=f"step {step + 1}")
        for k in range(n):  # exp(-i dt ((1-lam) b_k + lam h_k) Z_k)
            qc.rz(2 * dt * ((1 - lam) * bias[k] + lam * space.h[k]), k)
        for a, b in pairs:  # exp(-i dt lam J_ab Z_a Z_b)
            qc.rzz(2 * dt * lam * j[a, b], a, b)
        for k in range(n):  # exp(+i dt (1-lam) X_k)
            qc.rx(-2 * dt * (1 - lam), k)
        c = dt * dlam * (-2 * alpha)  # counterdiabatic: exp(-i c Y_k (h_k + sum_j J_kj Z_j)), qubit by qubit
        for k in range(n):
            qc.ry(2 * c * space.h[k], k)
            partners = [m for m in range(n) if m != k and abs(j[k, m]) > 1e-12]
            if partners:
                qc.sdg(k)
                qc.h(k)  # now Y_k looks like Z_k
                for m in partners:
                    qc.rzz(2 * c * j[k, m], k, m)
                qc.h(k)
                qc.s(k)
    if measure:
        qc.measure_all()
    return qc


def engine_fidelity(space: _Space, bias: np.ndarray) -> float:
    """|<engine state|Qiskit state>|^2 for the same bias fields: 1.0 = the same circuit."""
    from qiskit.quantum_info import Statevector

    qiskit_state = Statevector(bfdcqo_circuit(space, bias, measure=False)).data
    engine_state = bfdcqo_state(space, bias)
    return float(abs(np.vdot(engine_state, qiskit_state)) ** 2)


def _counts(pub_result) -> dict[int, int]:
    """Measured counts keyed by basis-state index (bit q = qubit q)."""
    return {int(key, 2): value for key, value in pub_result.data.meas.get_counts().items()}


def _ideal_probs(space: _Space, bias: np.ndarray) -> np.ndarray:
    from qiskit.quantum_info import Statevector

    return np.abs(Statevector(bfdcqo_circuit(space, bias, measure=False)).data) ** 2


def learn_bias(space: _Space, seed: int) -> tuple[np.ndarray, int, list[dict]]:
    """The BF-DCQO bias-field loop, with every circuit sampled by Qiskit's StatevectorSampler."""
    from qiskit.primitives import StatevectorSampler

    sampler = StatevectorSampler(seed=seed)
    bias = np.zeros(space.n)
    best_state, stall, history = None, 0, []
    for iteration in range(BF_ITERATIONS):
        counts = _counts(sampler.run([bfdcqo_circuit(space, bias)], shots=BF_SHOTS_PER_ITERATION).result()[0])
        samples = np.repeat(np.array(list(counts), dtype=int), list(counts.values()))
        energies = space.energies[samples]
        candidate = int(samples[np.argmin(energies)])
        hits = sum(v for s, v in counts.items() if space.optimal[s])
        history.append({"iteration": iteration + 1, "shots": BF_SHOTS_PER_ITERATION,
                        "best_share": round(hits / BF_SHOTS_PER_ITERATION, 4)})
        if best_state is None or space.energies[candidate] < space.energies[best_state] - 1e-12:
            best_state, stall = candidate, 0
        else:
            stall += 1
            if stall >= BF_STALL:
                break
        tail = samples[np.argsort(energies, kind="stable")[: max(1, int(BF_CVAR * len(samples)))]]
        bias = -space.z[tail].mean(axis=0)
    return bias, best_state, history


# ---------- results ----------

class MeasuredState(BaseModel):
    bits: str
    actions: list[str]
    shots: int
    share: float
    score: float
    optimal: bool


class QiskitRun(BaseModel):
    id: str
    incident_id: str
    target: Literal["simulator", "ibm"]
    status: Literal["running", "queued", "done", "error"]
    message: str = ""
    backend: str = ""
    qiskit_version: str = ""
    shots: int
    submitted_at: datetime
    finished_at: datetime | None = None
    job_id: str | None = None
    # the circuit
    qubits: int = 0
    fidelity_with_engine: float | None = Field(default=None, description="1.0 = Qiskit's circuit gives exactly the engine's state.")
    logical_depth: int = 0
    logical_two_qubit: int = 0
    transpiled_depth: int = 0
    transpiled_two_qubit: int = 0
    native_gates: dict[str, int] = Field(default_factory=dict)
    learning: list[dict] = Field(default_factory=list, description="Bias-field iterations on Qiskit's sampler.")
    qasm: str = ""
    # the answer
    best_bits: str = ""
    best_actions: list[str] = Field(default_factory=list)
    best_score: float | None = None
    found_optimum: bool | None = None
    agrees_with_engine: bool | None = None
    engine_bits: str = ""
    optimum_bits: str = ""
    ideal_best_share: float | None = Field(default=None, description="Share of shots expected on the best plan, noise-free.")
    measured_best_share: float | None = Field(default=None, description="Share of shots that measured the best plan.")
    shots_for_99: int | None = Field(default=None, description="Shots needed for a 99% chance of seeing the best plan once, at the measured rate.")
    top_states: list[MeasuredState] = Field(default_factory=list)
    runtime_ms: float | None = None
    quantum_seconds: float | None = None


def shots_for_99(share: float | None) -> int | None:
    if not share:
        return None
    if share >= 0.99:
        return 1
    return math.ceil(math.log(0.01) / math.log(1 - share))


def _score_results(run: QiskitRun, space: _Space, labels: list[str], counts: dict[int, int], ideal: np.ndarray) -> None:
    total = sum(counts.values())
    best = min(counts, key=lambda s: space.energies[s])
    ids = lambda bits: [labels[q] for q, bit in enumerate(bits) if bit == "1"]  # noqa: E731
    run.best_bits = _bitstring(best, space.n)
    run.best_actions = ids(run.best_bits)
    run.best_score = round(-float(space.energies[best]), 2)
    run.found_optimum = bool(space.optimal[best])
    run.agrees_with_engine = run.best_bits == run.engine_bits if run.engine_bits else None
    run.ideal_best_share = round(float(ideal[space.optimal].sum()), 4)
    run.measured_best_share = round(sum(v for s, v in counts.items() if space.optimal[s]) / total, 4)
    run.shots_for_99 = shots_for_99(run.measured_best_share)
    run.top_states = [
        MeasuredState(bits=_bitstring(s, space.n), actions=ids(_bitstring(s, space.n)), shots=v, share=round(v / total, 4),
                      score=round(-float(space.energies[s]), 2), optimal=bool(space.optimal[s]))
        for s, v in sorted(counts.items(), key=lambda item: -item[1])[:6]
    ]


def _two_qubit(ops: dict[str, int]) -> int:
    return sum(v for k, v in ops.items() if k in {"cz", "cx", "ecr", "rzz", "swap"})


class QiskitRunner:
    """Keeps the runs in memory. Simulator runs finish at once; IBM runs wait in IBM's queue."""

    def __init__(self):
        self.runs: dict[str, QiskitRun] = {}
        self._jobs: dict[str, tuple] = {}  # run id -> (job, space, labels, ideal, started)
        self._lock = threading.Lock()

    def for_incident(self, incident_id: str) -> list[QiskitRun]:
        with self._lock:
            ids = [r.id for r in self.runs.values() if r.incident_id == incident_id]
        for run_id in ids:
            self.refresh(run_id)
        return sorted((self.runs[i] for i in ids), key=lambda r: r.submitted_at, reverse=True)

    def clear(self) -> None:
        with self._lock:
            self.runs.clear()
            self._jobs.clear()

    def start(self, incident_id: str, qubo: Qubo, target: str, shots: int, seed: int, engine_bits: str = "") -> QiskitRun:
        status = qiskit_status()
        run = QiskitRun(id=uuid.uuid4().hex[:8], incident_id=incident_id, target=target, status="running",
                        shots=shots, submitted_at=datetime.now(timezone.utc), qiskit_version=status["qiskit"] or "",
                        engine_bits=engine_bits)
        with self._lock:
            self.runs[run.id] = run
        try:
            if not status["qiskit"]:
                raise RuntimeError(status["error"] or "Qiskit is not installed.")
            if target == "ibm" and not status["ibm_key"]:
                raise RuntimeError("Add IBM_QUANTUM_TOKEN to .env and restart the API to use an IBM quantum computer.")
            if target == "ibm" and not status["ibm_runtime"]:
                raise RuntimeError("Install qiskit-ibm-runtime (pip install -r requirements.txt).")
            self._prepare_and_run(run, qubo, target, shots, seed)
        except Exception as exc:
            run.status, run.message, run.finished_at = "error", _safe_error(exc), datetime.now(timezone.utc)
        return run

    def _prepare_and_run(self, run: QiskitRun, qubo: Qubo, target: str, shots: int, seed: int) -> None:
        from qiskit import qasm2, transpile
        from qiskit.primitives import StatevectorSampler

        started = time.perf_counter()
        space = _Space(qubo)
        run.qubits = space.n
        run.optimum_bits = _bitstring(int(np.argmin(space.energies)), space.n)
        bias, _, run.learning = learn_bias(space, seed)
        circuit = bfdcqo_circuit(space, bias)
        run.fidelity_with_engine = round(engine_fidelity(space, bias), 6)
        logical = circuit.remove_final_measurements(inplace=False)
        run.logical_depth, run.logical_two_qubit = logical.depth(), _two_qubit(dict(logical.count_ops()))
        run.qasm = qasm2.dumps(circuit)
        ideal = _ideal_probs(space, bias)
        if target == "simulator":
            native = transpile(circuit, basis_gates=SIM_BASIS, optimization_level=1, seed_transpiler=seed)
            self._record_native(run, native)
            run.backend = "Qiskit StatevectorSampler (ideal, noise-free)"
            result = StatevectorSampler(seed=seed + 1).run([circuit], shots=shots).result()[0]
            _score_results(run, space, qubo.labels, _counts(result), ideal)
            run.status, run.message = "done", "Ran on Qiskit's simulator."
            run.runtime_ms = round((time.perf_counter() - started) * 1000, 1)
            run.finished_at = datetime.now(timezone.utc)
            return
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

        service = QiskitRuntimeService(channel=IBM_CHANNEL, token=os.environ["IBM_QUANTUM_TOKEN"].strip(),
                                       instance=os.getenv("IBM_QUANTUM_INSTANCE", "").strip() or None)
        name = os.getenv("IBM_QUANTUM_BACKEND", "").strip()
        backend = service.backend(name) if name else service.least_busy(operational=True, simulator=False, min_num_qubits=space.n)
        native = generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=seed).run(circuit)
        self._record_native(run, native)
        run.backend = f"IBM {backend.name} ({backend.num_qubits} qubits, real hardware)"
        job = SamplerV2(mode=backend).run([native], shots=shots)
        run.job_id = job.job_id()
        run.status, run.message = "queued", "Sent to IBM. Real devices have a queue; this page checks every few seconds."
        with self._lock:
            self._jobs[run.id] = (job, space, qubo.labels, ideal, started)

    @staticmethod
    def _record_native(run: QiskitRun, native) -> None:
        ops = {k: int(v) for k, v in native.count_ops().items() if k not in {"measure", "barrier"}}
        run.native_gates = ops
        run.transpiled_depth = native.depth()
        run.transpiled_two_qubit = _two_qubit(ops)

    def refresh(self, run_id: str) -> QiskitRun | None:
        run = self.runs.get(run_id)
        entry = self._jobs.get(run_id)
        if run is None or entry is None or run.status not in ("queued", "running"):
            return run
        job, space, labels, ideal, started = entry
        try:
            raw = job.status()
            state = str(getattr(raw, "name", raw)).upper()
            if state in ("QUEUED", "INITIALIZING", "VALIDATING"):
                run.status, run.message = "queued", "Waiting in IBM's queue."
            elif state == "RUNNING":
                run.status, run.message = "running", "Running on the IBM quantum computer."
            elif state in ("ERROR", "CANCELLED"):
                run.status, run.message = "error", f"IBM reported the job as {state.lower()}."
                run.finished_at = datetime.now(timezone.utc)
                self._jobs.pop(run_id, None)
            elif state == "DONE":
                _score_results(run, space, labels, _counts(job.result()[0]), ideal)
                run.quantum_seconds = _quantum_seconds(job)
                run.status, run.message = "done", "Ran on a real IBM quantum computer."
                run.runtime_ms = round((time.perf_counter() - started) * 1000, 1)
                run.finished_at = datetime.now(timezone.utc)
                self._jobs.pop(run_id, None)
        except Exception as exc:
            run.status, run.message = "error", _safe_error(exc)
            run.finished_at = datetime.now(timezone.utc)
            self._jobs.pop(run_id, None)
        return run


def _quantum_seconds(job) -> float | None:
    """Seconds of QPU time IBM billed for the job, if it reports them."""
    for read in (lambda: job.metrics().get("usage", {}).get("quantum_seconds"),
                 lambda: job.metrics().get("usage", {}).get("seconds"),
                 lambda: job.usage()):
        try:
            value = read()
            if value is not None:
                return float(value)
        except Exception:
            continue
    return None


def _safe_error(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    token = os.getenv("IBM_QUANTUM_TOKEN", "").strip()
    if token:
        text = text.replace(token, "***")
    return text[:400]


runner = QiskitRunner()
