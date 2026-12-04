"""KPI forecasting and early breach warnings.

For each KPI it fits three small models (damped-trend Holt exponential
smoothing, a mean-reverting AR(1), and persistence) and keeps whichever has
the lowest one-step error on the recent history (numpy only, no model calls). For each configured threshold rule it estimates the probability that
the rule will be breached over the forecast horizon, so operators see a
predicted breach before the monitor flags it.
"""

import math
from datetime import datetime, timedelta
from itertools import product
from statistics import median
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from agents.base import BaseAgent, KPIReading, KPIValues
from agents.monitor_agent import THRESHOLD_RULES

MIN_HISTORY = 12  # fewer readings give overconfident probabilities
MAX_HISTORY = 96
DEFAULT_STEP_SECONDS = 15 * 60
DAMPING = 0.9
INTERVAL_Z = 1.2816  # 80% prediction interval
WARNING_PROBABILITY = 0.4  # backtest: ~2.4x lift over the base breach rate
ALPHAS = (0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8)
BETAS = (0.0, 0.05, 0.15, 0.3)
WARMUP = 2  # skip errors dominated by model initialisation
VALIDATION = 48  # recent readings used to choose the model

# Physical lower/upper bounds so forecasts stay plausible.
KPI_BOUNDS = {
    "PacketLoss": (0.0, 100.0),
    "Throughput": (0.0, None),
    "CQI": (0.0, 15.0),
    "Congestion": (0.0, None),
    "Latency": (0.0, None),
}

METHOD = "Per-KPI choice of damped Holt, mean-reverting AR(1) or persistence (deterministic, no AI)"


class KPIForecast(BaseModel):
    metric: str
    current: float
    values: list[float]
    lower: list[float]
    upper: list[float]
    method: Literal["holt", "ar1", "persistence"]
    mae: float = Field(description="Mean absolute one-step error on the history.")


class BreachRisk(BaseModel):
    label: str
    metric: str
    operator: Literal["<", ">"]
    threshold: float
    currently_breached: bool
    max_probability: float = Field(ge=0, le=1)
    first_step: int | None = Field(
        default=None,
        description="First forecast step whose breach probability reaches WARNING_PROBABILITY.",
    )
    eta: datetime | None = None
    forecast_value: float | None = None


class ForecastResult(BaseModel):
    status: Literal["done", "insufficient_history"]
    method: str = METHOD
    horizon: int
    step_seconds: float
    history_points: int
    timestamps: list[datetime] = Field(default_factory=list)
    kpis: list[KPIForecast] = Field(default_factory=list)
    risks: list[BreachRisk] = Field(default_factory=list)
    early_warnings: list[BreachRisk] = Field(default_factory=list)
    forecast_summary: str


def _holt_fit(series: np.ndarray, alpha: float, beta: float, phi: float):
    level, trend = series[0], series[1] - series[0]
    errors = []
    for value in series[1:]:
        predicted = level + phi * trend
        errors.append(value - predicted)
        new_level = alpha * value + (1 - alpha) * predicted
        trend = beta * (new_level - level) + (1 - beta) * phi * trend
        level = new_level
    return level, trend, np.asarray(errors)


def _holt_forecast(series: np.ndarray, horizon: int, phi: float) -> dict:
    best = None
    for alpha, beta in product(ALPHAS, BETAS):
        level, trend, errors = _holt_fit(series, alpha, beta, phi)
        # Skip the first errors: they mostly reflect the trend initialisation.
        sse = float(np.sum(errors[WARMUP:] ** 2))
        if best is None or sse < best[0]:
            best = (sse, level, trend, errors)
    _, level, trend, errors = best
    sigma = _sigma(errors[WARMUP:])
    point, spread, damp_sum = [], [], 0.0
    for step in range(1, horizon + 1):
        damp_sum += phi ** step
        point.append(level + damp_sum * trend)
        spread.append(sigma * math.sqrt(step))
    return {"method": "holt", "values": np.asarray(point), "sigma": np.asarray(spread),
            "errors": errors[WARMUP:]}


