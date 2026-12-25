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

AI_ENV = {"ANTHROPIC_API_KEY": "test-key", "SW_CLAUDE_MODEL": "test-model", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}
NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}


def sample_window() -> TowerWindow:
    values = KPIValues(Signal=-98, Download=380, Upload=60, Latency=14.5, Jitter=3.5, Ping=75, Congestion=2.6, Dropped=85,
                       Handovers=3, Video=2, VoNR=50, Temperature=33, Battery=55, DataUsed=250, Duration=30)
    reading = KPIReading(
        seq=0, timestamp=datetime(2026, 12, 3, tzinfo=timezone.utc), tower_id="chennai",
        source="replay", scenario="15_min_capture_file", row_index=0, kpis=values,
    )
    return TowerWindow(tower_id="chennai", tower_name="Chennai", samples=15, reading=reading,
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
    def _client(self, **response):
        client = MagicMock()
        client.__enter__.return_value = client
        defaults = {"stop_reason": "end_turn", "stop_details": None, "content": []}
        client.beta.messages.create.return_value = SimpleNamespace(**{**defaults, **response})
        return client

    def _run(self, client):
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key", "SW_CLAUDE_MODEL": "", "SW_CLAUDE_EFFORT": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}):
            with patch("config.settings.anthropic.Anthropic", return_value=client):
                return generate_text("prompt", "instructions")

    def test_generate_text_rejects_incomplete_model_response(self):
        client = self._client(stop_reason="max_tokens")
        with self.assertRaisesRegex(RuntimeError, "status: incomplete; reason: max_tokens"):
            self._run(client)

    def test_generate_text_reports_a_refusal(self):
        client = self._client(stop_reason="refusal", stop_details=SimpleNamespace(category="cyber"))
        with self.assertRaisesRegex(RuntimeError, "status: refused; category: cyber"):
            self._run(client)

    def test_generate_text_calls_claude_and_joins_text_blocks(self):
        client = self._client(content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text="Hello "),
            SimpleNamespace(type="text", text="tower."),
        ])
        self.assertEqual(self._run(client), "Hello tower.")
        kwargs = client.beta.messages.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "claude-opus-5-5")
        self.assertEqual(kwargs["system"], "instructions")
        self.assertEqual(kwargs["output_config"], {"effort": "low"})
        self.assertEqual(kwargs["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", kwargs["betas"])
        self.assertNotIn("thinking", kwargs)

    def test_credit_error_is_reported_as_billing(self):
        from config.settings import describe_status_error
        text = describe_status_error(400, "Your credit balance is too low to access the Anthropic API.")
        self.assertIn("no API credits", text)
        self.assertNotIn("SW_CLAUDE_MODEL", text)

    def test_generate_text_needs_an_anthropic_key(self):
        with patch.dict("os.environ", NO_AI):
            with self.assertRaisesRegex(RuntimeError, "No AI key is set"):
                generate_text("prompt", "instructions")


class GroqTextTest(unittest.TestCase):
    ENV = {"GROQ_API_KEY": "gsk-test", "SW_GROQ_MODEL": "", "SW_AI_PROVIDER": "", "ANTHROPIC_API_KEY": "ak-test"}

    def _client(self, finish_reason="stop", content="Low SINR means interference."):
        client = MagicMock()
        client.__enter__.return_value = client
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(finish_reason=finish_reason, message=SimpleNamespace(content=content))],
        )
        return client

    def test_groq_key_selects_groq_even_when_a_claude_key_exists(self):
        client = self._client()
        with patch.dict("os.environ", self.ENV), patch("config.settings.openai.OpenAI", return_value=client) as make:
            self.assertEqual(generate_text("prompt", "instructions"), "Low SINR means interference.")
        self.assertEqual(make.call_args.kwargs["base_url"], "https://api.groq.com/openai/v1")
        self.assertEqual(make.call_args.kwargs["api_key"], "gsk-test")
        kwargs = client.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "openai/gpt-oss-120b")
        self.assertEqual(kwargs["messages"][0], {"role": "system", "content": "instructions"})

    def test_groq_cut_off_answer_is_rejected(self):
        with patch.dict("os.environ", self.ENV), patch("config.settings.openai.OpenAI", return_value=self._client("length", "")):
            with self.assertRaisesRegex(RuntimeError, "status: incomplete; reason: length"):
                generate_text("prompt", "instructions")

    def test_provider_can_be_forced_to_claude(self):
        from config.settings import get_provider
        with patch.dict("os.environ", {**self.ENV, "SW_AI_PROVIDER": "claude"}):
            self.assertEqual(get_provider(), "claude")


class AnalyzerTest(unittest.IsolatedAsyncioTestCase):
    async def test_uses_ai_answer_when_evidence_matches(self):
        answer = json.dumps({
            "likely_cause": "Likely interference from a neighbour cell.",
            "evidence": [{"kpi": "Signal", "value": -98, "reason": "Much weaker than normal."}],
            "confidence": "medium",
        })
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await AnalyzerAgent().run(analyzer_payload(), run_id="t")
        self.assertEqual(result.generation, "ai")
        self.assertEqual(result.evidence[0].kpi, "Signal")

    async def test_invented_values_fall_back_to_rule_based(self):
        answer = json.dumps({
            "likely_cause": "x",
            "evidence": [{"kpi": "Signal", "value": 99, "reason": "made up"}],
            "confidence": "high",
        })
        with patch.dict("os.environ", AI_ENV), patch("agents.base.generate_text", return_value=answer):
            result = await AnalyzerAgent().run(analyzer_payload(), run_id="t")
        self.assertEqual(result.generation, "rule_based")
        self.assertTrue(result.likely_cause.startswith("Likely "))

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
