import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from agents.action_plan import build_problem, greedy_plan
from agents.analyzer_agent import AnalyzerAgent
from agents.base import KPIReading, KPIValues
from agents.batch_source import TowerWindow
from agents.detection_agent import detect
from agents.optimizer_agent import OptimizerAgent
from config.settings import generate_text

AI_ENV = {"AI_API_KEY": "test-key", "AI_MODEL": "test-model"}
NO_AI = {"AI_API_KEY": "", "AIPG_API_KEY": "", "AI_MODEL": "", "AIPG_MODEL": ""}


def sample_window() -> TowerWindow:
    values = KPIValues(RSRP=-91, RSRQ=-18, SINR=3, Latency=125, PacketLoss=8, Throughput=15, CQI=4, Congestion=2)
    reading = KPIReading(
        seq=0, timestamp=datetime(2026, 12, 3, tzinfo=timezone.utc), tower_id="tower-1",
        source="replay", scenario="15_min_capture_file", row_index=0, kpis=values,
    )
    return TowerWindow(tower_id="tower-1", tower_name="Tower 01", samples=15, reading=reading,
                       minimum=values, maximum=values, worst=values)


def analyzer_payload():
    window = sample_window()
    return {
        "incident_id": "INC-0001",
        "reading": window.reading,
        "worst": window.worst,
        "detection": detect(window, []),
    }


class GenerateTextTest(unittest.TestCase):
    def test_generate_text_rejects_incomplete_model_response(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content=""))],
        )
        with patch.dict("os.environ", {"AI_API_KEY": "test-key"}):
            with patch("config.settings.get_openai_client", return_value=client):
                with patch("config.settings.get_model_name", return_value="test-model"):
                    with self.assertRaisesRegex(RuntimeError, "status: incomplete; reason: length"):
                        generate_text("prompt", "instructions")


class AnalyzerTest(unittest.IsolatedAsyncioTestCase):
    async def test_uses_ai_answer_when_evidence_matches(self):
        answer = json.dumps({
            "likely_cause": "Likely interference from a neighbour cell.",
            "evidence": [{"kpi": "SINR", "value": 3, "reason": "Below 5 dB."}],
            "confidence": "medium",
        })
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await AnalyzerAgent().run(analyzer_payload(), run_id="t")
        self.assertEqual(result.generation, "ai")
        self.assertEqual(result.evidence[0].kpi, "SINR")

    async def test_invented_values_fall_back_to_rule_based(self):
        answer = json.dumps({
            "likely_cause": "x",
            "evidence": [{"kpi": "SINR", "value": 99, "reason": "made up"}],
            "confidence": "high",
        })
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await AnalyzerAgent().run(analyzer_payload(), run_id="t")
        self.assertEqual(result.generation, "rule_based")
        self.assertIn("interference", result.likely_cause)

    async def test_without_a_key_uses_rule_based_analysis(self):
        with patch.dict("os.environ", NO_AI):
            result = await AnalyzerAgent().run(analyzer_payload(), run_id="t")
        self.assertEqual(result.status, "ai_unavailable")
        self.assertEqual(result.generation, "rule_based")
        self.assertTrue(result.evidence)


class OptimizerTest(unittest.IsolatedAsyncioTestCase):
    async def _payload(self):
        payload = analyzer_payload()
        with patch.dict("os.environ", NO_AI):
            analysis = await AnalyzerAgent().run(payload, run_id="t")
        return {
            "incident_id": "INC-0001",
            "detection": payload["detection"],
            "analysis": analysis,
            "problem": build_problem(payload["detection"]),
        }

    async def test_ai_plan_is_scored_and_high_severity_needs_approval(self):
        answer = json.dumps({
            "issue_summary": "Interference and backhaul problems. Users see slow data.",
            "selected_actions": ["power", "reroute"],
            "rationale": "Fix interference and backhaul.",
            "steps": ["Lower neighbour power.", "Reroute backhaul."],
            "human_approval_required": False,
            "approval_reason": "Routine.",
        })
        payload = await self._payload()
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await OptimizerAgent().run(payload, run_id="t")
        self.assertEqual(result.generation, "ai")
        self.assertEqual([a.id for a in result.actions], ["power", "reroute"])
        self.assertTrue(result.human_approval_required)  # high severity overrides the AI
        self.assertLessEqual(result.evaluation.pct_of_best, 100)

    async def test_unknown_action_falls_back_to_greedy(self):
        answer = json.dumps({
            "issue_summary": "x", "selected_actions": ["reboot_everything"], "rationale": "x",
            "steps": [], "human_approval_required": True, "approval_reason": "x",
        })
        payload = await self._payload()
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await OptimizerAgent().run(payload, run_id="t")
        self.assertEqual(result.generation, "rule_based")
        self.assertEqual([a.id for a in result.actions], sorted(
            greedy_plan(payload["problem"]), key=["tilt", "power", "subband", "loadbalance", "reroute", "qos", "carrier", "smallcell"].index,
        ))


if __name__ == "__main__":
    unittest.main()
