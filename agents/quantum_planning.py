"""Shared output for the quantum answers of the network planning tools.

Each planner (routing, tower placement, spectrum) keeps its classical method
and adds a quantum answer: it writes its decision as a QUBO, solves it with
BF-DCQO (QAOA as a baseline) in agents/quantum_engine.py, decodes the answer
and scores it with the same network model as the classical answer, so the
two can be compared fairly.
"""

from pydantic import BaseModel, Field

from agents.quantum_engine import QuantumReport


class CompareRow(BaseModel):
    metric: str
    values: list[str]
    best: list[int] = Field(default_factory=list, description="Indexes of the best value(s) in this row.")
    hint: str = ""


class QuantumPlan(BaseModel):
    tool: str
    question: str = Field(description="The decision the qubits encode, in plain words.")
    formulation: str = Field(description="How the decision became a QUBO.")
    qubits: int
    decisions: list[str] = Field(description="The quantum answer in plain words.")
    columns: list[str]
    rows: list[CompareRow]
    verdict: str
    report: QuantumReport


def best_indexes(values: list[float], lower_is_better: bool) -> list[int]:
    target = min(values) if lower_is_better else max(values)
    return [index for index, value in enumerate(values) if abs(value - target) <= 1e-6 * max(1.0, abs(target))]