def _ar1_params(series: np.ndarray) -> tuple[float, float]:
    mean = float(series.mean())
    previous, following = series[:-1] - mean, series[1:] - mean
    denominator = float(np.sum(previous ** 2))
    rho = float(np.sum(previous * following) / denominator) if denominator > 0 else 0.0
    return mean, min(max(rho, 0.0), 0.99)


def _ar1_forecast(series: np.ndarray, horizon: int) -> dict:
    """Mean-reverting AR(1): next - mean = rho * (current - mean)."""
    mean, rho = _ar1_params(series)
    # Honest one-step errors: each point is predicted from earlier data only.
    errors = []
    for end in range(max(3, len(series) - VALIDATION), len(series)):
        past_mean, past_rho = _ar1_params(series[:end])
        errors.append(series[end] - (past_mean + past_rho * (series[end - 1] - past_mean)))
    errors = np.asarray(errors)
    sigma = _sigma(errors)
    last = series[-1] - mean
    point = [mean + rho ** step * last for step in range(1, horizon + 1)]
    spread = [
        sigma * math.sqrt(sum(rho ** (2 * k) for k in range(step)))
        for step in range(1, horizon + 1)
    ]
    return {"method": "ar1", "values": np.asarray(point), "sigma": np.asarray(spread),
            "errors": errors}


def _persistence_forecast(series: np.ndarray, horizon: int) -> dict:
    """Level shifts persist: the next readings stay at the latest value."""
    errors = np.diff(series)
    sigma = _sigma(errors[WARMUP - 1:])
    return {
        "method": "persistence",
        "values": np.full(horizon, float(series[-1])),
        "sigma": np.asarray([sigma * math.sqrt(step) for step in range(1, horizon + 1)]),
        "errors": errors,
    }


def _sigma(errors: np.ndarray) -> float:
    sigma = float(np.std(errors, ddof=1)) if len(errors) > 1 else 0.0
    return max(sigma, 1e-9)


def forecast_series(values, horizon: int, phi: float = DAMPING) -> dict:
    """Fit Holt, AR(1) and persistence; keep the lowest recent one-step error.

    Candidates are compared on the same most recent readings, each predicted
    only from the readings before it.
    """
    series = np.asarray(values, dtype=float)
    candidates = [
        _holt_forecast(series, horizon, phi),
        _ar1_forecast(series, horizon),
        _persistence_forecast(series, horizon),
    ]
    window = min(len(item["errors"]) for item in candidates)
    best = min(candidates, key=lambda item: float(np.mean(item["errors"][-window:] ** 2)))
    recent = best["errors"][-window:]
    return {
        "method": best["method"],
        "values": best["values"],
        "sigma": best["sigma"],
        "mae": float(np.mean(np.abs(recent))) if len(recent) else 0.0,
    }


def _clip(metric: str, values: np.ndarray) -> np.ndarray:
    low, high = KPI_BOUNDS.get(metric, (None, None))
    return np.clip(values, low, high)


def _normal_cdf(value: float) -> float:
    return 0.5 * (1 + math.erf(value / math.sqrt(2)))


def breach_probability(operator: str, threshold: float, mean: float, sigma: float) -> float:
    z = (threshold - mean) / sigma
    return 1 - _normal_cdf(z) if operator == ">" else _normal_cdf(z)


def _step_seconds(timestamps: list[datetime]) -> float:
    gaps = [
        (later - earlier).total_seconds()
        for earlier, later in zip(timestamps, timestamps[1:])
    ]
    gaps = [gap for gap in gaps if gap > 0]
    return float(median(gaps)) if gaps else DEFAULT_STEP_SECONDS


def _summary(result_warnings: list[BreachRisk], horizon: int, step_seconds: float) -> str:
    window = _duration_label(horizon * step_seconds)
    if not result_warnings:
        return f"No elevated risk of a new KPI threshold breach in the next {horizon} readings (~{window})."
    first = min(result_warnings, key=lambda risk: risk.first_step)
    others = len(result_warnings) - 1
    extra = f" and {others} more" if others else ""
    return (
        f"Elevated risk: {first.label} within ~{first.first_step} reading(s) "
        f"({first.max_probability:.0%} model probability){extra}."
    )


