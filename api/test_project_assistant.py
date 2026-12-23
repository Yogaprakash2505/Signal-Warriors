import unittest
from unittest.mock import patch

import httpx
from anthropic import APIStatusError
import openai

from api.project_assistant import (
    answer_project_question,
    load_knowledge_base,
    retrieve_facts,
)


class ProjectAssistantTest(unittest.TestCase):
    def test_threshold_question_retrieves_monitor_source(self):
        facts = load_knowledge_base()
        matches = retrieve_facts("When are latency and packet loss flagged?", facts)
        self.assertIn("kpi-thresholds", [fact["id"] for fact in matches])

    def test_chatbot_question_retrieves_its_knowledge_base_explanation(self):
        facts = load_knowledge_base()
        matches = retrieve_facts("How does the chatbot use its knowledge base?", facts)
        self.assertIn("project-chatbot", [fact["id"] for fact in matches])

    @patch("api.project_assistant.generate_text", return_value="Rules flag the row; AI explains the selected incident. [S1]")
    def test_problem_identification_documents_both_pipeline_and_snapshot_paths(self, generate_text):
        answer_project_question(
            "How is the problem identified by this AI model?",
            [],
        )
        prompt = generate_text.call_args.args[0]
        self.assertIn("DetectionAgent (calculation, no AI) applies the seven KPI threshold rules", prompt)

    @patch.dict("os.environ", {"SW_CLAUDE_MODEL": "claude-test-model", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""})
    @patch("api.project_assistant.generate_text", return_value="The assistant uses the configured model. [S1]")
    def test_ai_question_includes_configured_model_and_usage(self, generate_text):
        result = answer_project_question(
            "Where is AI used, and which model powers it?",
            [],
        )
        prompt = generate_text.call_args.args[0]
        self.assertIn("claude-test-model", prompt)
        self.assertIn("project chatbot", prompt)
        self.assertIn("likely root cause", prompt)
        self.assertTrue(any("config/settings.py" in source["paths"] for source in result["sources"]))

    @patch("api.project_assistant.generate_text", return_value="Congestion is flagged above 1. [S1]")
    def test_answer_uses_grounded_sources(self, generate_text):
        result = answer_project_question(
            "What is the congestion threshold?",
            [],
            tower_id="tower-1",
            selected_row=0,
        )
        self.assertTrue(result["grounded"])
        self.assertTrue(result["sources"])
        self.assertIn("agents/monitor_agent.py", result["sources"][0]["paths"])
        self.assertIn("Congestion is flagged", result["answer"])
        prompt = generate_text.call_args.args[0]
        self.assertIn("Congestion greater than 1", prompt)

    @patch("api.project_assistant.generate_text")
    def test_unrelated_question_does_not_call_model_or_guess(self, generate_text):
        welcome = {
            "role": "assistant",
            "content": "Ask me about the use case, dashboard, KPI thresholds, or architecture.",
        }
        previous_project_question = {
            "role": "user",
            "content": "How do I run the project?",
        }
        for question in (
            "Who won the 1998 World Cup?",
            "Who is the current president of France?",
        ):
            with self.subTest(question=question):
                result = answer_project_question(
                    question,
                    [welcome, previous_project_question],
                )
                self.assertFalse(result["grounded"])
                self.assertEqual(result["sources"], [])
                self.assertIn("couldn't find", result["answer"])
        generate_text.assert_not_called()

    @patch("api.project_assistant.generate_text", return_value="The monitor uses a strict threshold. [S1]")
    def test_short_follow_up_uses_previous_user_question_as_retrieval_context(self, generate_text):
        result = answer_project_question(
            "Why?",
            [{"role": "user", "content": "How is congestion flagged?"}],
        )
        self.assertTrue(result["grounded"])
        self.assertTrue(result["sources"])
        self.assertIn("Congestion greater than 1", generate_text.call_args.args[0])

    def test_model_failure_falls_back_to_quoting_retrieved_facts(self):
        failures = (
            RuntimeError("No AI key is set."),
            openai.APIStatusError(
                "denied",
                response=httpx.Response(403, request=httpx.Request("POST", "https://example.test")),
                body=None,
            ),
            APIStatusError(
                "denied",
                response=httpx.Response(403, request=httpx.Request("POST", "https://example.test")),
                body=None,
            ),
        )
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                with patch("api.project_assistant.generate_text", side_effect=failure):
                    result = answer_project_question("How is congestion flagged?", [])
                self.assertTrue(result["grounded"])
                self.assertEqual(result["generation"], "retrieval_fallback")
                self.assertIn("AI is unavailable", result["notice"])
                self.assertIn("Congestion", result["answer"])
                self.assertRegex(result["answer"], r"\[S\d\]")
                self.assertTrue(result["sources"])
        self.assertIn("HTTP 403", result["notice"])

    @patch("api.project_assistant.generate_text")
    def test_greeting_gets_a_reply_without_a_model_call(self, generate_text):
        result = answer_project_question("hi!", [])
        self.assertEqual(result["generation"], "none")
        self.assertIn("Ask me about", result["answer"])
        generate_text.assert_not_called()

    def test_tower_mention_focuses_on_that_towers_data(self):
        with patch("api.project_assistant.generate_text", return_value="Tower 02 summary. [S1]") as generate_text:
            result = answer_project_question("What does tower 2 look like?", [], tower_id="tower-1")
        self.assertEqual(result["sources"][0]["title"], "Current CSV summary for Tower 02")
        prompt = generate_text.call_args.args[0]
        self.assertIn("Tower 02", prompt)
        self.assertNotIn("Current CSV summary for Tower 01", prompt)

    def test_invalid_selected_record_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            answer_project_question(
                "Explain the selected record",
                [],
                tower_id="tower-1",
                selected_row=100000,
            )


if __name__ == "__main__":
    unittest.main()
