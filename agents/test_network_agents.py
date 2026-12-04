import math
import unittest
from collections import defaultdict

import numpy as np
from fastapi.testclient import TestClient

from agents.network_model import load_topology, recent_tower_state
from agents.placement_agent import (
    _covers,
    _solve_max_cover,
    candidate_sites,
    demand_grid,
    plan_placement,
)
from agents.routing_agent import CONGESTED_UTILISATION, plan_routing
from agents.spectrum_agent import _Evaluator, channel_blocks, plan_spectrum
from api.main import app


def calm_state(throughput: float = 10.0) -> dict:
    state = recent_tower_state()
    return {
        tower_id: {**values, "Throughput": throughput, "Congestion": 0.2}
        for tower_id, values in state.items()
    }


class RoutingTest(unittest.TestCase):
    def test_congestion_aware_routing_relieves_the_overloaded_link(self):
        result = plan_routing()
        self.assertGreater(result.baseline_max_utilisation, 1.0)
        self.assertLess(result.max_utilisation, CONGESTED_UTILISATION)
        self.assertEqual(result.congested_links, 0)
        self.assertLess(result.avg_backhaul_ms, result.baseline_avg_backhaul_ms)

    def test_every_tower_routes_all_its_traffic_to_the_core(self):
        result = plan_routing(1.6)
        loads = defaultdict(float)
        for route in result.routes:
            self.assertAlmostEqual(sum(item.share for item in route.paths), 1.0, places=2)
            for item in route.paths:
                self.assertEqual(item.path[0], route.tower_id)
                self.assertEqual(item.path[-1], "core")
                for a, b in zip(item.path, item.path[1:]):
                    loads[tuple(sorted((a, b)))] += item.mbps
        for link in result.links:
            key = tuple(sorted((link.source, link.target)))
            self.assertAlmostEqual(loads[key], link.load_mbps, delta=0.1)

    def test_congested_tower_gets_offload_and_reroute_advice(self):
        result = plan_routing()
        kinds = {(item.kind, item.tower_id) for item in result.recommendations}
        self.assertIn(("reroute", "tower-1"), kinds)
        self.assertIn(("offload", "tower-1"), kinds)
        self.assertEqual(result.recommendations[0].priority, "high")

    def test_light_traffic_stays_on_shortest_paths_without_advice(self):
        result = plan_routing(state=calm_state())
        self.assertFalse(any(route.rerouted for route in result.routes))
        self.assertEqual(result.recommendations, [])


class PlacementTest(unittest.TestCase):
    def test_planning_reaches_target_with_the_fewest_sites(self):
        result = plan_placement(target_coverage=0.95)
        self.assertEqual(result.mode, "planning")
        self.assertTrue(result.target_met)
        self.assertGreaterEqual(result.coverage_after, 0.95)
        self.assertTrue(result.solver.startswith("milp"))
        fewer = plan_placement(target_coverage=0.95, max_new_sites=len(result.new_sites) - 1)
        self.assertFalse(fewer.target_met)

    def test_new_sites_are_listed_largest_contribution_first(self):
        shares = [site.covered_share for site in plan_placement(target_coverage=0.99).new_sites]
        self.assertEqual(shares, sorted(shares, reverse=True))

    def test_disaster_mode_restores_pre_failure_coverage(self):
        result = plan_placement(failed_towers=["tower-1"])
        self.assertEqual(result.mode, "disaster")
        self.assertLess(result.coverage_before, result.baseline_coverage)
        self.assertAlmostEqual(result.target_coverage, result.baseline_coverage, delta=0.001)
        self.assertTrue(result.target_met)
        self.assertTrue(all(site.kind == "emergency" for site in result.new_sites))
        failed = next(site for site in result.sites if site.id == "tower-1")
        self.assertEqual(failed.kind, "failed")
        self.assertEqual(result.radius_km, load_topology()["planning"]["emergency_radius_km"])

    def test_unknown_failed_tower_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown tower"):
            plan_placement(failed_towers=["tower-9"])

    def test_milp_is_at_least_as_good_as_greedy(self):
        topology = load_topology()
        points, demand = demand_grid(topology)
        candidates = candidate_sites(topology)
        radius = topology["planning"]["macro_radius_km"]
        matrix = np.array([_covers(points, tuple(site), radius) for site in candidates])
        base = np.zeros(len(points), dtype=bool)
        chosen, solver = _solve_max_cover(demand, base, matrix, 3)
        optimal = float(demand[matrix[chosen].any(axis=0)].sum())
        covered = base.copy()
        for _ in range(3):
            gains = (matrix & ~covered).astype(float) @ demand
            covered |= matrix[int(np.argmax(gains))]
        self.assertTrue(solver.startswith("milp"))
        self.assertGreaterEqual(optimal + 1e-9, float(demand[covered].sum()))


