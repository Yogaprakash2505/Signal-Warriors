"""Anomaly model: learns what is normal from the data instead of using fixed limits.

Training (scripts/import_kpi_workbooks.py) reads the older windows of all
locations and stores, for each KPI, its average, spread and the value that only
the worst 10% of windows go past (the learned limit). It also learns how the
total badness of a window is distributed. A new window is then scored:

* deviation: how many spreads a KPI sits on its bad side;
* unusual:   the share of past windows that were less bad, 0-100;
* risk:      the same, for all judged KPIs together.

The AI detector gets these numbers as evidence. When the AI cannot be reached
the model decides on its own, and the result says so. Retrain on new data and
every limit moves with it.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from agents.kpi_catalog import JUDGED, KPI_BY_KEY, KPI_KEYS
from api.data_sources import DATA_DIR

MODEL_FILE = DATA_DIR / "kpi_model.json"
LIMIT_QUANTILE = 0.90  # the learned limit: past it, a KPI is among the worst 10%
INCIDENT_RISK = 80  # model alone: worse than 80% of past windows
HIGH_RISK = 95
QUANTILES = np.linspace(0, 1, 101)


def _bad_side(key: str, values, mean: float, std: float):
    sign = -1 if KPI_BY_KEY[key].worse == "<" else 1
    return sign * (values - mean) / std


def _profile(frame: pd.DataFrame) -> dict:
    result = {}
    for key in KPI_KEYS:
        values = frame[key].astype(float)
        entry = {"mean": round(float(values.mean()), 4), "std": round(max(float(values.std(ddof=0)), 1e-6), 4),
                 "min": round(float(values.min()), 4), "max": round(float(values.max()), 4)}
        worse = KPI_BY_KEY[key].worse
        if worse:
            entry["limit"] = round(float(values.quantile(LIMIT_QUANTILE if worse == ">" else 1 - LIMIT_QUANTILE)), 3)
            bad = _bad_side(key, values, entry["mean"], entry["std"])
            entry["bad_quantiles"] = [round(float(q), 4) for q in np.quantile(bad, QUANTILES)]
        result[key] = entry
    return result


def _badness(deviations) -> float:
    return float(sum(max(0.0, value) ** 2 for value in deviations))


def train(windows: pd.DataFrame, samples: pd.DataFrame) -> dict:
    """windows: 15-measurement averages. samples: single measurements (for the live view)."""
    profile = _profile(windows)
    deviations = np.column_stack([
        _bad_side(kpi.key, windows[kpi.key].to_numpy(float), profile[kpi.key]["mean"], profile[kpi.key]["std"])
        for kpi in JUDGED
    ])
    badness = (np.clip(deviations, 0, None) ** 2).sum(axis=1)
    return {
        "note": "Learned by scripts/import_kpi_workbooks.py. Do not edit: retrain instead.",
        "trained_windows": len(windows), "trained_samples": len(samples),
        "limit_quantile": LIMIT_QUANTILE,
        "window": profile, "sample": _profile(samples),
        "badness_quantiles": [round(float(q), 4) for q in np.quantile(badness, QUANTILES)],
    }


def write_model(model: dict) -> None:
    MODEL_FILE.write_text(json.dumps(model, indent=1), encoding="utf-8")
    _load.cache_clear()


@lru_cache(maxsize=1)
def _load(path: str, modified: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def model() -> dict:
    return _load(str(MODEL_FILE), MODEL_FILE.stat().st_mtime)


def limit(key: str) -> float | None:
    return model()["window"][key].get("limit")


def past_limit(key: str, value: float, level: str = "window") -> bool:
    worse, learned = KPI_BY_KEY[key].worse, model()[level][key].get("limit")
    if worse is None:
        return False
    return value < learned if worse == "<" else value > learned


def score(kpis: dict) -> dict:
    """Evidence for one window: deviation and rarity per judged KPI, and the overall risk."""
    learned = model()
    evidence = {}
    for kpi in JUDGED:
        entry = learned["window"][kpi.key]
        deviation = float(_bad_side(kpi.key, float(kpis[kpi.key]), entry["mean"], entry["std"]))
        evidence[kpi.key] = {
            "deviation": round(deviation, 2),
            "unusual": round(float(np.interp(deviation, entry["bad_quantiles"], QUANTILES)) * 100),
            "past_limit": past_limit(kpi.key, float(kpis[kpi.key])),
        }
    badness = _badness(item["deviation"] for item in evidence.values())
    risk = int(round(float(np.interp(badness, learned["badness_quantiles"], QUANTILES)) * 100))
    return {"risk": risk, "evidence": evidence}


def judge(kpis: dict) -> dict:
    """The model's own verdict, used when the AI is unavailable and as its safety check."""
    result = score(kpis)
    worst_first = sorted((key for key, item in result["evidence"].items() if item["past_limit"]),
                         key=lambda key: -result["evidence"][key]["deviation"])
    incident = result["risk"] >= INCIDENT_RISK and bool(worst_first)
    severity = "healthy" if not incident else "high" if result["risk"] >= HIGH_RISK else "medium"
    return {**result, "severity": severity, "bad_kpis": worst_first if incident else []}


def public_limits() -> list[dict]:
    """What the pages need to draw limits and colours."""
    learned = model()
    return [
        {"key": key, "worse": KPI_BY_KEY[key].worse, "label": KPI_BY_KEY[key].label,
         "limit": learned["window"][key].get("limit"), "sample_limit": learned["sample"][key].get("limit"),
         "normal": learned["window"][key]["mean"],
         "range": [learned["window"][key]["min"], learned["window"][key]["max"]],
         "sample_range": [learned["sample"][key]["min"], learned["sample"][key]["max"]]}
        for key in KPI_KEYS
    ]
