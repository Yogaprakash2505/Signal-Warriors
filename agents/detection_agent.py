"""DetectionAgent: the AI decides which locations have a problem.

There are no hand-written limits. For every 15-minute window:

1. The anomaly model (agents/kpi_model.py) measures how unusual each KPI is
   compared with what it learned from the data, and the forecaster looks one
   hour ahead. These are measurements, not decisions.
2. The language model reads that evidence for all locations in ONE call and
   decides: healthy or incident, how severe, which KPIs are bad, and why.
3. The answer is checked. A KPI is only accepted as bad if it really sits on
   its bad side. If the model rates a window "high" the AI cannot make it
   lower, because high severity is what triggers 2-of-3 human approval.

If the AI cannot be reached, or its answer for a location is unusable, the
anomaly model decides for that location and the result says so.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.base import AIUnavailableError, KPIReading, LLMBaseAgent, parse_json_object
from agents.batch_source import TowerWindow
from agents.forecast_agent import MAX_HISTORY, MIN_HISTORY, forecast_kpis
from agents.kpi_catalog import JUDGED, JUDGED_KEYS, KPI_BY_KEY
from agents.kpi_model import judge, limit, model

FORECAST_HORIZON = 4  # 4 x 15 min = the next hour
ORDINARY_VARIATION = 1.0  # KPIs closer to normal than this are not worth the AI's attention
FULL_WEIGHT_DEVIATION = 3.0  # spreads from normal that count as fully severe


class Breach(BaseModel):
    """One KPI that was judged bad. `threshold` is the learned limit, shown for reference."""
    label: str
    metric: str
    operator: Literal["<", ">"]
    threshold: float
    value: float
    normal: float
    deviation: float = Field(description="Spreads from normal, on the bad side.")
    severity_weight: float = Field(ge=0, le=1, description="0.4 when slightly unusual, 1.0 when far from normal.")


class PredictedBreach(BaseModel):
    label: str
    metric: str
    probability: float
    minutes_ahead: int
    forecast_value: float | None


class LocationInput(BaseModel):
    window: TowerWindow
    history: list[KPIReading] = Field(default_factory=list, max_length=MAX_HISTORY)


class DetectionInput(BaseModel):
    locations: list[LocationInput] = Field(min_length=1)


class DetectionOutput(BaseModel):
    tower_id: str
    tower_name: str
    status: Literal["incident", "predicted", "healthy"]
    severity: Literal["high", "medium", "low", "healthy"]
    risk_score: int = Field(ge=0, le=100, description="Share of past windows that were less bad than this one.")
    flags: list[str]
    breaches: list[Breach]
    predicted: list[PredictedBreach]
    forecast_status: Literal["done", "insufficient_history"]
    history_points: int
    summary: str
    generation: Literal["ai", "model"]  # who decided
    reason: str
    model_severity: Literal["high", "medium", "healthy"]  # the anomaly model's own opinion
    safety_raised: bool = False  # the model's "high" overruled a lower AI answer


class DetectionBatch(BaseModel):
    status: Literal["done", "ai_unavailable"]
    message: str | None = None
    locations: list[DetectionOutput]


class LocationVerdict(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    severity: Literal["healthy", "medium", "high"]
    bad_kpis: list[str] = Field(default_factory=list, max_length=len(JUDGED_KEYS))
    reason: str = Field(default="The AI sees only normal variation here.", min_length=1, max_length=400)


def _weight(deviation: float) -> float:
    return round(0.4 + 0.6 * min(1.0, max(0.0, deviation - 1.0) / (FULL_WEIGHT_DEVIATION - 1.0)), 3)


def _forecast(window: TowerWindow, history: list[KPIReading]):
    readings = [*history[-(MAX_HISTORY - 1):], window.reading]
    result = forecast_kpis(
        [item.kpis.model_dump() for item in readings], [item.timestamp for item in readings], horizon=FORECAST_HORIZON,
    )
    step_minutes = round(result.step_seconds / 60)
    predicted = [
        PredictedBreach(label=risk.label, metric=risk.metric, probability=risk.max_probability,
                        minutes_ahead=(risk.first_step or 1) * step_minutes, forecast_value=risk.forecast_value)
        for risk in result.early_warnings
    ]
    return result, predicted


def _model_reason(verdict: dict) -> str:
    if verdict["severity"] == "healthy":
        return "The anomaly model sees nothing unusual enough to act on."
    return f"The anomaly model rates this window worse than {verdict['risk']}% of the windows it learned from."


def assemble(window: TowerWindow, history: list[KPIReading], verdict: dict, answer: LocationVerdict | None) -> DetectionOutput:
    """Turn the AI answer (or, without one, the anomaly model's verdict) into a checked result."""
    kpis = window.reading.kpis.model_dump()
    evidence = verdict["evidence"]
    severity, bad, reason, raised = verdict["severity"], verdict["bad_kpis"], _model_reason(verdict), False
    if answer is not None:
        chosen = [key for key in dict.fromkeys(answer.bad_kpis) if key in evidence and evidence[key]["deviation"] > 0]
        if answer.severity != "healthy" and not chosen:
            answer = None  # it reports a problem but names no KPI that is really bad
        elif verdict["severity"] == "high" and answer.severity != "high":
            raised = True
            bad = list(dict.fromkeys([*bad, *chosen]))
            reason = (f"{answer.reason} Safety check: the AI said {answer.severity}, but the anomaly model rates this "
                      f"window worse than {verdict['risk']}% of past windows, so it stays high.")
        else:
            severity, reason = answer.severity, answer.reason
            bad = chosen if severity != "healthy" else []
    breaches = [
        Breach(
            label=KPI_BY_KEY[key].label, metric=key, operator=KPI_BY_KEY[key].worse, threshold=limit(key),
            value=kpis[key], normal=model()["window"][key]["mean"],
            deviation=evidence[key]["deviation"], severity_weight=_weight(evidence[key]["deviation"]),
        )
        for key in sorted(bad, key=lambda key: -evidence[key]["deviation"])
    ]

    forecast, predicted = _forecast(window, history)
    bad_metrics = {item.metric for item in breaches}
    predicted = [item for item in predicted if item.metric not in bad_metrics]
    name = window.tower_name
    if severity != "healthy":
        status = "incident"
        summary = f"{name}: {severity} severity, {len(breaches)} KPI(s) judged bad ({', '.join(b.label for b in breaches)})."
    elif predicted:
        status, severity = "predicted", "low"
        first = predicted[0]
        summary = (f"{name}: healthy now, but the forecast gives {first.label} a {first.probability:.0%} chance "
                   f"within {first.minutes_ahead} minutes.")
    else:
        status = "healthy"
        summary = f"{name}: healthy, and no problem expected in the next hour."
    if forecast.status == "insufficient_history":
        summary += f" Forecast starts after {MIN_HISTORY - forecast.history_points} more window(s)."

    return DetectionOutput(
        tower_id=window.tower_id, tower_name=name, status=status, severity=severity,
        risk_score=verdict["risk"], flags=[item.label for item in breaches], breaches=breaches, predicted=predicted,
        forecast_status=forecast.status, history_points=forecast.history_points, summary=summary,
        generation="ai" if answer is not None else "model", reason=reason,
        model_severity=verdict["severity"], safety_raised=raised,
    )


def detect(window: TowerWindow, history: list[KPIReading]) -> DetectionOutput:
    """The anomaly model on its own (no AI call)."""
    return assemble(window, history, judge(window.reading.kpis.model_dump()), None)


INSTRUCTIONS = (
    "You are the detection engineer of a 5G network operations centre. Each location sends the average of 15 phone "
    "measurements. Only KPIs worse than ordinary variation are listed, as [value, deviation]: deviation is how many "
    "standard deviations it sits on its BAD side. KPIs that are not listed are fine. overall_unusual is the percentage "
    "of past windows that were less bad when all KPIs are combined. Decide which locations have a real problem for "
    "their users. Operators stop trusting a detector that cries wolf: over time about 80 in 100 windows are healthy, "
    "14 medium and only 6 high. One KPI below 2 with nothing related going bad is healthy. Medium needs one KPI around "
    "2 or more, or two related KPIs bad together (coverage: Signal, Dropped, Handovers; transport: Latency, Jitter, "
    "Ping; capacity: Congestion, Download, Upload, Video). High needs that to be severe: a KPI around 3, or several "
    "KPIs near 2 at once. Return one JSON object without Markdown: {\"healthy\": [ids], \"problems\": [{\"id\", "
    "\"severity\" (medium or high), \"bad_kpis\" (KPI keys, worst first), \"reason\" (one short sentence in simple "
    "English naming the bad KPIs and what phone users would notice; use only the listed KPIs, no statistics words)}]}. "
    "Every location goes in exactly one of the two lists."
)


class DetectionAgent(LLMBaseAgent):
    name = "DetectionAgent"
    role = "AI: reads the evidence for every location and decides which ones have a problem, how severe it is and why."
    input_model = DetectionInput
    output_model = DetectionBatch
    timeout_seconds = 45  # the whole window waits for this step

    def _input_summary(self, payload: DetectionInput) -> str:
        return f"{len(payload.locations)} locations, {len(JUDGED)} judged KPIs each."

    def _output_summary(self, output: DetectionBatch) -> str:
        bad = [f"{item.tower_name} ({item.severity})" for item in output.locations if item.status == "incident"]
        by_ai = sum(item.generation == "ai" for item in output.locations)
        who = f"AI judged {by_ai} of {len(output.locations)} locations" if by_ai else "Anomaly model judged all locations (AI unavailable)"
        return f"{who}. " + (f"Problems: {', '.join(bad)}." if bad else "No problems now.")

    async def process(self, payload: DetectionInput) -> DetectionBatch:
        verdicts = {item.window.tower_id: judge(item.window.reading.kpis.model_dump()) for item in payload.locations}
        prompt = json.dumps({
            "kpis": {kpi.key: f"{kpi.name}, {kpi.unit or 'count'}, bad when {'low' if kpi.worse == '<' else 'high'}" for kpi in JUDGED},
            "locations": [
                {"id": item.window.tower_id, "overall_unusual": verdicts[item.window.tower_id]["risk"],
                 "kpis": {key: [round(getattr(item.window.reading.kpis, key), 1), round(e["deviation"], 1)]
                          for key, e in verdicts[item.window.tower_id]["evidence"].items()
                          if e["deviation"] >= ORDINARY_VARIATION}}
                for item in payload.locations
            ],
        }, separators=(",", ":"))
        answers, message = {}, None
        try:
            parsed = parse_json_object(await self.generate_model_text(prompt, INSTRUCTIONS, max_output_tokens=800))
            for entry in [*({"id": item, "severity": "healthy"} for item in parsed.get("healthy", [])), *parsed.get("problems", [])]:
                try:
                    verdict = LocationVerdict.model_validate(entry)
                except ValidationError:
                    continue  # the anomaly model decides for this location
                answers[verdict.id] = verdict
            if not set(answers) & set(verdicts):
                message = "AI answer was invalid (no usable locations); the anomaly model decided."
        except AIUnavailableError as exc:
            message = f"{exc} The anomaly model decided."
        except (ValueError, TypeError, AttributeError) as exc:
            message = f"AI answer was invalid ({exc}); the anomaly model decided."
        return DetectionBatch(
            status="ai_unavailable" if message else "done", message=message,
            locations=[
                assemble(item.window, item.history, verdicts[item.window.tower_id], answers.get(item.window.tower_id))
                for item in payload.locations
            ],
        )