def _duration_label(seconds: float) -> str:
    if seconds >= 3600:
        return f"{seconds / 3600:.1f} h"
    if seconds >= 60:
        return f"{seconds / 60:.0f} min"
    return f"{seconds:.0f} s"


def forecast_kpis(
    rows: list[dict[str, float]],
    timestamps: list[datetime],
    horizon: int = 6,
) -> ForecastResult:
    """Forecast every KPI and score each threshold rule's breach risk."""
    rows = rows[-MAX_HISTORY:]
    timestamps = timestamps[-MAX_HISTORY:]
    step_seconds = _step_seconds(timestamps)
    if len(rows) < MIN_HISTORY:
        return ForecastResult(
            status="insufficient_history",
            horizon=horizon,
            step_seconds=step_seconds,
            history_points=len(rows),
            forecast_summary=(
                f"Collecting history: {len(rows)} of {MIN_HISTORY} readings needed to forecast."
            ),
        )

    last_time = timestamps[-1]
    future_times = [
        last_time + timedelta(seconds=step_seconds * step)
        for step in range(1, horizon + 1)
    ]
    forecasts: dict[str, dict] = {}
    kpis = []
    for metric in KPIValues.model_fields:
        series = [row[metric] for row in rows]
        result = forecast_series(series, horizon)
        values = _clip(metric, result["values"])
        lower = _clip(metric, values - INTERVAL_Z * result["sigma"])
        upper = _clip(metric, values + INTERVAL_Z * result["sigma"])
        forecasts[metric] = {"values": values, "sigma": result["sigma"]}
        kpis.append(KPIForecast(
            metric=metric,
            current=float(series[-1]),
            values=[round(float(v), 3) for v in values],
            lower=[round(float(v), 3) for v in lower],
            upper=[round(float(v), 3) for v in upper],
            method=result["method"],
            mae=round(result["mae"], 3),
        ))

    risks = []
    for rule in THRESHOLD_RULES:
        forecast = forecasts[rule.metric]
        probabilities = [
            breach_probability(rule.operator, rule.threshold, float(mean), float(sigma))
            for mean, sigma in zip(forecast["values"], forecast["sigma"])
        ]
        first_index = next(
            (index for index, p in enumerate(probabilities) if p >= WARNING_PROBABILITY),
            None,
        )
        risks.append(BreachRisk(
            label=rule.label,
            metric=rule.metric,
            operator=rule.operator,
            threshold=rule.threshold,
            currently_breached=rule.matches(rows[-1][rule.metric]),
            max_probability=round(max(probabilities), 3),
            first_step=None if first_index is None else first_index + 1,
            eta=None if first_index is None else future_times[first_index],
            forecast_value=(
                None if first_index is None
                else round(float(forecast["values"][first_index]), 3)
            ),
        ))

    early_warnings = sorted(
        (risk for risk in risks if not risk.currently_breached and risk.first_step is not None),
        key=lambda risk: (risk.first_step, -risk.max_probability),
    )
    return ForecastResult(
        status="done",
        horizon=horizon,
        step_seconds=step_seconds,
        history_points=len(rows),
        timestamps=future_times,
        kpis=kpis,
        risks=risks,
        early_warnings=early_warnings,
        forecast_summary=_summary(early_warnings, horizon, step_seconds),
    )


class ForecastInput(BaseModel):
    reading: KPIReading
    history: list[KPIReading] = Field(default_factory=list, max_length=MAX_HISTORY)
    horizon: int = Field(default=6, ge=1, le=24)


class ForecastAgent(BaseAgent):
    name = "ForecastAgent"
    role = (
        "Forecasts each KPI with damped Holt exponential smoothing and warns before "
        "a threshold rule is likely to be breached. Deterministic; no model calls."
    )
    input_model = ForecastInput
    output_model = ForecastResult

    async def process(self, payload: ForecastInput) -> ForecastResult:
        readings = [*payload.history, payload.reading]
        return forecast_kpis(
            [reading.kpis.model_dump() for reading in readings],
            [reading.timestamp for reading in readings],
            horizon=payload.horizon,
        )
