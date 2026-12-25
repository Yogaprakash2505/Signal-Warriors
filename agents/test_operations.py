import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from agents.action_plan import ACTIONS, all_scores, build_problem, ids_to_bits, score_plan
from agents.batch_source import list_batch_files, read_batch
from agents.comparison_agent import ComparisonInput, compare
from agents.detection_agent import detect
from agents.operations import OperationsCoordinator
from agents.quantum_agent import problem_qubo, solve_incident
from agents.quantum_engine import Qubo, _Space, qaoa_state, solve
from api.approver_auth import require_approver
from api.main import app

NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}


def first_incident_detection():
    window = read_batch(list_batch_files()[0], 0)
    return next(d for d in (detect(item, []) for item in window.towers) if d.severity == "high")


class BatchFileTest(unittest.TestCase):
    def test_every_file_is_one_15_minute_window_for_all_locations(self):
        files = list_batch_files()
        self.assertGreaterEqual(len(files), 96)
        window = read_batch(files[0], 0)
        self.assertEqual(len(window.towers), 8)
        self.assertTrue(all(item.samples == 15 for item in window.towers))

    def test_window_average_equals_the_source_csv_row(self):
        import pandas as pd
        from api.data_sources import TOWERS
        source = pd.read_csv(TOWERS["mumbai"]["file"]).tail(len(list_batch_files())).iloc[3]
        window = read_batch(list_batch_files()[3], 3)
        tower = next(item for item in window.towers if item.tower_id == "mumbai")
        for key, value in tower.reading.kpis.model_dump().items():
            self.assertAlmostEqual(value, float(source[key]), places=2)


class QuboAndQaoaTest(unittest.TestCase):
    def test_score_plan_matches_the_brute_force_table(self):
        problem = build_problem(first_incident_detection())
        scores = all_scores(problem)
        for ids in (["reroute"], ["power", "qos"], [a.id for a in ACTIONS]):
            self.assertAlmostEqual(score_plan(problem, ids).score, scores[ids_to_bits(ids)], places=1)
        self.assertAlmostEqual(problem.best_score, float(scores.max()), places=3)

    def test_qaoa_state_is_normalised_and_uniform_at_zero_angles(self):
        problem = build_problem(first_incident_detection())
        space = _Space(problem_qubo(problem))
        psi = qaoa_state(space.hf, np.zeros(6), space)
        self.assertAlmostEqual(float(np.sum(np.abs(psi) ** 2)), 1.0, places=9)
        self.assertTrue(np.allclose(np.abs(psi) ** 2, 1 / 2 ** len(ACTIONS)))

    def test_incident_qubo_energies_are_minus_the_plan_scores(self):
        problem = build_problem(first_incident_detection())
        space = _Space(problem_qubo(problem))
        self.assertTrue(np.allclose(-space.energies, all_scores(problem)))

    def test_bfdcqo_finds_the_best_plan_and_beats_qaoa_and_random(self):
        problem = build_problem(first_incident_detection())
        ids, details = solve_incident(problem, seed=1)
        report = details.report
        self.assertTrue(details.best_found_in_shots)
        self.assertEqual(sorted(ids), sorted(problem.best_actions))
        self.assertGreater(details.probability_of_best, 10 / 2 ** len(ACTIONS))
        self.assertGreaterEqual(details.probability_of_best, report.qaoa.probability_of_best)

    def test_engine_grades_answers_against_the_exact_optimum(self):
        rng = np.random.default_rng(5)
        qubo = Qubo(rng.normal(size=10), rng.normal(size=(10, 10)))
        chosen, report = solve(qubo, "random", seed=2)
        bits = np.zeros(10)
        bits[chosen] = 1
        self.assertAlmostEqual(qubo.energy(bits), report.bfdcqo.energy, places=5)
        self.assertGreaterEqual(report.bfdcqo.energy, report.exact_energy - 1e-9)
        self.assertEqual(report.bfdcqo.optimal, abs(report.bfdcqo.energy - report.exact_energy) < 1e-6)


class ComparisonTest(unittest.IsolatedAsyncioTestCase):
    async def test_equal_plans_recommend_the_ai_solution(self):
        coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            await coordinator.process_next_batch()
            await coordinator.wait_idle()
        incident = next(iter(coordinator.incidents.values()))
        result = compare(ComparisonInput(
            incident_id=incident.id, problem=incident.problem, ai=incident.ai, quantum=incident.quantum,
        ))
        if abs(incident.ai.evaluation.score - incident.quantum.evaluation.score) <= 0.05:
            self.assertEqual(result.winner, "tie")
            self.assertEqual(result.recommended, "ai")
        self.assertTrue(any(row.criterion == "Plan score" for row in result.rows))


