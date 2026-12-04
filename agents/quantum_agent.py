"""Quantum solution for an incident: which fixes to apply.

The 8 candidate fixes are 8 qubits (1 = apply the fix). The plan score from
agents/action_plan.py is turned into a QUBO (minimise -score) and solved by
agents/quantum_engine.py:

* BF-DCQO (bias-field digitized counterdiabatic quantum optimisation, 2024)
  gives the quantum answer;
* QAOA (2014) runs on the same problem as a baseline;
* checking all 256 plans gives the exact best plan, which grades both.

Everything runs on an exact state-vector simulator of an ideal quantum
computer; there is no quantum hardware.
"""

import asyncio
import time
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from agents.action_plan import ACTIONS, ActionRef, PlanScore, Problem, action_refs, score_plan
from agents.base import BaseAgent
from agents.quantum_engine import BACKEND, BF_TROTTER_STEPS, QuantumReport, Qubo, solve


class QuantumState(BaseModel):
    bitstring: str  # qubit 0 first, 1 = apply the action
    actions: list[str]
    probability: float
    score: float


class QuantumDetails(BaseModel):
    algorithm: str = "BF-DCQO (bias-field digitized counterdiabatic quantum optimisation, 2024)"
    backend: str = BACKEND
    qubits: int
    layers: int = Field(description="Trotter steps per circuit run.")
    two_qubit_gates: int
    shots: int
    probability_of_best: float = Field(description="Chance a single shot returns the best possible plan.")
    best_found_in_shots: bool
    top_states: list[QuantumState]
    report: QuantumReport


class QuantumSolution(BaseModel):
    kind: Literal["quantum"] = "quantum"
    status: Literal["done", "error"] = "done"
    method: str = "BF-DCQO on a simulated 8-qubit quantum computer (QAOA as baseline)"
    message: str | None = None
    actions: list[ActionRef]
    steps: list[str]
    rationale: str
    evaluation: PlanScore
    runtime_ms: float
    details: QuantumDetails


class QuantumInput(BaseModel):
    incident_id: str
    problem: Problem


def problem_qubo(problem: Problem) -> Qubo:
    """score(x) = sum lin_i x_i - sum_{i<j} quad_ij x_i x_j; the QUBO minimises -score."""
    linear = -np.array(problem.linear, dtype=float)
    quadratic = np.triu(np.array(problem.quadratic, dtype=float), 1)
    return Qubo(linear, quadratic, labels=[action.id for action in ACTIONS])


def _ids(bits: str) -> list[str]:
    return [ACTIONS[q].id for q, bit in enumerate(bits) if bit == "1"]


def solve_incident(problem: Problem, seed: int = 0) -> tuple[list[str], QuantumDetails]:
    chosen, report = solve(problem_qubo(problem), "Choose incident fixes (8 qubits, 256 plans)", seed)
    bf = report.bfdcqo
    details = QuantumDetails(
        qubits=report.qubits,
        layers=BF_TROTTER_STEPS,
        two_qubit_gates=bf.two_qubit_gates,
        shots=bf.shots,
        probability_of_best=bf.probability_of_best,
        best_found_in_shots=bf.optimal,
        top_states=[
            QuantumState(bitstring=item.bits, actions=_ids(item.bits), probability=item.probability, score=round(-item.energy, 2))
            for item in bf.top_states
        ],
        report=report,
    )
    return [ACTIONS[q].id for q in chosen], details


class QuantumAgent(BaseAgent):
    name = "QuantumAgent"
    role = (
        "Solves the fix-selection QUBO with BF-DCQO (bias-field digitized counterdiabatic quantum "
        "optimisation) on a simulated quantum computer, with QAOA as a baseline and exact grading (no AI)."
    )
    input_model = QuantumInput
    output_model = QuantumSolution

    def _input_summary(self, payload: QuantumInput) -> str:
        return f"Incident {payload.incident_id}: choose from {len(ACTIONS)} actions (one qubit each)."

    def _output_summary(self, output: QuantumSolution) -> str:
        titles = ", ".join(item.title for item in output.actions) or "no action"
        qaoa = output.details.report.qaoa
        return (
            f"BF-DCQO picked: {titles} (score {output.evaluation.score:g}, "
            f"{output.evaluation.pct_of_best:g}% of best; P(best) per shot "
            f"{output.details.probability_of_best:.0%}"
            + (f", QAOA baseline {qaoa.probability_of_best:.0%}" if qaoa else "")
            + ")."
        )

    async def process(self, payload: QuantumInput) -> QuantumSolution:
        started = time.perf_counter()
        seed = sum(ord(ch) for ch in payload.incident_id)
        ids, details = await asyncio.to_thread(solve_incident, payload.problem, seed)
        runtime_ms = (time.perf_counter() - started) * 1000
        refs = action_refs(ids)
        evaluation = score_plan(payload.problem, ids)
        report = details.report
        rationale = (
            f"Encoded the {len(ACTIONS)} candidate fixes as {details.qubits} qubits and ran BF-DCQO: "
            f"{report.bfdcqo.circuit}. The final circuit returns the best plan with probability "
            f"{details.probability_of_best:.0%} per shot (random guessing: {report.random_guess_probability:.1%}). "
            f"{report.verdict}"
        )
        steps = [f"{item.title}: {item.description}" for item in refs] or [
            "No action improves the score enough to justify a change; keep monitoring."
        ]
        return QuantumSolution(
            actions=refs,
            steps=steps,
            rationale=rationale,
            evaluation=evaluation,
            runtime_ms=round(runtime_ms, 1),
            details=details,
        )
