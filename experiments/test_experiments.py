"""Offline tests for the quantum experiments. No network, no AI call, no IBM time."""

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from agents.action_plan import ACTIONS, build_problem, score_plan
from experiments import ai_plan, compare, ibm, store
from experiments.problems import GOAL_INFO, SIZES, build
from experiments.quantum import SHOTS, final_circuit, grade, grade_bits, problem_hash, run_aer, total_variation
from experiments.workbooks import SOURCE_DIR, _inspect, _xlsx_sheets, windows

WORKBOOK = SOURCE_DIR / "5g_network_data_Tokyo.xlsx"


def setUpModule():
    global RECORD, SAMPLES, PROBLEMS
    name, state, header, rows = next(_xlsx_sheets(WORKBOOK))
    RECORD, SAMPLES = _inspect(WORKBOOK, name, state, header, rows)
    PROBLEMS = {(g, n): build(g, RECORD["id"], SAMPLES, n) for g in GOAL_INFO for n in SIZES}


class WorkbookTest(unittest.TestCase):
    def test_sheet_is_read_and_cleaned(self):
        self.assertEqual((RECORD["rows"], RECORD["columns"], RECORD["missing_values"]), (6299, 21, 0))
        self.assertTrue(RECORD["included"])
        self.assertEqual(len(windows(SAMPLES)), 6299 // 15)

    def test_notes_sheet_is_skipped_with_a_reason(self):
        record, samples = _inspect(WORKBOOK, "Notes", "visible", ["Topic", "Text"], [["Source", "Unknown"]])
        self.assertIsNone(samples)
        self.assertFalse(record["included"])
        self.assertIn("Missing measurement columns", record["reason"])


class ProblemTest(unittest.TestCase):
    def test_one_variable_is_one_qubit_and_the_circuit_has_that_many(self):
        for (goal, n), problem in PROBLEMS.items():
            with self.subTest(goal=goal, qubits=n):
                self.assertEqual([v["qubit"] for v in problem.variables], list(range(n)))
                self.assertEqual(len({v["label"] for v in problem.variables}), n)
                self.assertEqual(final_circuit(problem, np.zeros(n)).num_qubits, n)

    def test_other_sizes_are_refused(self):
        with self.assertRaisesRegex(ValueError, "9 or 12"):
            build("kpi", RECORD["id"], SAMPLES, 10)

    def test_kpi_score_is_the_projects_own_plan_score(self):
        from agents.action_plan import Problem as Incident
        problem = PROBLEMS["kpi", 12]
        window = problem.context["windows"][0]
        self.assertTrue(window["bad_kpis"])
        ids = [v["detail"].split(",")[0] for v in problem.variables[:4]]  # first window
        from agents.kpi_model import score
        from agents.detection_agent import _weight
        from agents.action_plan import BENEFIT_SCALE, CONFLICTS, COORDINATION, OVERLAP_SHARE
        number = int(window["name"].split()[-1]) - 1
        row = windows(SAMPLES).set_index("window").loc[number].to_dict()
        weights = {k: _weight(v["deviation"]) for k, v in score(row)["evidence"].items() if v["past_limit"]}
        n = len(ACTIONS)
        linear = [BENEFIT_SCALE * sum(a.effects.get(k, 0) * w for k, w in weights.items()) - a.cost for a in ACTIONS]
        pairs = [[0.0 if i == j else BENEFIT_SCALE * OVERLAP_SHARE * sum(min(a.effects.get(k, 0), b.effects.get(k, 0)) * w for k, w in weights.items())
                  + CONFLICTS.get(frozenset((a.id, b.id)), 0) + COORDINATION for j, b in enumerate(ACTIONS)] for i, a in enumerate(ACTIONS)]
        incident = Incident(weights=weights, linear=linear, quadratic=pairs, best_score=1, best_actions=[])
        self.assertAlmostEqual(problem.objective([1] * 4 + [0] * 8), score_plan(incident, ids).score, places=2)
        self.assertEqual(n, 8)
        self.assertTrue(callable(build_problem))

    def test_placement_objective_is_exact_coverage_for_two_cells(self):
        problem = PROBLEMS["placement", 9]
        self.assertEqual(problem.context["cells_allowed"], 2)
        bits = np.array([1, 0, 1] + [0] * 6)
        self.assertAlmostEqual(100 * problem.objective(bits), problem.outcome(bits)["coverage_with_plan_pct"], delta=0.051)
        self.assertEqual(problem.violations(bits), [])
        self.assertTrue(problem.violations(np.ones(9, int)))

    def test_spectrum_objective_is_exact_for_up_to_two_changes(self):
        problem = PROBLEMS["spectrum", 12]
        for on in ([], [0], [0, 9], [3, 7]):
            bits = np.array([1 if q in on else 0 for q in range(12)])
            self.assertAlmostEqual(problem.objective(bits), problem.outcome(bits)["fairness_score"], places=3)

    def test_routing_moves_traffic_without_losing_any(self):
        problem = PROBLEMS["routing", 9]
        still, moved = problem.outcome(np.zeros(9)), problem.outcome(np.ones(9))
        self.assertEqual(still["average_delay_ms"], problem.context["shortest_path_plan"]["average_delay_ms"])
        self.assertNotEqual(still["links"], moved["links"])


class RunTest(unittest.TestCase):
    def test_aer_run_is_repeatable_and_complete(self):
        problem = PROBLEMS["spectrum", 9]
        first, second = run_aer(problem, 256), run_aer(problem, 256)
        self.assertEqual(first["counts"], second["counts"])
        self.assertEqual(sum(first["counts"].values()), 256)
        self.assertEqual(first["qubits"], len(first["variables"]))
        self.assertGreater(first["result"]["success_probability"], first["result"]["random_success_probability"])
        with self.assertRaises(ValueError):
            run_aer(problem, 300)

    def test_one_grader_for_every_method(self):
        problem = PROBLEMS["kpi", 9]
        bits = problem.greedy()
        state = sum(b << q for q, b in enumerate(bits))
        quantum, plain = grade(problem, {state: 5}), grade_bits(problem, bits)
        for key in plain:
            self.assertEqual(quantum[key], plain[key])

    def test_distribution_distance(self):
        self.assertEqual(total_variation({"0": 5}, {"0": 50}), 0)
        self.assertEqual(total_variation({"0": 5}, {"1": 5}), 1)

    def test_saving_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            record = run_aer(PROBLEMS["kpi", 9], 256)
            first, second = store.save_run(record, Path(folder)), store.save_run(record, Path(folder))
            self.assertNotEqual(first, second)
            self.assertIn(os.path.join("shots_256", "kpi", RECORD["id"], "aer", "q09"), str(first))
            a, b = json.loads(first.read_text("utf-8")), json.loads(second.read_text("utf-8"))
            self.assertEqual(a["config_hash"], b["config_hash"])
            with first.with_suffix(".csv").open(encoding="utf-8") as file:
                self.assertEqual(sum(int(r["shots"]) for r in csv.DictReader(file)), 256)

    def test_ai_answer_is_checked(self):
        self.assertEqual(ai_plan.parse('text {"chosen": [0, 2], "reason": "x"}', 3), [1, 0, 1])
        with self.assertRaises(ValueError):
            ai_plan.parse('{"chosen": [9]}', 9)
        for problem in PROBLEMS.values():  # what the AI sees is enough to find the best answer, and does not contain it
            seen = json.loads(ai_plan.prompt(problem))
            self.assertEqual(set(seen), {"task", "constraints", "decisions", "pair"})
            n = problem.qubits
            bits = (np.arange(2 ** n)[:, None] >> np.arange(n)) & 1
            shown = bits @ np.array([d["alone"] for d in seen["decisions"]])
            for pair, value in seen["pair"].items():
                i, j = map(int, pair.split("+"))
                shown = shown + value * bits[:, i] * bits[:, j]
            self.assertTrue(grade_bits(problem, bits[int(np.argmax(shown))])["equals_exact"], (problem.goal, n))


class HardwareTest(unittest.TestCase):
    def test_no_key_means_no_submission(self):
        with patch.dict(os.environ, {"IBM_QUANTUM_TOKEN": ""}), self.assertRaisesRegex(RuntimeError, "No IBM key"):
            ibm.service()

    def test_full_path_with_a_simulated_chip(self):
        """Compile, submit, collect and save with IBM's offline test chip instead of IBM."""
        from qiskit_ibm_runtime.fake_provider import FakeFez

        problem, jobs = PROBLEMS["kpi", 9], {}

        class Job:
            def __init__(self, job): self.job = job
            def status(self): return "DONE"
            def result(self): return self.job.result()
            def metrics(self): return {"timestamps": {"created": "2026-01-01T00:00:00Z", "running": "2026-01-01T00:01:00Z", "finished": "2026-01-01T00:01:05Z"}, "usage": {"quantum_seconds": 3}}

        class Client:
            def job(self, _): return Job(jobs["last"])

        from qiskit_ibm_runtime import SamplerV2
        original = SamplerV2.run

        def remember(self, *args, **kwargs):
            jobs["last"] = original(self, *args, **kwargs)
            return jobs["last"]

        with tempfile.TemporaryDirectory() as folder, patch.object(SamplerV2, "run", remember):
            root = Path(folder)
            aer = {**run_aer(problem, 256), "run_id": "aer_run"}
            job = ibm.submit([(problem, aer)], 256, Client(), FakeFez(), 60, root)
            self.assertLessEqual(job["max_execution_seconds"], 60)
            job = ibm.collect(job, Client(), {("kpi", problem.dataset, 9): problem}, {"aer_run": aer}, root)
            self.assertEqual((job["status"], job["queue_seconds"], job["quantum_seconds"]), ("completed", 60, 3))
            (_, saved), = store.runs(root, "ibm")
            self.assertEqual(saved["problem_hash"], problem_hash(problem))
            self.assertEqual(sum(saved["counts"].values()), 256)
            self.assertEqual(saved["ibm"]["job_id"], job["job_id"])

    def test_the_full_matrix_fits_the_window(self):
        self.assertLess(sum(ibm.estimate_seconds([s] * 72) for s in SHOTS), ibm.WINDOW_SECONDS)


class StoredResultsTest(unittest.TestCase):
    def test_every_stored_run_solved_its_reference_problem(self):
        table = compare.rows()
        self.assertEqual(len(table), 216)
        self.assertTrue(all(r["aer_run"] for r in table))
        self.assertTrue(all((r["ibm_run"] is None) == (r["ibm_job"] is None) for r in table))

    def test_every_problem_has_the_data_for_the_live_demo(self):
        for (goal, n), problem in PROBLEMS.items():
            saved = json.loads(store.scene_path(goal, RECORD["id"], n).read_text("utf-8"))
            self.assertEqual(saved, json.loads(json.dumps({"goal": goal, **problem.scene})), (goal, n))

    def test_guessing_is_worked_out_correctly(self):
        ref = {"qubits": 2, "linear": [-1.0, -2.0], "quadratic": [[0, 0], [0, 0]]}  # scores 0, 1, 2, 3
        one = compare.guessing(ref, 1)
        self.assertAlmostEqual(one["guess_finds_best"], 0.25)
        self.assertAlmostEqual(one["guess_gap_pct"], 50, places=2)
        self.assertGreater(compare.guessing(ref, 20)["guess_finds_best"], 0.99)

    def test_stored_problems_can_be_rebuilt(self):
        for (goal, n), problem in PROBLEMS.items():
            saved = json.loads(store.reference_path(goal, RECORD["id"], n).read_text("utf-8"))
            self.assertEqual(saved["problem_hash"], problem_hash(problem), (goal, n))


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from api.main import app
        cls.client = TestClient(app)

    def test_pages_data(self):
        body = self.client.get("/api/experiments/overview").json()
        self.assertEqual(set(body["goals"]), set(GOAL_INFO))
        self.assertEqual(len(body["pqc"]["attacks"]), 9)
        self.assertEqual(len(self.client.get("/api/experiments/matrix").json()), 216)
        case = self.client.get("/api/experiments/case", params={"goal": "kpi", "dataset": RECORD["id"], "qubits": 9, "shots": 256}).json()
        self.assertEqual(case["runs"]["aer"]["problem_hash"], case["reference"]["problem_hash"])

    def test_unknown_case_and_no_results(self):
        self.assertEqual(self.client.get("/api/experiments/case", params={"goal": "kpi", "dataset": "../x", "qubits": 9, "shots": 256}).status_code, 404)
        self.assertEqual(self.client.get("/api/experiments/live/nope").status_code, 404)
        with patch("api.experiment_routes.store.ROOT", Path("does-not-exist")):
            self.assertFalse(self.client.get("/api/experiments/overview").json()["ready"])

    def test_ibm_needs_sign_in(self):
        body = {"goal": "kpi", "dataset": RECORD["id"], "qubits": 9, "shots": 256, "backend": "ibm"}
        self.assertEqual(self.client.post("/api/experiments/live", json=body).status_code, 401)


if __name__ == "__main__":
    unittest.main()
