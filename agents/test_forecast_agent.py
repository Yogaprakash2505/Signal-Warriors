import random
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi import HTTPException

from agents.base import KPIReading, KPIValues
from agents.kpi_model import limit, model
from agents.forecast_agent import (
    MIN_HISTORY,
    ForecastAgent,
    breach_probability,
    forecast_kpis,
    forecast_series,
)
from api.main import tower_forecast

START = datetime(2026, 12, 3, tzinfo=timezone.utc)
HEALTHY = {key: entry["mean"] for key, entry in model()["window"].items()}
LATENCY_LIMIT = limit("Latency")  # learned from the data, not hand-set
NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}


def series_rows(count: int, **overrides) -> tuple[list[dict], list[datetime]]:
    rows = []
    for index in range(count):
        row = dict(HEALTHY)
        for metric, values in overrides.items():
            row[metric] = values[index]
        rows.append(row)
    timestamps = [START + timedelta(minutes=15 * index) for index in range(count)]
    return rows, timestamps


class ForecastModelTest(unittest.TestCase):
    def test_insufficient_history_is_reported_not_guessed(self):
        rows, timestamps = series_rows(MIN_HISTORY - 1)
        result = forecast_kpis(rows, timestamps)
        self.assertEqual(result.status, "insufficient_history")
        self.assertEqual(result.kpis, [])
        self.assertIn("Collecting history", result.forecast_summary)

    def test_steady_healthy_readings_have_no_early_warnings(self):
        rows, timestamps = series_rows(20)
        result = forecast_kpis(rows, timestamps, horizon=4)
        self.assertEqual(result.status, "done")
        self.assertEqual(result.early_warnings, [])
        latency = next(kpi for kpi in result.kpis if kpi.metric == "Latency")
        self.assertEqual(latency.values, [round(HEALTHY["Latency"], 3)] * 4)
        self.assertIn("No elevated risk", result.forecast_summary)

    def test_rising_latency_trend_warns_before_the_threshold_is_crossed(self):
        rising = [LATENCY_LIMIT - 0.8 - 0.4 * (13 - index) for index in range(14)]  # ends just below the limit
        rows, timestamps = series_rows(14, Latency=rising)
        result = forecast_kpis(rows, timestamps, horizon=6)
        warning = next(risk for risk in result.early_warnings if risk.label == "High Latency")
        self.assertFalse(warning.currently_breached)
        # A straight line would cross at step 3; the damped trend is
        # deliberately conservative, so it may warn one reading later.
        self.assertLessEqual(warning.first_step, 4)
        self.assertGreater(warning.forecast_value, rising[-1])
        self.assertEqual(warning.eta, timestamps[-1] + timedelta(minutes=15 * warning.first_step))
        self.assertIn("High Latency", result.forecast_summary)

    def test_current_breaches_are_not_reported_as_early_warnings(self):
        rows, timestamps = series_rows(14, Latency=[LATENCY_LIMIT + 5] * 14)
        result = forecast_kpis(rows, timestamps)
        risk = next(item for item in result.risks if item.label == "High Latency")
        self.assertTrue(risk.currently_breached)
        self.assertNotIn("High Latency", [item.label for item in result.early_warnings])

    def test_forecasts_respect_physical_bounds(self):
        falling = [10 - index for index in range(12)]  # dropped connections heading below 0%
        rows, timestamps = series_rows(12, Dropped=falling)
        result = forecast_kpis(rows, timestamps, horizon=8)
        dropped = next(kpi for kpi in result.kpis if kpi.metric == "Dropped")
        self.assertGreaterEqual(min(dropped.values + dropped.lower), 0.0)

    def test_independent_noise_is_forecast_near_its_mean(self):
        generator = random.Random(3)
        noise = [100 + generator.gauss(0, 10) for _ in range(96)]
        result = forecast_series(noise, horizon=4)
        mean = sum(noise) / len(noise)
        self.assertLess(abs(result["values"][-1] - mean), 4)

    def test_uncertainty_band_widens_with_horizon(self):
        generator = random.Random(5)
        noise = [50 + generator.gauss(0, 5) for _ in range(40)]
        rows, timestamps = series_rows(40, Latency=noise)
        latency = next(kpi for kpi in forecast_kpis(rows, timestamps, horizon=6).kpis if kpi.metric == "Latency")
        widths = [upper - lower for upper, lower in zip(latency.upper, latency.lower)]
        self.assertEqual(widths, sorted(widths))

    def test_breach_probability_direction(self):
        self.assertAlmostEqual(breach_probability(">", 100, 100, 5), 0.5)
        self.assertGreater(breach_probability(">", 100, 110, 5), 0.9)
        self.assertGreater(breach_probability("<", 5, 2, 1), 0.9)
        self.assertLess(breach_probability("<", 5, 9, 1), 0.01)

    def test_step_interval_comes_from_reading_timestamps(self):
        rows, _ = series_rows(12)
        timestamps = [START + timedelta(seconds=2 * index) for index in range(12)]
        result = forecast_kpis(rows, timestamps, horizon=3)
        self.assertEqual(result.step_seconds, 2)
        self.assertEqual(result.timestamps[0], timestamps[-1] + timedelta(seconds=2))


class ForecastAgentTest(unittest.IsolatedAsyncioTestCase):
    async def test_agent_reports_its_summary_as_an_event(self):
        events = []
        rows, timestamps = series_rows(13)
        readings = [
            KPIReading(
                seq=index,
                timestamp=timestamps[index],
                tower_id="chennai",
                source="simulated",
                scenario="normal",
                kpis=KPIValues(**row),
            )
            for index, row in enumerate(rows)
        ]
        agent = ForecastAgent(event_sink=events.append)
        result = await agent.run(
            {"reading": readings[-1], "history": readings[:-1]},
            run_id="forecast-test",
        )
        self.assertEqual(result.history_points, 13)
        self.assertEqual([event.status for event in events], ["running", "done"])
        self.assertEqual(events[-1].output_summary, result.forecast_summary)


class ForecastApiTest(unittest.TestCase):
    def test_csv_forecast_starts_after_the_last_row(self):
        for tower_id in ("chennai", "tokyo"):
            with self.subTest(tower=tower_id):
                result = tower_forecast(tower_id, horizon=8)
                self.assertEqual(result["status"], "done")
                self.assertEqual(result["source"], "static_csv")
                self.assertEqual(len(result["kpis"]), 15)
                self.assertEqual(len(result["timestamps"]), 8)
                self.assertEqual(result["step_seconds"], 15 * 60)
                self.assertNotIn("file", result["tower"])

    def test_unknown_tower_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            tower_forecast("tower-9", horizon=8)
        self.assertEqual(raised.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
