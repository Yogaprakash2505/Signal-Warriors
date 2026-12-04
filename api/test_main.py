import unittest
from unittest.mock import patch

from fastapi import HTTPException

from api.main import (
    ProjectChatRequest,
    chat_about_project,
    get_tower,
    list_towers,
    tower_snapshot,
)


class TowerApiTest(unittest.TestCase):
    def test_tower_list_is_allowlisted(self):
        towers = list_towers()
        self.assertEqual([tower["id"] for tower in towers], [
            "tower-1",
            "tower-2",
            "tower-3",
            "tower-4",
        ])
        self.assertNotIn("file", towers[0])

    def test_snapshot_contains_kpis_and_incidents(self):
        for tower_id in ("tower-1", "tower-2", "tower-3", "tower-4"):
            with self.subTest(tower=tower_id):
                snapshot = tower_snapshot(tower_id)
                self.assertEqual(snapshot["source"], "static_csv")
                self.assertEqual(snapshot["tower"]["id"], tower_id)
                self.assertGreater(snapshot["rows_total"], 0)
                self.assertEqual(len(snapshot["records"]), snapshot["rows_total"])
                self.assertIn("Latency", snapshot["records"][0]["data"])
                self.assertIn("timestamp", snapshot["records"][0]["data"])
                self.assertEqual(
                    snapshot["records"][0]["data"]["timestamp"],
                    "2026-12-03T00:00:00+05:30",
                )
                self.assertIn("issues", snapshot["records"][0])

    def test_unknown_tower_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            get_tower("../../.env")
        self.assertEqual(error.exception.status_code, 404)

    @patch(
        "api.main.answer_project_question",
        return_value={"answer": "Grounded answer", "sources": [], "grounded": True},
    )
    def test_chat_route_forwards_current_tower_context(self, answer):
        response = chat_about_project(ProjectChatRequest(
            question="Explain the selected row",
            history=[{"role": "user", "content": "Previous question"}],
            tower_id="tower-3",
            selected_row=12,
        ))
        self.assertEqual(response["answer"], "Grounded answer")
        self.assertEqual(answer.call_args.kwargs["tower_id"], "tower-3")
        self.assertEqual(answer.call_args.kwargs["selected_row"], 12)


if __name__ == "__main__":
    unittest.main()