class SpectrumTest(unittest.TestCase):
    def test_optimised_plan_beats_reuse_1_on_fairness_and_worst_cell(self):
        result = plan_spectrum()
        reuse1, _, optimised = result.plans
        self.assertGreater(optimised.min_cell_capacity_mbps, reuse1.min_cell_capacity_mbps)
        self.assertGreaterEqual(optimised.demand_served, reuse1.demand_served)
        chosen = next(option for option in result.options if option.subbands == result.subbands)
        self.assertEqual(chosen.objective, max(option.objective for option in result.options))

    def test_single_band_plan_is_reuse_1(self):
        result = plan_spectrum(subbands=1)
        self.assertTrue(all(cell.channel == "Full band" for cell in result.cells))
        for cell in result.cells:
            self.assertAlmostEqual(cell.capacity_mbps, cell.reuse1_capacity_mbps, places=1)

    def test_capacity_never_exceeds_the_spectral_efficiency_cap(self):
        result = plan_spectrum()
        for cell in result.cells:
            width = cell.channel_mhz[1] - cell.channel_mhz[0]
            self.assertLessEqual(cell.capacity_mbps, width * 5.5 + 0.1)

    def test_cells_on_separate_sub_bands_do_not_interfere(self):
        power = np.array([[1e-6, 1e-6], [1e-6, 1e-6]])  # strong mutual interference
        blocks = channel_blocks(100, 2)
        evaluate = _Evaluator(power, blocks, 7, np.array([10.0, 10.0]))
        shared = evaluate([0, 0])
        separate = evaluate([1, 2])
        self.assertLess(max(shared["sinr_db"]), 1)
        self.assertGreater(min(separate["sinr_db"]), 20)
        # Full band vs one sub-band: the sub-band cell receives only the half of the
        # full-band cell's power inside its channel; the full-band cell still
        # receives all of the sub-band cell's power.
        partial = evaluate([0, 1])
        self.assertGreater(partial["sinr_db"][1], shared["sinr_db"][1])
        self.assertAlmostEqual(partial["sinr_db"][0], shared["sinr_db"][0], places=6)
        self.assertTrue(math.isfinite(partial["objective"]))


class NetworkApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_endpoints_return_plans(self):
        for path in (
            "/api/network/topology",
            "/api/network/routing?traffic_scale=1.3",
            "/api/network/placement?failed=tower-2",
            "/api/network/spectrum?subbands=2",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_invalid_input_is_rejected(self):
        self.assertEqual(self.client.get("/api/network/placement?failed=tower-9").status_code, 404)
        self.assertEqual(self.client.get("/api/network/routing?traffic_scale=9").status_code, 422)
        self.assertEqual(self.client.get("/api/network/spectrum?subbands=9").status_code, 422)

    def test_planners_appear_in_the_agent_catalog(self):
        names = {agent["name"] for agent in self.client.get("/api/ops/agents").json()}
        self.assertTrue({"RoutingAgent", "PlacementAgent", "SpectrumAgent"} <= names)


if __name__ == "__main__":
    unittest.main()
