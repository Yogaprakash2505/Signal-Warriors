import unittest

import numpy as np
from fastapi.testclient import TestClient

from agents.network_model import city_cells, get_scenario, scenario_state, scenario_topology
from agents.placement_agent import plan_placement
from agents.quantum_engine import CostFunction, Qubo, _Space, solve, walsh_coefficients
from agents.routing_agent import plan_routing
from agents.spectrum_agent import (
    _Evaluator,
    binary_objectives,
    build_cells,
    channel_blocks,
    designated_subbands,
    jammer_power_mw,
    plan_spectrum,
    received_power_mw,
)
from api.main import app


class QuantumEngineTest(unittest.TestCase):
    def test_exact_cost_space_matches_qubo_space(self):
        rng = np.random.default_rng(4)
        qubo = Qubo(rng.normal(size=6), rng.normal(size=(6, 6)))
        a, b = _Space(qubo), _Space(CostFunction(_Space(qubo).energies))
        self.assertTrue(np.allclose(a.h, b.h))
        self.assertTrue(np.allclose(a.j_sym, b.j_sym))
        self.assertTrue(np.allclose(a.hf, b.hf))
        self.assertEqual(b.higher_order_terms, 0)

    def test_walsh_coefficients_rebuild_the_function(self):
        values = np.random.default_rng(1).normal(size=32)
        coefficients = walsh_coefficients(values)
        spins = 1 - 2 * ((np.arange(32)[:, None] >> np.arange(5)) & 1)
        rebuilt = [sum(coefficients[s] * np.prod([spins[x, i] for i in range(5) if s >> i & 1]) for s in range(32)) for x in range(32)]
        self.assertTrue(np.allclose(rebuilt, values))

    def test_higher_order_problem_is_solved_and_graded(self):
        values = np.random.default_rng(2).normal(size=2 ** 7)
        chosen, report = solve(CostFunction(values), "random", seed=3)
        state = sum(1 << q for q in chosen)
        self.assertAlmostEqual(values[state], report.bfdcqo.energy, places=5)
        self.assertEqual(report.bfdcqo.optimal, abs(values[state] - values.min()) < 1e-9)
        self.assertGreater(report.bfdcqo.probability_of_best, 1 / 2 ** 7)


class ScenarioTest(unittest.TestCase):
    def test_flood_removes_failed_towers_and_their_links(self):
        topology = scenario_topology(get_scenario("flood"))
        self.assertEqual(topology["failed_towers"], ["chennai", "mumbai"])
        for link in topology["links"]:
            self.assertNotIn(link["from"], topology["failed_towers"])
            self.assertNotIn(link["to"], topology["failed_towers"])
        state = scenario_state(get_scenario("flood"))
        self.assertEqual(state["chennai"]["Download"], 0)

    def test_unknown_scenario_is_rejected(self):
        with self.assertRaises(ValueError):
            get_scenario("../secret")
        client = TestClient(app)
        self.assertEqual(client.get("/api/network/scenarios/nope").status_code, 404)
        self.assertEqual(client.get("/api/network/spectrum?scenario=nope").status_code, 404)

    def test_scenario_endpoint_returns_kpi_rows(self):
        body = TestClient(app).get("/api/network/scenarios/stadium").json()
        self.assertEqual(len(body["rows"]), 64)
        self.assertGreater(body["averages"]["mumbai"]["Download"], 1000)


class QuantumPlannerTest(unittest.TestCase):
    def test_quantum_is_off_unless_requested(self):
        self.assertIsNone(plan_routing().quantum)
        self.assertIsNone(plan_spectrum(scenario_id="flood").quantum)

    def test_flood_routing_quantum_answer_is_the_exact_best(self):
        result = plan_routing(scenario_id="flood", quantum=True)
        self.assertNotIn("chennai", [route.tower_id for route in result.routes])
        plan = result.quantum
        self.assertTrue(plan.report.bfdcqo.optimal)
        quantum, best = plan.rows[2].values[2], plan.rows[2].values[3]
        self.assertEqual(quantum, best)

    def test_disaster_placement_quantum_needs_no_more_sites_than_milp(self):
        result = plan_placement(scenario_id="flood", quantum=True)
        self.assertEqual(result.mode, "disaster")
        sites = [int(value) for value in result.quantum.rows[0].values]
        self.assertEqual(sites[1], sites[0])
        self.assertEqual(result.quantum.rows[2].values[1], "yes")

    def test_spectrum_vectorised_objective_matches_evaluator(self):
        scenario = get_scenario("interference")
        city = city_cells(scenario_topology(scenario), scenario_state(scenario), "new-york")
        cells = build_cells(city)
        power = received_power_mw(city, cells)
        demand = np.array([cell["demand"] for cell in cells])
        evaluate = _Evaluator(power, channel_blocks(100, 3), city["spectrum"]["noise_figure_db"], demand,
                              jammer_power_mw(city, cells), city["jammer"])
        designated = designated_subbands(cells, evaluate)
        objectives = binary_objectives(evaluate, designated)
        for state in np.random.default_rng(0).integers(0, 2 ** len(cells), 50):
            assignment = [1 + designated[i] if state >> i & 1 else 0 for i in range(len(cells))]
            self.assertAlmostEqual(objectives[state], evaluate(assignment)["objective"], places=9)

    def test_spectrum_quantum_answer_is_graded_against_the_exact_best(self):
        plan = plan_spectrum(scenario_id="flood", quantum=True, location="chennai").quantum
        self.assertEqual(plan.qubits, 12)  # 6 macro cells of the two neighbour sites + 6 small cells
        quantum, best = float(plan.rows[0].values[3]), float(plan.rows[0].values[4])
        self.assertLessEqual(quantum, best + 1e-9)
        self.assertEqual(plan.report.bfdcqo.optimal, abs(quantum - best) < 1e-3)


if __name__ == "__main__":
    unittest.main()