class OperationsFlowTest(unittest.IsolatedAsyncioTestCase):
    async def test_batch_to_brief_with_human_approval(self):
        coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            processed = await coordinator.process_next_batch()
            await coordinator.wait_idle()
            self.assertEqual(processed.file, list_batch_files()[0].name)
            self.assertTrue(processed.new_incidents)
            incident = coordinator.get(processed.new_incidents[0])
            self.assertEqual(incident.status, "awaiting_approval")
            stages = {stage.key: stage.status for stage in incident.stages}
            self.assertEqual(stages["approval"], "waiting")
            for key in ("analyzer", "optimizer", "reviewer"):
                self.assertEqual(stages[key], "ai_unavailable")  # labelled fallback without a key
            for key in ("quantum", "comparison"):
                self.assertEqual(stages[key], "done")

            await coordinator.decide(incident.id, "approve", "quantum", "Go ahead tonight.", None)
            if incident.quorum:  # high severity: a second member of the 2-of-3 group must sign too
                self.assertEqual(incident.status, "awaiting_approval")
                await coordinator.decide(incident.id, "approve", "quantum", "", None, signer_role="duty_engineer")
            await coordinator.wait_idle()
            self.assertEqual(incident.status, "approved")
            self.assertEqual(incident.decision.solution, "quantum")
            self.assertIsNotNone(incident.decision.assignee)
            self.assertIsNotNone(incident.brief)
            self.assertIn("Go ahead tonight.", " ".join(
                bullet for section in incident.brief.sections for bullet in section.bullets
            ))

            await coordinator.update_work(incident.id, "in_progress", "", None)
            await coordinator.update_work(incident.id, "resolved", "Done", None)
            self.assertEqual(incident.status, "resolved")
            # a repeated click is harmless
            await coordinator.update_work(incident.id, "resolved", "", None)
            await coordinator.update_work(incident.id, "in_progress", "", None)
            self.assertEqual(incident.status, "resolved")

    async def test_open_incident_absorbs_repeat_breaches(self):
        coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            first = await coordinator.process_next_batch()
            await coordinator.wait_idle()
            busy = {coordinator.get(i).tower_id for i in first.new_incidents if coordinator.get(i).status == "awaiting_approval"}
            second = await coordinator.process_next_batch()
            await coordinator.wait_idle()
        self.assertTrue(busy)
        self.assertFalse(busy & {coordinator.get(i).tower_id for i in second.new_incidents})
        self.assertTrue(any(item.recurrences for item in coordinator.incidents.values()))

    async def test_request_changes_reruns_the_solutions(self):
        coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            processed = await coordinator.process_next_batch()
            await coordinator.wait_idle()
            incident = coordinator.get(processed.new_incidents[0])
            with self.assertRaises(ValueError):
                await coordinator.decide(incident.id, "request_changes", None, "", None)
            await coordinator.decide(incident.id, "request_changes", None, "Avoid RF changes.", None)
            await coordinator.wait_idle()
        self.assertEqual(incident.rework_count, 1)
        self.assertEqual(incident.status, "awaiting_approval")

    async def test_reject_skips_the_work(self):
        coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            processed = await coordinator.process_next_batch()
            await coordinator.wait_idle()
            incident = coordinator.get(processed.new_incidents[0])
            await coordinator.decide(incident.id, "reject", None, "Not now.", "Tester")
            await coordinator.wait_idle()
        self.assertEqual(incident.status, "rejected")
        self.assertEqual(next(s for s in incident.stages if s.key == "work").status, "skipped")
        self.assertIsNotNone(incident.brief)


class OperationsApiTest(unittest.TestCase):
    def test_status_and_validation(self):
        with TestClient(app) as client:
            app.dependency_overrides[require_approver] = lambda: "noc_shift_manager"  # signed in
            self.addCleanup(app.dependency_overrides.clear)
            self.assertEqual(client.post("/api/ops/reset").status_code, 200)
            status = client.get("/api/ops/status").json()
            self.assertEqual(status["files_processed"], 0)
            self.assertEqual(len(status["towers"]), 8)
            self.assertEqual(client.post("/api/ops/schedule", json={"mode": "hourly"}).status_code, 422)
            self.assertEqual(client.get("/api/ops/incidents/INC-9999").status_code, 404)
            self.assertEqual(len(client.get("/api/ops/actions").json()["actions"]), len(ACTIONS))
            self.assertIn("noc_shift_manager", client.get("/api/ops/team").json())


class SchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def test_schedule_waits_for_running_analysis(self):
        import asyncio
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch
        from agents.operations import OperationsCoordinator
        center = OperationsCoordinator()
        incident = SimpleNamespace(status="analyzing")
        center.incidents = {"INC-X": incident}
        center.process_next_batch = AsyncMock(side_effect=LookupError)
        task = asyncio.create_task(center._scheduler(0))
        await asyncio.sleep(0.2)
        center.process_next_batch.assert_not_called()
        incident.status = "awaiting_approval"
        await asyncio.wait_for(task, 5)
        center.process_next_batch.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
