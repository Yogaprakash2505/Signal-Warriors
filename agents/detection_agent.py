"""Incident detection for one tower window: threshold rules plus forecast risk.

This is the "calculation" step: no AI. A window is an incident when it
breaches at least one threshold rule, and a predicted incident when no rule
is breached yet but the forecaster gives at least a 40% chance of a breach
within the next hour.
"""

from typing import Literal

from pydantic import BaseModel, Field

from agents.base import BaseAgent, KPIReading
from agents.batch_source import TowerWindow
from agents.forecast_agent import MAX_HISTORY, MIN_HISTORY, forecast_kpis
from agents.monitor_agent import THRESHOLD_RULES, assess_kpis

FORECAST_HORIZON = 4  # 4 x 15 min = the next hour
# How far past its threshold a KPI must be to count as a fully severe breach.
BREACH_SCALE = {
    "RSRQ": 5, "SINR": 5, "Latency": 100, "PacketLoss": 5,
    "Throughput": 20, "CQI": 5, "Congestion": 2,
}


class Breach(BaseModel):
    label: str
    metric: str
    operator: Literal["<", ">"]
    threshold: float
    value: float
    severity_weight: float = Field(ge=0, le=1, description="0.4 at the threshold, 1.0 when far past it.")


class PredictedBreach(BaseModel):
    label: str
    metric: str
    probability: float
    minutes_ahead: int
    forecast_value: float | None


class DetectionInput(BaseModel):
    window: TowerWindow
    history: list[KPIReading] = Field(default_factory=list, max_length=MAX_HISTORY)


class DetectionOutput(BaseModel):
    tower_id: str
    tower_name: str
    status: Literal["incident", "predicted", "healthy"]
    severity: Literal["high", "medium", "low", "healthy"]
    risk_score: int = Field(ge=0, le=100)
    flags: list[str]
    breaches: list[Breach]
    predicted: list[PredictedBreach]
    forecast_status: Literal["done", "insufficient_history"]
    history_points: int
    summary: str


def breach_weight(metric: str, operator: str, threshold: float, value: float) -> float:
    excess = (threshold - value) if operator == "<" else (value - threshold)
    return round(0.4 + 0.6 * min(1.0, max(0.0, excess) / BREACH_SCALE[metric]), 3)


def detect(window: TowerWindow, history: list[KPIReading]) -> DetectionOutput:
    kpis = window.reading.kpis.model_dump()
    assessed = assess_kpis(kpis)
    breaches = [
        Breach(
            label=rule.label,
            metric=rule.metric,
            operator=rule.operator,
            threshold=rule.threshold,
            value=kpis[rule.metric],
            severity_weight=breach_weight(rule.metric, rule.operator, rule.threshold, kpis[rule.metric]),
        )
        for rule in THRESHOLD_RULES
        if rule.label in assessed["flags"]
    ]

    readings = [*history[-(MAX_HISTORY - 1):], window.reading]
    forecast = forecast_kpis(
        [item.kpis.model_dump() for item in readings],
        [item.timestamp for item in readings],
        horizon=FORECAST_HORIZON,
    )
    step_minutes = round(forecast.step_seconds / 60)
    predicted = [
        PredictedBreach(
            label=risk.label,
            metric=risk.metric,
            probability=risk.max_probability,
            minutes_ahead=(risk.first_step or 1) * step_minutes,
            forecast_value=risk.forecast_value,
        )
        for risk in forecast.early_warnings
    ]

    if breaches:
        status = "incident"
        severity = assessed["severity"]  # high for 4+ flags, else medium
    elif predicted:
        status, severity = "predicted", "low"
    else:
        status, severity = "healthy", "healthy"

    total_weight = sum(item.severity_weight for item in breaches) + sum(0.3 * item.probability for item in predicted)
    risk_score = int(round(min(100, 100 * total_weight / 4)))

    name = window.tower_name
    if status == "incident":
        summary = (
            f"{name}: {len(breaches)} KPI threshold breach(es) in this window "
            f"({', '.join(item.label for item in breaches)})."
        )
    elif status == "predicted":
        first = predicted[0]
        summary = (
            f"{name}: no breach yet, but {first.label} has a {first.probability:.0%} chance "
            f"within {first.minutes_ahead} minutes."
        )
    else:
        summary = f"{name}: all KPIs within thresholds and no breach expected in the next hour."
    if forecast.status == "insufficient_history":
        summary += f" Forecast starts after {MIN_HISTORY - forecast.history_points} more window(s)."

    return DetectionOutput(
        tower_id=window.tower_id,
        tower_name=name,
        status=status,
        severity=severity,
        risk_score=risk_score,
        flags=[item.label for item in breaches],
        breaches=breaches,
        predicted=predicted,
        forecast_status=forecast.status,
        history_points=forecast.history_points,
        summary=summary,
    )


class DetectionAgent(BaseAgent):
    name = "DetectionAgent"
    role = "Calculates threshold breaches and forecast breach risk for each tower window (no AI)."
    input_model = DetectionInput
    output_model = DetectionOutput

    def _output_summary(self, output: DetectionOutput) -> str:
        return output.summary

    async def process(self, payload: DetectionInput) -> DetectionOutput:
        return detect(payload.window, payload.history)
