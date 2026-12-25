"""How good is the project's KPI forecast? One step ahead, on windows it has not seen.

This is the classical forecaster of agents/forecast_agent.py. No quantum method
predicts KPIs in this project. "Always the average" is the simple rule to beat.
"""

import numpy as np

from agents.forecast_agent import MAX_HISTORY, WARNING_PROBABILITY, breach_probability, forecast_series
from agents.kpi_catalog import JUDGED
from agents.kpi_model import limit, past_limit
from experiments.workbooks import windows

TEST_WINDOWS = 60


def check(dataset: str, samples) -> dict:
    table, rows, totals = windows(samples), [], np.zeros(4, int)
    for kpi in JUDGED:
        errors, simple = [], []
        for _, frame in table.groupby("tower_id"):
            series = frame[kpi.key].to_numpy(float)
            tests = TEST_WINDOWS // table["tower_id"].nunique()
            for end in range(len(series) - tests, len(series)):
                past, actual = series[max(0, end - MAX_HISTORY):end], series[end]
                model = forecast_series(past, 1)
                errors.append(float(model["values"][0]) - actual)
                simple.append(float(past.mean()) - actual)
                chance = breach_probability(kpi.worse, limit(kpi.key), float(model["values"][0]), float(model["sigma"][0]))
                warned, bad = chance >= WARNING_PROBABILITY, past_limit(kpi.key, actual)
                totals += np.array([warned and bad, warned and not bad, bad and not warned, not bad and not warned], int)
        errors, simple = np.array(errors), np.array(simple)
        rows.append({"kpi": kpi.key, "name": kpi.name, "unit": kpi.unit, "tests": len(errors),
                     "mae": round(float(np.abs(errors).mean()), 3), "rmse": round(float(np.sqrt((errors ** 2).mean())), 3),
                     "simple_mae": round(float(np.abs(simple).mean()), 3), "simple_rmse": round(float(np.sqrt((simple ** 2).mean())), 3)})
    hit, false, missed, quiet = map(int, totals)
    return {"dataset": dataset, "kpis": rows, "alerts": {
        "correct_warnings": hit, "false_warnings": false, "missed_problems": missed, "correctly_quiet": quiet,
        "precision": round(hit / (hit + false), 3) if hit + false else None, "recall": round(hit / (hit + missed), 3) if hit + missed else None}}
