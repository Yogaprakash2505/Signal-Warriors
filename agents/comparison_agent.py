"""ComparisonAgent: compares the AI and quantum solutions and picks the better one.

Deterministic. Both plans are scored with the same model (agents/action_plan),
and the exact best plan (found by checking all 256 combinations) is the
yardstick. A plan wins on quality when its score is higher; when both reach
the same quality, the AI/classical plan is recommended because it is cheaper
and runs on ordinary servers.
"""

from typing import Literal

from pydantic import BaseModel

from agents.action_plan import ACTION_BY_ID, Problem
from agents.base import BaseAgent
from agents.optimizer_agent import AISolution
from agents.quantum_agent import QuantumSolution

QUALITY_TOLERANCE = 0.05  # score points treated as equal


class ComparisonRow(BaseModel):
    criterion: str
    ai: str
    quantum: str
    better: Literal["ai", "quantum", "equal", "info"]
    explanation: str


class ComparisonInput(BaseModel):
    incident_id: str
    problem: Problem
    ai: AISolution
    quantum: QuantumSolution


class ComparisonOutput(BaseModel):
    winner: Literal["ai", "quantum", "tie"]
    recommended: Literal["ai", "quantum"]
    headline: str
    reasons: list[str]
    best_possible_score: float
    best_possible_actions: list[str]
    rows: list[ComparisonRow]


def _titles(ids: list[str]) -> str:
    return ", ".join(ACTION_BY_ID[item].title for item in ids) or "no action"


def compare(payload: ComparisonInput) -> ComparisonOutput:
    ai, quantum, problem = payload.ai, payload.quantum, payload.problem
    a, q = ai.evaluation, quantum.evaluation
    gap = a.score - q.score
    if gap > QUALITY_TOLERANCE:
        winner, recommended = "ai", "ai"
    elif gap < -QUALITY_TOLERANCE:
        winner, recommended = "quantum", "quantum"
    else:
        winner, recommended = "tie", "ai"

    ai_label = "AI solution" if ai.generation == "ai" else "AI solution (rule-based fallback)"
    same_plan = {item.id for item in ai.actions} == {item.id for item in quantum.actions}
    if winner == "tie":
        headline = (
            f"Both reached {'the same plan' if same_plan else 'equally good plans'} "
            f"({a.pct_of_best:g}% of the best possible). Recommended: {ai_label}, because it is "
            "faster, cheaper and runs on normal servers."
        )
    elif winner == "ai":
        headline = f"{ai_label} is better: score {a.score:g} vs {q.score:g} for the quantum solution."
    else:
        headline = f"Quantum solution is better: score {q.score:g} vs {a.score:g} for the {ai_label}."

    reasons = []
    if winner != "tie":
        better, worse = (a, q) if winner == "ai" else (q, a)
        reasons.append(
            f"It reaches {better.pct_of_best:g}% of the best possible plan, the other {worse.pct_of_best:g}%."
        )
        if len(better.kpis_unaddressed) < len(worse.kpis_unaddressed):
            reasons.append("It leaves fewer breached KPIs unaddressed.")
    else:
        reasons.append("Plan quality is equal, so cost and practicality decide.")
    reasons.append(
        f"Speed: AI {ai.runtime_ms:,.0f} ms vs quantum simulation {quantum.runtime_ms:,.0f} ms."
    )
    reasons.append(
        "The quantum result comes from a noise-free simulator. Real quantum hardware today adds noise, "
        "queueing time and cost, and at 8 variables it gives no speed advantage."
    )
    reasons.append(
        "Where quantum could matter: network-wide plans with hundreds of interacting actions, where exact "
        "search is impossible. That advantage is still unproven on real hardware."
    )

    def better_of(ai_value: float, q_value: float, higher_is_better: bool = True) -> str:
        if abs(ai_value - q_value) <= QUALITY_TOLERANCE:
            return "equal"
        return "ai" if (ai_value > q_value) == higher_is_better else "quantum"

    rows = [
        ComparisonRow(
            criterion="Chosen actions",
            ai=_titles([item.id for item in ai.actions]),
            quantum=_titles([item.id for item in quantum.actions]),
            better="info",
            explanation="Which remediation actions each solution would apply.",
        ),
        ComparisonRow(
            criterion="Plan score",
            ai=f"{a.score:g}",
            quantum=f"{q.score:g}",
            better=better_of(a.score, q.score),
            explanation="Benefit to the breached KPIs minus effort, overlap and conflict penalties. Higher is better.",
        ),
        ComparisonRow(
            criterion="% of best possible",
            ai=f"{a.pct_of_best:g}%",
            quantum=f"{q.pct_of_best:g}%",
            better=better_of(a.pct_of_best, q.pct_of_best),
            explanation=f"Compared with the exact best plan ({_titles(problem.best_actions)}, score {problem.best_score:g}).",
        ),
        ComparisonRow(
            criterion="Breached KPIs addressed",
            ai=f"{len(a.kpis_addressed)} of {len(problem.weights)}",
            quantum=f"{len(q.kpis_addressed)} of {len(problem.weights)}",
            better=better_of(len(a.kpis_addressed), len(q.kpis_addressed)),
            explanation="KPIs whose combined fix strength from the chosen actions is at least 0.5.",
        ),
        ComparisonRow(
            criterion="Conflicting actions",
            ai=str(len(a.conflicts)),
            quantum=str(len(q.conflicts)),
            better=better_of(len(a.conflicts), len(q.conflicts), higher_is_better=False),
            explanation="Pairs that should not change in the same maintenance window. Lower is better.",
        ),
        ComparisonRow(
            criterion="Compute time",
            ai=f"{ai.runtime_ms:,.0f} ms",
            quantum=f"{quantum.runtime_ms:,.0f} ms",
            better="ai" if ai.runtime_ms < quantum.runtime_ms else "quantum",
            explanation="Wall-clock time on this computer. AI time is mostly waiting for the language model.",
        ),
        ComparisonRow(
            criterion="How it was solved",
            ai=ai.method,
            quantum=f"BF-DCQO, {quantum.details.qubits} qubits, {quantum.details.report.bfdcqo.circuit}, best of {quantum.details.shots} shots",
            better="info",
            explanation="The technique behind each answer.",
        ),
        ComparisonRow(
            criterion="Hardware needed",
            ai="Ordinary server or cloud API",
            quantum="Quantum computer (simulated here on the CPU)",
            better="ai",
            explanation="Quantum hardware is scarce, queued and noisy today.",
        ),
        ComparisonRow(
            criterion="Explainability",
            ai="Gives a written reason and steps",
            quantum=f"Probability of best plan per shot: {quantum.details.probability_of_best:.0%}",
            better="ai",
            explanation="How easy it is for an engineer to understand why the plan was chosen.",
        ),
    ]
    return ComparisonOutput(
        winner=winner,
        recommended=recommended,
        headline=headline,
        reasons=reasons,
        best_possible_score=problem.best_score,
        best_possible_actions=problem.best_actions,
        rows=rows,
    )


class ComparisonAgent(BaseAgent):
    name = "ComparisonAgent"
    role = "Compares the AI and quantum solutions on the same scoring model and recommends one (no AI)."
    input_model = ComparisonInput
    output_model = ComparisonOutput

    def _input_summary(self, payload: ComparisonInput) -> str:
        return f"AI score {payload.ai.evaluation.score:g} vs quantum score {payload.quantum.evaluation.score:g}."

    def _output_summary(self, output: ComparisonOutput) -> str:
        return output.headline

    async def process(self, payload: ComparisonInput) -> ComparisonOutput:
        return compare(payload)
