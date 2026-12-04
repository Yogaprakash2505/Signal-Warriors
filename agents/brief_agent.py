"""BriefAgent: the fully explained incident brief, written after the human decision."""

import json
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.analyzer_agent import AnalyzerOutput
from agents.base import AIUnavailableError, LLMBaseAgent, parse_json_object
from agents.comparison_agent import ComparisonOutput
from agents.detection_agent import DetectionOutput
from agents.optimizer_agent import AISolution
from agents.quantum_agent import QuantumSolution
from agents.reviewer_agent import ReviewerOutput


IST = timezone(timedelta(hours=5, minutes=30))


def ist(value: datetime) -> str:
    return value.astimezone(IST).strftime("%d %b %Y %H:%M IST")


class Decision(BaseModel):
    decision: Literal["approved", "rejected", "auto_approved"]
    solution: Literal["ai", "quantum"] | None = None
    approver: str
    approver_role: str
    comment: str = ""
    decided_at: datetime
    assignee: str | None = None
    assignee_role: str | None = None


class BriefSection(BaseModel):
    heading: str
    body: str
    bullets: list[str] = Field(default_factory=list)


class BriefInput(BaseModel):
    incident_id: str
    window_start: datetime
    detection: DetectionOutput
    analysis: AnalyzerOutput
    ai: AISolution
    quantum: QuantumSolution
    comparison: ComparisonOutput
    reviewer: ReviewerOutput
    decision: Decision
    work_status: str


class BriefOutput(BaseModel):
    status: Literal["done", "ai_unavailable"]
    generation: Literal["ai", "rule_based"]
    message: str | None = None
    title: str
    plain_summary: str
    sections: list[BriefSection]
    disclaimers: list[str]


class BriefAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    plain_summary: str = Field(min_length=1, max_length=700)


def build_sections(payload: BriefInput) -> list[BriefSection]:
    d, decision = payload.detection, payload.decision
    chosen = payload.ai if decision.solution == "ai" else payload.quantum
    sections = [
        BriefSection(
            heading="1. What happened",
            body=f"{d.summary} Window starting {ist(payload.window_start)}. Severity: {d.severity}; risk score {d.risk_score}/100.",
            bullets=[f"{b.label}: {b.value:g} (threshold {b.operator} {b.threshold:g})" for b in d.breaches]
            + [f"Forecast: {p.label} {p.probability:.0%} likely within {p.minutes_ahead} min" for p in d.predicted],
        ),
        BriefSection(
            heading="2. Why it likely happened",
            body=payload.analysis.likely_cause
            + (" (rule-based, AI unavailable)" if payload.analysis.generation == "rule_based" else ""),
            bullets=[f"{e.kpi} = {e.value:g}: {e.reason}" for e in payload.analysis.evidence],
        ),
        BriefSection(
            heading="3. The two solutions",
            body=payload.comparison.headline,
            bullets=[
                "AI solution: " + (", ".join(a.title for a in payload.ai.actions) or "no action")
                + f" (score {payload.ai.evaluation.score:g}, {payload.ai.evaluation.pct_of_best:g}% of best)",
                "Quantum solution: " + (", ".join(a.title for a in payload.quantum.actions) or "no action")
                + f" (score {payload.quantum.evaluation.score:g}, {payload.quantum.evaluation.pct_of_best:g}% of best)",
                *payload.comparison.reasons[:2],
            ],
        ),
        BriefSection(
            heading="4. Review",
            body=f"Reviewer verdict: {payload.reviewer.verdict.replace('_', ' ')}.",
            bullets=[f"{'Passed' if c.passed else 'FAILED'} - {c.name}: {c.detail}" for c in payload.reviewer.checks]
            + payload.reviewer.notes,
        ),
    ]
    if decision.decision == "rejected":
        sections.append(BriefSection(
            heading="5. Human decision",
            body=f"Rejected by {decision.approver} ({decision.approver_role}). No change will be made.",
            bullets=[f"Comment: {decision.comment}"] if decision.comment else [],
        ))
    else:
        who = "Approved by policy (low-risk plan)" if decision.decision == "auto_approved" else (
            f"Approved by {decision.approver} ({decision.approver_role})"
        )
        sections.append(BriefSection(
            heading="5. Human decision",
            body=f"{who} on {ist(decision.decided_at)}. Chosen: {'AI' if decision.solution == 'ai' else 'quantum'} solution.",
            bullets=[f"Comment: {decision.comment}"] if decision.comment else [],
        ))
        sections.append(BriefSection(
            heading="6. Who is fixing it and how",
            body=f"Assigned to {decision.assignee} ({decision.assignee_role}). Work status: {payload.work_status.replace('_', ' ')}.",
            bullets=chosen.steps,
        ))
    return sections


class BriefAgent(LLMBaseAgent):
    name = "BriefAgent"
    role = "AI: writes the fully explained brief after the human decision (what, why, solutions, decision, owner)."
    input_model = BriefInput
    output_model = BriefOutput

    def _input_summary(self, payload: BriefInput) -> str:
        return f"Incident {payload.incident_id}: decision {payload.decision.decision.replace('_', ' ')}."

    def _output_summary(self, output: BriefOutput) -> str:
        return f"{output.title}: {output.plain_summary.split('. ')[0]}."

    def _fallback(self, payload: BriefInput, message: str | None) -> BriefOutput:
        d, decision = payload.detection, payload.decision
        chosen = payload.ai if decision.solution == "ai" else payload.quantum
        title = f"{d.tower_name}: {d.flags[0] if d.flags else 'predicted KPI breach'}"
        if decision.decision == "rejected":
            outcome = f"{decision.approver} rejected the proposed fix, so nothing will be changed."
        else:
            actions = ", ".join(a.title.lower() for a in chosen.actions) or "monitoring only"
            outcome = (
                f"The {'AI' if decision.solution == 'ai' else 'quantum'} plan ({actions}) was approved and "
                f"{decision.assignee} is responsible for carrying it out."
            )
        summary = f"{d.summary} {payload.analysis.likely_cause.split('. ')[0].rstrip('.')}. {outcome}"
        return BriefOutput(
            status="ai_unavailable" if message else "done",
            generation="rule_based",
            message=message,
            title=title,
            plain_summary=summary,
            sections=build_sections(payload),
            disclaimers=DISCLAIMERS,
        )

    async def process(self, payload: BriefInput) -> BriefOutput:
        sections = build_sections(payload)
        prompt = json.dumps({"sections": [s.model_dump() for s in sections]})
        instructions = (
            "Write a brief for a network operations team using only the supplied sections. Return one JSON object "
            "without Markdown with exactly: title (under 12 words) and plain_summary (three or four sentences a "
            "newcomer understands: what happened, likely why, what was decided and who does it). Say 'likely' for "
            "causes and never claim the fix is already done unless the work status says resolved."
        )
        try:
            response = await self.generate_model_text(prompt, instructions, max_output_tokens=400)
            answer = BriefAnswer.model_validate(parse_json_object(response))
            return BriefOutput(
                status="done", generation="ai", title=answer.title,
                plain_summary=answer.plain_summary, sections=sections, disclaimers=DISCLAIMERS,
            )
        except AIUnavailableError as exc:
            return self._fallback(payload, str(exc))
        except (ValueError, ValidationError) as exc:
            return self._fallback(payload, f"AI brief answer was invalid ({exc}); rule-based brief used.")


DISCLAIMERS = [
    "KPI data comes from 15-minute demo capture files, not live radio telemetry.",
    "AI text can be wrong; the quantum result comes from a simulator, not quantum hardware.",
    "Nothing is changed on the network automatically; engineers carry out approved work.",
]
