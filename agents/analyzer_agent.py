"""AnalyzerAgent: explains the likely cause of a detected incident."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.base import AIUnavailableError, KPIReading, KPIValues, LLMBaseAgent, parse_json_object
from agents.detection_agent import DetectionOutput

# Rule-based cause families, used when the AI is unavailable.
CAUSE_FAMILIES = (
    ("poor coverage or interference", {"Signal", "Dropped", "Handovers"},
     "Weak signal with dropped connections or many handovers usually means phones sit at the cell edge or see interference."),
    ("backhaul (transport link) degradation", {"Latency", "Jitter", "Ping"},
     "High latency, jitter or internet ping usually points at a congested or faulty backhaul link."),
    ("cell congestion (too many users for the capacity)", {"Congestion", "Download", "Upload", "Video"},
     "Slow speeds or poor video on a busy cell mean demand exceeds the cell capacity."),
)


class AnalyzerInput(BaseModel):
    incident_id: str
    reading: KPIReading
    worst: KPIValues
    detection: DetectionOutput
    trend: list[KPIReading] = Field(default_factory=list, max_length=8)
    mix: dict[str, dict[str, int]] = Field(default_factory=dict)


class KPIEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kpi: str
    value: float
    reason: str


class AnalyzerOutput(BaseModel):
    status: Literal["done", "ai_unavailable"]
    generation: Literal["ai", "rule_based"]
    message: str | None = None
    likely_cause: str
    evidence: list[KPIEvidence] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"]


class AnalyzerAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    likely_cause: str = Field(min_length=1, max_length=500)
    evidence: list[KPIEvidence] = Field(max_length=4)
    confidence: Literal["low", "medium", "high"]


def rule_based_analysis(payload: AnalyzerInput, message: str | None) -> AnalyzerOutput:
    kpis = payload.reading.kpis.model_dump()
    metrics = {item.metric for item in payload.detection.breaches} or {
        item.metric for item in payload.detection.predicted
    }
    causes = [(name, metrics & family, why) for name, family, why in CAUSE_FAMILIES if metrics & family]
    causes.sort(key=lambda item: -len(item[1]))
    if causes:
        names = " and ".join(name for name, _, _ in causes[:2])
        likely = f"Likely {names}. {causes[0][2]}"
    else:
        likely = "No single cause stands out; the KPIs are close to normal."
    evidence = [
        KPIEvidence(
            kpi=item.metric,
            value=kpis[item.metric],
            reason=f"{item.label}: {kpis[item.metric]:g}, normally about {item.normal:g}.",
        )
        for item in payload.detection.breaches[:4]
    ]
    return AnalyzerOutput(
        status="ai_unavailable" if message else "done",
        generation="rule_based",
        message=message,
        likely_cause=likely,
        evidence=evidence,
        confidence="low",
    )


class AnalyzerAgent(LLMBaseAgent):
    name = "AnalyzerAgent"
    role = "AI: explains the likely cause of the incident from the window KPIs, the bad KPIs and the recent trend."
    input_model = AnalyzerInput
    output_model = AnalyzerOutput

    def _input_summary(self, payload: AnalyzerInput) -> str:
        return f"{payload.detection.summary}"

    async def process(self, payload: AnalyzerInput) -> AnalyzerOutput:
        kpis = payload.reading.kpis.model_dump()
        prompt = json.dumps({
            "location": payload.detection.tower_name,
            "window_average_kpis": kpis,
            "worst_value_in_window": payload.worst.model_dump(),
            "kpis_judged_bad": [item.model_dump() for item in payload.detection.breaches],
            "detector_reason": payload.detection.reason,
            "phones_in_window": payload.mix,
            "forecast_warnings": [item.model_dump() for item in payload.detection.predicted],
            "previous_windows": [item.kpis.model_dump() for item in payload.trend],
        }, default=str)
        instructions = (
            "You are a telecom network analyst. Using only the supplied KPI data, explain the likely root "
            "cause of this incident for the optimisation engineer. Say 'likely', never certain. Return one "
            "JSON object without Markdown with exactly: likely_cause (at most three plain-English sentences), "
            "evidence (up to four objects with kpi, value, reason; value must equal the window average for "
            "that KPI), confidence (low, medium or high)."
        )
        try:
            response = await self.generate_model_text(prompt, instructions, max_output_tokens=700)
            answer = AnalyzerAnswer.model_validate(parse_json_object(response))
            for item in answer.evidence:
                if item.kpi not in kpis or abs(item.value - kpis[item.kpi]) > 0.01:
                    raise ValueError(f"evidence value for {item.kpi} does not match the reading")
            return AnalyzerOutput(status="done", generation="ai", **answer.model_dump())
        except AIUnavailableError as exc:
            return rule_based_analysis(payload, str(exc))
        except (ValueError, ValidationError) as exc:
            return rule_based_analysis(payload, f"AI answer was invalid ({exc}); rule-based analysis used.")
