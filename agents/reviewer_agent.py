"""ReviewerAgent: checks both solutions before they go to a human for approval.

Deterministic checks run first (evidence matches the data, no conflicting
actions, breached KPIs covered, plan close to the best possible). The language
model then adds a short consistency review. The verdict never approves a
change by itself: it only says whether the package is ready for the approver.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.analyzer_agent import AnalyzerOutput
from agents.base import AIUnavailableError, KPIReading, LLMBaseAgent, parse_json_object
from agents.comparison_agent import ComparisonOutput
from agents.detection_agent import DetectionOutput
from agents.optimizer_agent import AISolution
from agents.quantum_agent import QuantumSolution

MIN_PCT_OF_BEST = 90


class ReviewCheck(BaseModel):
    name: str
    passed: bool
    detail: str


class ReviewerInput(BaseModel):
    incident_id: str
    reading: KPIReading
    detection: DetectionOutput
    analysis: AnalyzerOutput
    ai: AISolution
    quantum: QuantumSolution
    comparison: ComparisonOutput


class ReviewerOutput(BaseModel):
    status: Literal["done", "ai_unavailable"]
    generation: Literal["ai", "rule_based"]
    message: str | None = None
    verdict: Literal["ready_for_approval", "needs_attention"]
    checks: list[ReviewCheck]
    notes: list[str] = Field(default_factory=list)
    recommended_solution: Literal["ai", "quantum"]


class ReviewerAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consistent: bool
    notes: list[str] = Field(max_length=4)


def run_checks(payload: ReviewerInput) -> list[ReviewCheck]:
    kpis = payload.reading.kpis.model_dump()
    bad_evidence = [
        item.kpi for item in payload.analysis.evidence
        if item.kpi not in kpis or abs(item.value - kpis[item.kpi]) > 0.01
    ]
    recommended = payload.ai if payload.comparison.recommended == "ai" else payload.quantum
    evaluation = recommended.evaluation
    checks = [
        ReviewCheck(
            name="Evidence matches the data",
            passed=not bad_evidence,
            detail="Every KPI value quoted by the analyzer matches the window average."
            if not bad_evidence else f"Values quoted for {', '.join(bad_evidence)} do not match the data.",
        ),
        ReviewCheck(
            name="No conflicting actions",
            passed=not evaluation.conflicts,
            detail="The recommended plan has no conflicting pair."
            if not evaluation.conflicts else f"Conflicts: {'; '.join(evaluation.conflicts)}.",
        ),
        ReviewCheck(
            name="Breached KPIs covered",
            passed=not evaluation.kpis_unaddressed,
            detail="Every breached KPI is addressed by at least one action."
            if not evaluation.kpis_unaddressed
            else f"Not addressed: {', '.join(evaluation.kpis_unaddressed)}.",
        ),
        ReviewCheck(
            name="Close to the best possible plan",
            passed=evaluation.pct_of_best >= MIN_PCT_OF_BEST,
            detail=f"Recommended plan reaches {evaluation.pct_of_best:g}% of the best possible (minimum {MIN_PCT_OF_BEST}%).",
        ),
        ReviewCheck(
            name="Advisory only",
            passed=True,
            detail="Nothing is changed on the network until a human approves and an engineer carries it out.",
        ),
    ]
    return checks


class ReviewerAgent(LLMBaseAgent):
    name = "ReviewerAgent"
    role = "AI + rules: reviews the analysis and both solutions, then sends the package for human approval."
    input_model = ReviewerInput
    output_model = ReviewerOutput

    def _input_summary(self, payload: ReviewerInput) -> str:
        return f"Reviewing incident {payload.incident_id}: {payload.comparison.headline}"

    def _output_summary(self, output: ReviewerOutput) -> str:
        failed = [item.name for item in output.checks if not item.passed]
        verdict = output.verdict.replace("_", " ")
        return f"Verdict: {verdict}." + (f" Failed checks: {', '.join(failed)}." if failed else " All checks passed.")

    async def process(self, payload: ReviewerInput) -> ReviewerOutput:
        checks = run_checks(payload)
        verdict = "ready_for_approval" if all(item.passed for item in checks) else "needs_attention"
        recommended = payload.comparison.recommended
        prompt = json.dumps({
            "incident": payload.detection.summary,
            "likely_cause": payload.analysis.likely_cause,
            "ai_solution": {"actions": [a.title for a in payload.ai.actions], "steps": payload.ai.steps},
            "quantum_solution": {"actions": [a.title for a in payload.quantum.actions]},
            "comparison": payload.comparison.headline,
            "checks": [item.model_dump() for item in checks],
        })
        instructions = (
            "You review a telecom remediation plan before a human approves it. Judge only whether the likely "
            "cause, the chosen actions and the steps are consistent with each other and with the breached KPIs. "
            "Return one JSON object without Markdown with exactly: consistent (boolean), notes (up to four short "
            "plain-English notes for the approver)."
        )
        try:
            response = await self.generate_model_text(prompt, instructions, max_output_tokens=400)
            answer = ReviewerAnswer.model_validate(parse_json_object(response))
            checks.append(ReviewCheck(
                name="AI consistency review",
                passed=answer.consistent,
                detail="The AI reviewer found the cause, actions and steps consistent."
                if answer.consistent else "The AI reviewer found an inconsistency; see notes.",
            ))
            if not answer.consistent:
                verdict = "needs_attention"
            return ReviewerOutput(
                status="done", generation="ai", verdict=verdict, checks=checks,
                notes=answer.notes, recommended_solution=recommended,
            )
        except (AIUnavailableError, ValueError, ValidationError) as exc:
            message = str(exc) if isinstance(exc, AIUnavailableError) else f"AI review answer was invalid ({exc})."
            return ReviewerOutput(
                status="ai_unavailable", generation="rule_based", message=message,
                verdict=verdict, checks=checks,
                notes=["The AI consistency review was skipped; only the rule-based checks ran."],
                recommended_solution=recommended,
            )
