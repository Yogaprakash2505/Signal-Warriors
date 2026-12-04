"""OptimizerAgent: the AI solution.

The language model reads the incident and the analyzer's likely cause, picks
remediation actions from the catalog, explains the issue in plain words, and
says whether a human must approve. Its plan is scored with the same model the
quantum solver uses (agents/action_plan.py) so the two can be compared.
If the AI is unavailable, a rule-based greedy plan is used and labelled so.
"""

import json
import time
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.action_plan import (
    ACTION_BY_ID,
    ACTION_IDS,
    ActionRef,
    PlanScore,
    Problem,
    action_refs,
    catalog_for_prompt,
    greedy_plan,
    score_plan,
)
from agents.analyzer_agent import AnalyzerOutput
from agents.base import AIUnavailableError, LLMBaseAgent, parse_json_object
from agents.detection_agent import DetectionOutput

LOW_RISK_ONLY = {"low"}


class OptimizerInput(BaseModel):
    incident_id: str
    detection: DetectionOutput
    analysis: AnalyzerOutput
    problem: Problem
    human_feedback: str | None = None


class AISolution(BaseModel):
    kind: Literal["ai"] = "ai"
    status: Literal["done", "ai_unavailable"]
    generation: Literal["ai", "rule_based"]
    method: str
    message: str | None = None
    issue_summary: str
    actions: list[ActionRef]
    steps: list[str]
    rationale: str
    evaluation: PlanScore
    runtime_ms: float
    owner_role: str
    human_approval_required: bool
    approval_reason: str


class OptimizerAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_summary: str = Field(min_length=1, max_length=500)
    selected_actions: list[str] = Field(max_length=8)
    rationale: str = Field(min_length=1, max_length=600)
    steps: list[str] = Field(max_length=6)
    human_approval_required: bool
    approval_reason: str = Field(min_length=1, max_length=300)


def owner_for(ids: list[str], detection: DetectionOutput) -> str:
    if not ids:
        return "noc_engineer"
    counts = Counter(ACTION_BY_ID[item].owner_role for item in ids)
    return counts.most_common(1)[0][0]


def approval_policy(ids: list[str], detection: DetectionOutput, ai_says: bool | None) -> tuple[bool, str]:
    """Human approval is required unless the plan is low-risk and the incident is not high severity."""
    risks = {ACTION_BY_ID[item].risk for item in ids}
    if detection.severity == "high":
        return True, "High-severity incident: a manager must approve any change."
    if risks - LOW_RISK_ONLY:
        return True, "The plan changes radio, transport or hardware configuration."
    if ai_says:
        return True, "The AI optimizer asked for human approval."
    return False, "Only low-risk actions on a non-critical incident: approved by policy."


class OptimizerAgent(LLMBaseAgent):
    name = "OptimizerAgent"
    role = "AI: describes the issue, picks remediation actions (the AI solution) and decides if a human must approve."
    input_model = OptimizerInput
    output_model = AISolution

    def _input_summary(self, payload: OptimizerInput) -> str:
        extra = " Includes reviewer/approver feedback." if payload.human_feedback else ""
        return f"Likely cause: {payload.analysis.likely_cause}{extra}"

    def _output_summary(self, output: AISolution) -> str:
        titles = ", ".join(item.title for item in output.actions) or "no action"
        return (
            f"AI solution ({output.generation.replace('_', '-')}): {titles} - score "
            f"{output.evaluation.score:g} ({output.evaluation.pct_of_best:g}% of best). "
            f"Human approval {'required' if output.human_approval_required else 'not required'}."
        )

    def _build(self, payload, ids, started, *, status, generation, message, issue, rationale, steps, ai_says):
        refs = action_refs(ids)
        required, reason = approval_policy(ids, payload.detection, ai_says)
        return AISolution(
            status=status,
            generation=generation,
            method=(
                "Language model chose actions from the catalog" if generation == "ai"
                else "Rule-based greedy choice (AI unavailable)"
            ),
            message=message,
            issue_summary=issue,
            actions=refs,
            steps=steps or [f"{item.title}: {item.description}" for item in refs] or [
                "No action improves the score enough; keep monitoring the next windows."
            ],
            rationale=rationale,
            evaluation=score_plan(payload.problem, ids),
            runtime_ms=round((time.perf_counter() - started) * 1000, 1),
            owner_role=owner_for(ids, payload.detection),
            human_approval_required=required,
            approval_reason=reason,
        )

    def _fallback(self, payload: OptimizerInput, started: float, message: str) -> AISolution:
        ids = greedy_plan(payload.problem)
        detection = payload.detection
        issue = (
            f"{detection.tower_name} has {len(detection.breaches)} KPI breach(es)"
            + (f" ({', '.join(detection.flags)})" if detection.flags else "")
            + f". {payload.analysis.likely_cause}"
        )
        return self._build(
            payload, ids, started,
            status="ai_unavailable", generation="rule_based", message=message,
            issue=issue,
            rationale="Added the action with the biggest score gain, one at a time, until no action improved the score.",
            steps=[], ai_says=None,
        )

    async def process(self, payload: OptimizerInput) -> AISolution:
        started = time.perf_counter()
        prompt = json.dumps({
            "incident": payload.detection.model_dump(mode="json"),
            "likely_cause": payload.analysis.likely_cause,
            "action_catalog": catalog_for_prompt(),
            "rules": {
                "conflicting_pairs": [["subband", "carrier"], ["tilt", "smallcell"]],
                "note": "Each extra simultaneous change adds coordination effort; pick only what is needed.",
            },
            "human_feedback": payload.human_feedback,
        }, default=str)
        instructions = (
            "You are a telecom network optimisation engineer. Pick the smallest set of actions from the "
            "action_catalog that fixes the breached KPIs, avoiding conflicting pairs. If human_feedback is "
            "given, follow it. Return one JSON object without Markdown with exactly: issue_summary (two plain "
            "sentences a new operator understands), selected_actions (array of catalog ids), rationale (why "
            "these actions), steps (up to six short instructions for the engineer), human_approval_required "
            "(boolean), approval_reason (one sentence). Never claim an action has been executed."
        )
        try:
            response = await self.generate_model_text(prompt, instructions, max_output_tokens=900)
            answer = OptimizerAnswer.model_validate(parse_json_object(response))
            unknown = [item for item in answer.selected_actions if item not in ACTION_IDS]
            if unknown:
                raise ValueError(f"unknown action ids {unknown}")
            ids = list(dict.fromkeys(answer.selected_actions))
            return self._build(
                payload, ids, started,
                status="done", generation="ai", message=None,
                issue=answer.issue_summary, rationale=answer.rationale,
                steps=answer.steps, ai_says=answer.human_approval_required,
            )
        except AIUnavailableError as exc:
            return self._fallback(payload, started, str(exc))
        except (ValueError, ValidationError) as exc:
            return self._fallback(payload, started, f"AI answer was invalid ({exc}); rule-based plan used.")
