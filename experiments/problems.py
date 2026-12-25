"""The four telecom goals as binary problems with exactly 9 or 12 decision variables.

One decision variable = one qubit. Nothing is padded or cut off afterwards: the
problem itself is built with 9 or 12 real decisions. Each problem is a QUBO
(terms of one or two variables), so the same energy grades Aer, IBM, the AI
plan, a simple classical rule and the exact answer.

kpi        which repair actions to apply to the three worst KPI windows
routing    which traffic groups to move from the main to the second path
placement  where to put emergency cells after the main site has failed
spectrum   which cells leave the full band for their own sub-band

For placement and spectrum the QUBO is a pairwise approximation of a richer
model. The richer "true" value is always reported next to it.
"""

from dataclasses import dataclass, field
from itertools import combinations
from typing import Callable

import numpy as np
import pandas as pd

from agents.action_plan import ACTIONS, BENEFIT_SCALE, CONFLICTS, COORDINATION, KPI_LABELS, OVERLAP_SHARE, ADDRESSED_EFFECT
from agents.detection_agent import _weight
from agents.kpi_catalog import JUDGED, KPI_KEYS
from agents.kpi_model import past_limit, score
from agents.network_model import RECENT_READINGS, city_cells, city_tiles, get_scenario, load_topology, recent_tower_state, scenario_topology, tower_layout
from agents.placement_agent import _city_at, _covers, _spot, candidate_sites, demand_grid
from agents.quantum_engine import Qubo
from agents.routing_agent import CONGESTED_UTILISATION, _link_delays, _link_key, _path_links, _shortest_path, _simple_paths
from agents.spectrum_agent import IMPLEMENTATION_FACTOR, QUANTUM_SUBBANDS, SPECTRAL_EFFICIENCY_CAP, _Evaluator, build_cells, channel_blocks, designated_subbands, received_power_mw
from api.data_sources import TOWERS
from experiments.workbooks import windows

SIZES = (9, 12)
INCIDENTS = 3
PEAK_SCALE = 1.6  # the "Peak" traffic level of the Network planning page
MAX_EMERGENCY_CELLS = 5

GOAL_INFO = {
    "kpi": {
        "title": "KPI optimisation",
        "goal": "5G/6G KPI optimisation for better prediction and routing",
        "problem": "Choose repair actions for the three worst 15-minute windows of a sheet.",
        "inputs": "10 judged KPIs of every window in the sheet; the learned limits in data/kpi_model.json; the action list in agents/action_plan.py.",
        "variables": "One qubit = apply one action to one window. 9 = 3 windows x 3 best actions; 12 = 3 windows x 4 best actions.",
        "constraints": "Two actions that must not run together in one window (for example sub-band and extra carrier) carry a high penalty.",
        "objective": "Highest plan score: KPI benefit minus effort, overlap, conflicts and coordination (the project's existing plan score).",
        "baseline": "AI plan (language model) and a greedy rule.",
        "metrics": "Plan score, share of bad KPIs repaired, conflicts. Forecast MAE, RMSE and alert quality are measured separately.",
        "success": "The exact best plan score with no conflict.",
        "limits": "The forecast is a classical method. The quantum part chooses repairs; it does not predict KPIs.",
        "ui": "Action list per window, plan score and forecast error table.",
    },
    "routing": {
        "title": "Traffic routing",
        "goal": "Network traffic routing and congestion control",
        "problem": "Move some traffic groups to a second path so that links are less full.",
        "inputs": "Download speed and data use per carrier, band and network type from the sheet; links and capacities assumed in data/network_topology.json; real city distances.",
        "variables": "One qubit = one traffic group (location, carrier, band, network type): 0 = main path, 1 = second path. The 9 or 12 largest groups are used.",
        "constraints": "Every group uses exactly one path (true by design). A link of these paths above 100% counts as a violation.",
        "objective": "Lowest traffic-weighted delay with a queue that grows with load (pairwise form of the project's delay model).",
        "baseline": "AI plan, greedy rule and shortest path.",
        "metrics": "Congested links, busiest and average link use, average delay from the full queue model, load balance.",
        "success": "The exact lowest objective; no more congested links than the shortest-path plan.",
        "limits": "Traffic is scaled to the page's Peak level (x1.6). Links and capacities are assumed.",
        "ui": "Path per group and link use before and after.",
    },
    "placement": {
        "title": "Tower placement",
        "goal": "Cell tower and base-station placement for maximum coverage with minimal infrastructure (disaster case)",
        "problem": "The monitored site has failed. Place the fewest emergency cells that bring coverage back.",
        "inputs": "Signal strength (reach) and data use (demand weight) from the sheet; city districts assumed in data/network_topology.json.",
        "variables": "One qubit = open an emergency cell at one candidate spot. The 9 or 12 most useful spots are used.",
        "constraints": "Exactly k cells, where k is the smallest number for which a greedy plan restores the old coverage (at most 5).",
        "objective": "Most covered demand: single gains minus pairwise overlaps.",
        "baseline": "AI plan and a greedy rule.",
        "metrics": "Demand covered before, after the failure and after the plan; number of cells; uncovered hotspots.",
        "success": "Exactly k cells and the exact best objective.",
        "limits": "Overlaps of three or more cells are counted twice by the objective; true coverage is reported too.",
        "ui": "Chosen spots and coverage before and after.",
    },
    "spectrum": {
        "title": "Spectrum allocation",
        "goal": "5G/6G network optimisation and spectrum allocation for high capacity and low interference",
        "problem": "Decide which radio cells leave the full band and use their own sub-band.",
        "inputs": "Traffic, signal and congestion from the sheet; neighbour sites and small cells assumed in data/network_topology.json.",
        "variables": "One qubit = one cell: 0 = full 100 MHz band, 1 = its own third. 9 = all macro sectors; 12 = macro sectors + the 3 busiest small cells.",
        "constraints": "Every cell has exactly one channel (true by design).",
        "objective": "Highest fairness score (demand-weighted log capacity), expanded to one- and two-cell effects.",
        "baseline": "AI plan, greedy rule and full band for all.",
        "metrics": "Total capacity, weakest cell, average SINR, demand served, channel reuse.",
        "success": "The exact best objective; the true fairness score is not lower than full band for all.",
        "limits": "Effects of three or more cells at once are left out of the objective; the true score is reported too.",
        "ui": "Channel per cell and capacity before and after.",
    },
}


@dataclass
class Problem:
    goal: str
    dataset: str
    qubits: int
    variables: list[dict]  # qubit, label, detail
    qubo: Qubo  # minimised
    outcome: Callable[[np.ndarray], dict]  # chosen bits -> readable metrics from the full model
    violations: Callable[[np.ndarray], list[str]]
    context: dict = field(default_factory=dict)  # facts about the input, shown to people and to the AI
    unit: str = ""
    scene: dict = field(default_factory=dict)  # everything the page needs to draw and recalculate this problem

    def objective(self, bits) -> float:
        """Higher is better."""
        return -self.qubo.energy(bits)

    def greedy(self) -> list[int]:
        """Simple classical rule: flip the single decision that helps most until nothing helps."""
        bits, value = [0] * self.qubits, self.objective([0] * self.qubits)
        while True:
            trials = [(self.objective([b ^ (i == q) for i, b in enumerate(bits)]), q) for q in range(self.qubits)]
            best, q = max(trials)
            if best <= value + 1e-12:
                return bits
            bits, value = [b ^ (i == q) for i, b in enumerate(bits)], best


def sheet_state(samples: pd.DataFrame) -> dict[str, dict]:
    """Average of each location's last 8 windows in this sheet, as the planners use it."""
    table = windows(samples)
    return {tower: rows.tail(RECENT_READINGS)[KPI_KEYS].mean().round(3).to_dict() for tower, rows in table.groupby("tower_id")}


# ---------- goal 1 ----------
def kpi_problem(dataset: str, samples: pd.DataFrame, n: int) -> Problem:
    per_window = n // INCIDENTS
    table = windows(samples)
    rated = []
    for row in table.to_dict("records"):
        evidence = score(row)["evidence"]
        bad = {k: _weight(v["deviation"]) for k, v in evidence.items() if v["past_limit"]}
        badness = sum(max(0.0, v["deviation"]) ** 2 for v in evidence.values())
        rated.append((badness, row["tower_id"], int(row["window"]), bad))
    worst = sorted(rated, key=lambda item: (-item[0], item[1], item[2]))[:INCIDENTS]
    slots = []  # (window index, action)
    gains = []
    for index, (_, _, _, bad) in enumerate(worst):
        value = {a.id: BENEFIT_SCALE * sum(a.effects.get(k, 0) * w for k, w in bad.items()) - a.cost for a in ACTIONS}
        for action in sorted(ACTIONS, key=lambda a: -value[a.id])[:per_window]:
            slots.append((index, action))
            gains.append(value[action.id])
    pair = np.zeros((n, n))
    for i, j in combinations(range(n), 2):
        (wi, a), (wj, b) = slots[i], slots[j]
        if wi == wj:
            overlap = BENEFIT_SCALE * OVERLAP_SHARE * sum(min(a.effects.get(k, 0), b.effects.get(k, 0)) * w for k, w in worst[wi][3].items())
            pair[i, j] = overlap + CONFLICTS.get(frozenset((a.id, b.id)), 0.0) + COORDINATION
        elif a.owner_role == b.owner_role:
            pair[i, j] = COORDINATION  # the same team must do both jobs
    name = lambda index: f"{TOWERS[worst[index][1]]['name']} window {worst[index][2] + 1}"  # noqa: E731
    variables = [{"qubit": q, "label": f"{action.title} · {name(w)}", "detail": f"{action.id}, effort {action.cost}, risk {action.risk}"}
                 for q, (w, action) in enumerate(slots)]

    def outcome(bits):
        repaired = total = 0
        for index, (_, _, _, bad) in enumerate(worst):
            chosen = [slots[q][1] for q in range(n) if bits[q] and slots[q][0] == index]
            for kpi in bad:
                total += 1
                repaired += sum(a.effects.get(kpi, 0) for a in chosen) >= ADDRESSED_EFFECT
        return {"bad_kpis_repaired": int(repaired), "bad_kpis": total, "actions": int(sum(bits)),
                "effort": round(sum(slots[q][1].cost for q in range(n) if bits[q]), 1)}

    def violations(bits):
        return [f"{a.title} and {b.title} together in {name(wi)}" for (i, (wi, a)), (j, (wj, b)) in combinations(enumerate(slots), 2)
                if bits[i] and bits[j] and wi == wj and frozenset((a.id, b.id)) in CONFLICTS]

    context = {"windows": [{"name": name(i), "bad_kpis": {KPI_LABELS[k]: round(w, 2) for k, w in item[3].items()}} for i, item in enumerate(worst)],
               "windows_checked": len(table)}
    return Problem("kpi", dataset, n, variables, Qubo(-np.array(gains), pair, labels=[v["label"] for v in variables]),
                   outcome, violations, context, "points", {
        "windows": [{"name": name(i), "bad": item[3]} for i, item in enumerate(worst)], "kpi_names": KPI_LABELS,
        "slots": [{"window": w, "id": a.id, "title": a.title, "cost": a.cost, "team": a.owner_role, "effects": a.effects} for w, a in slots],
        "conflicts": [[*sorted(pair), value] for pair, value in CONFLICTS.items()],
        "benefit": BENEFIT_SCALE, "overlap": OVERLAP_SHARE, "coordination": COORDINATION, "repaired_from": ADDRESSED_EFFECT})


# ---------- goal 2 ----------
def routing_problem(dataset: str, samples: pd.DataFrame, n: int) -> Problem:
    layout, topology = tower_layout(), load_topology()
    core = topology["core"]["id"]
    state = {**recent_tower_state(), **sheet_state(samples)}  # other locations keep their stored values
    links, adjacency = {}, {core: [], **{tower: [] for tower in layout}}
    for link in topology["links"]:
        key = _link_key(link["from"], link["to"])
        links[key] = link
        adjacency[link["from"]].append((link["to"], key))
        adjacency[link["to"]].append((link["from"], key))
    keys = list(links)
    base = np.array([links[k]["base_latency_ms"] for k in keys])
    capacity = np.array([links[k]["capacity_mbps"] for k in keys], dtype=float)
    demand = {tower: state[tower]["Download"] * PEAK_SCALE for tower in layout}
    use = lambda path: np.array([1.0 if k in _path_links(path) else 0.0 for k in keys])  # noqa: E731
    main = {tower: _shortest_path(adjacency, tower, core, lambda k: links[k]["base_latency_ms"]) for tower in layout}
    shortest = sum(demand[tower] * use(main[tower]) for tower in layout)
    delays = _link_delays(shortest, base, capacity)
    present = sorted(set(samples["tower_id"]))
    second = {}
    for tower in present:
        others = [p for p in _simple_paths(adjacency, tower, core) if p != main[tower]]
        second[tower] = min(others, key=lambda p: (float(use(p) @ delays), len(p)))
    share = samples.groupby(["tower_id", "carrier", "band", "network_type"])["DataUsed"].sum()
    share = share / share.groupby("tower_id").transform("sum")
    groups = sorted(((demand[key[0]] * part, *key) for key, part in share.items()), key=lambda g: (-g[0], g[1:]))[:n]
    if len(groups) < n:
        raise ValueError(f"Only {len(groups)} traffic groups in this sheet; {n} are needed.")
    delta = np.array([mbps * (use(second[tower]) - use(main[tower])) for mbps, tower, *_ in groups])
    total = sum(demand.values())
    # Delay of a link = distance + queue_ms * u/(1-u). The QUBO uses the straight line through
    # 0 and the 90% congestion point, u * 1/(1-0.9), which keeps load x delay a square.
    slope = topology["link_delay"]["queue_ms"] / (1 - CONGESTED_UTILISATION) / capacity
    constant = float(shortest @ base + (slope * shortest ** 2).sum()) / total
    linear = (delta @ base + 2 * delta @ (slope * shortest) + (delta ** 2) @ slope) / total
    quadratic = np.triu(2 * (delta * slope) @ delta.T, 1) / total
    label = lambda node: layout[node]["name"] if node in layout else "Core"  # noqa: E731
    route = lambda path: " → ".join(label(node) for node in path)  # noqa: E731
    variables = [{"qubit": q, "label": f"{layout[tower]['name']} · {carrier} · {band} · {network}",
                  "detail": f"{mbps:.0f} Mbps; 0 = {route(main[tower])}, 1 = {route(second[tower])}"}
                 for q, (mbps, tower, carrier, band, network) in enumerate(groups)]

    def figures(load):
        used = load / capacity
        return {"congested_links": int((used > CONGESTED_UTILISATION).sum()), "busiest_link_pct": round(100 * float(used.max()), 1),
                "average_link_pct": round(100 * float(used.mean()), 1), "load_spread_pct": round(100 * float(used.std()), 1),
                "average_delay_ms": round(float((load * _link_delays(load, base, capacity)).sum() / total), 2)}

    def outcome(bits):
        load = shortest + np.asarray(bits, float) @ delta
        return {**figures(load), "groups_moved": int(sum(bits)),
                "links": {" – ".join(label(node) for node in k): round(100 * float(v), 1) for k, v in zip(keys, load / capacity)}}

    touched = np.abs(delta).sum(axis=0) > 0  # links this decision can change

    def violations(bits):
        load = shortest + np.asarray(bits, float) @ delta
        return [f"{label(k[0])} – {label(k[1])} at {100 * u:.0f}%" for k, u in zip(keys, np.where(touched, load / capacity, 0)) if u > 1]

    context = {"traffic_scale": PEAK_SCALE, "shortest_path_plan": figures(shortest),
               "paths": {layout[t]["name"]: {"main": route(main[t]), "second": route(second[t])} for t in {g[1] for g in groups}}}
    return Problem("routing", dataset, n, variables, Qubo(linear, quadratic, constant, [v["label"] for v in variables]),
                   outcome, violations, context, "ms (negative cost)", {
        "nodes": [{"id": node, "name": label(node), "x": place["x"], "y": place["y"]} for node, place in [(core, topology["core"]), *layout.items()]],
        "links": [{"from": k[0], "to": k[1], "base_ms": float(b), "capacity": float(c), "load": float(s), "touched": bool(t)}
                  for k, b, c, s, t in zip(keys, base, capacity, shortest, touched)],
        "delta": delta.tolist(), "groups": [{"tower": g[1], "mbps": g[0], "main": main[g[1]], "second": second[g[1]]} for g in groups],
        "total": total, "scale": PEAK_SCALE, "queue_ms": topology["link_delay"]["queue_ms"], "congested": CONGESTED_UTILISATION})


# ---------- goal 3 ----------
def placement_problem(dataset: str, samples: pd.DataFrame, n: int) -> Problem:
    present = sorted(set(samples["tower_id"]))
    state = {**recent_tower_state(), **sheet_state(samples)}
    # One location: its own site fails. All locations: the two sites with the weakest signal fail.
    failed = present if len(present) == 1 else sorted(present, key=lambda t: state[t]["Signal"])[:2]
    tiles = city_tiles(scenario_topology(get_scenario(None)), state)
    planning, tile = tiles["planning"], tiles["planning"]["tile_km"]
    points, demand = demand_grid(tiles)
    inside = np.zeros(len(points), bool)
    cities = [t for t in tiles["tiles"] if t["id"] in failed]
    for city in cities:
        inside |= (points >= [city["x"], city["y"]]).all(axis=1) & (points < [city["x"] + city["size"], city["y"] + city["size"]]).all(axis=1)
    points, demand = points[inside], demand[inside] / demand[inside].sum()
    before = np.zeros(len(points), bool)
    reach = {}
    for tower in failed:
        site = tiles["sites"][tower]
        before |= _covers(points, (site["x"], site["y"]), site["radius_km"], tile)
        # Emergency cells feel the same radio conditions: scale their reach like the measured site.
        reach[tower] = planning["emergency_radius_km"] * site["radius_km"] / planning["macro_radius_km"]
    spots, cover = [], []
    for spot in candidate_sites(tiles):
        city = _city_at(tiles["tiles"], *spot)
        if city["id"] in failed:
            spots.append((city, float(spot[0]), float(spot[1])))
            cover.append(_covers(points, tuple(spot), reach[city["id"]], tile))
    cover = np.array(cover)
    order, covered = [], np.zeros(len(points), bool)
    while len(order) < n:  # most useful spots first, then the best of the rest
        gains = np.where(np.isin(np.arange(len(spots)), order), -1.0, (cover & ~covered).astype(float) @ demand)
        if gains.max() <= 1e-12:
            alone = np.where(np.isin(np.arange(len(spots)), order), -1.0, cover.astype(float) @ demand)
            if alone.max() <= 0:
                raise ValueError(f"Only {len(order)} useful spots; {n} are needed.")
            order.append(int(alone.argmax()))
        else:
            order.append(int(gains.argmax()))
        covered |= cover[order[-1]]
    pool = cover[order]
    target = float(demand[before].sum())
    k, covered = 0, np.zeros(len(points), bool)
    while k < MAX_EMERGENCY_CELLS and float(demand[covered].sum()) < target - 1e-9:
        covered |= pool[int(np.argmax((pool & ~covered).astype(float) @ demand))]
        k += 1
    gain = pool.astype(float) @ demand
    overlap = np.triu((pool.astype(float) * demand) @ pool.T.astype(float), 1)
    penalty = 1.1 * float(gain.max())  # one cell too many or too few never pays
    linear = -gain + penalty * (1 - 2 * k)
    quadratic = overlap + np.triu(np.full((n, n), 2 * penalty), 1)
    variables = [{"qubit": q, "label": f"{spots[j][0]['name']} · {_spot(*spots[j]) or 'at the old site'}",
                  "detail": f"covers {100 * gain[q]:.1f}% of the demand alone"} for q, j in enumerate(order)]

    def outcome(bits):
        on = np.asarray(bits, bool)
        after = pool[on].any(axis=0) if on.any() else np.zeros(len(points), bool)
        hot = sum(1 for c in tiles["population_centres"] if (near := np.hypot(points[:, 0] - c["x"], points[:, 1] - c["y"]) <= c["spread_km"]).any()
                  and float(demand[near & ~after].sum()) > 0.5 * float(demand[near].sum()))
        value = float(demand[after].sum())
        return {"coverage_before_failure_pct": round(100 * target, 1), "coverage_after_failure_pct": 0.0,
                "coverage_with_plan_pct": round(100 * value, 1), "coverage_restored": value >= target - 1e-9,
                "cells_used": int(on.sum()), "uncovered_hotspots": hot}

    def violations(bits):
        return [] if sum(bits) == k else [f"{int(sum(bits))} cells instead of {k}"]

    context = {"failed_sites": [TOWERS[t]["name"] for t in failed], "cells_allowed": k, "coverage_before_failure_pct": round(100 * target, 1),
               "penalty": round(penalty, 4)}
    return Problem("placement", dataset, n, variables, Qubo(linear, quadratic, penalty * k * k, [v["label"] for v in variables]),
                   outcome, violations, context, "share of demand", {
        "points": points.tolist(), "demand": demand.tolist(), "covers": [np.flatnonzero(row).tolist() for row in pool],
        "before": np.flatnonzero(before).tolist(), "allowed": k,
        "cities": [{"name": c["name"], "x": c["x"], "y": c["y"], "size": c["size"]} for c in cities],
        "spots": [{"x": spots[j][1], "y": spots[j][2], "radius": reach[spots[j][0]["id"]]} for j in order],
        "failed": [{"x": tiles["sites"][t]["x"], "y": tiles["sites"][t]["y"], "radius": tiles["sites"][t]["radius_km"]} for t in failed],
        "districts": [{"name": c["name"], "x": c["x"], "y": c["y"], "spread": c["spread_km"]} for c in tiles["population_centres"]
                      if (np.hypot(points[:, 0] - c["x"], points[:, 1] - c["y"]) <= c["spread_km"]).any()]})


# ---------- goal 4 ----------
def spectrum_problem(dataset: str, samples: pd.DataFrame, n: int) -> Problem:
    present = sorted(set(samples["tower_id"]))
    state = {**recent_tower_state(), **sheet_state(samples)}
    location = max(present, key=lambda t: state[t]["Congestion"])  # all locations: the most congested one
    topology = scenario_topology(get_scenario(None))
    city = city_cells(topology, state, location)
    cells = build_cells(city)
    demand = np.array([cell["demand"] for cell in cells])
    macro = [i for i, cell in enumerate(cells) if cell["kind"] == "macro"]
    small = sorted((i for i, cell in enumerate(cells) if cell["kind"] == "small"), key=lambda i: (-demand[i], i))
    active = (macro + small[: n - len(macro)])[:n]
    bandwidth = float(city["spectrum"]["total_bandwidth_mhz"])
    evaluate = _Evaluator(received_power_mw(city, cells), channel_blocks(bandwidth, QUANTUM_SUBBANDS),
                          city["spectrum"]["noise_figure_db"], demand)
    own = designated_subbands(cells, evaluate)

    def assignment(bits):
        plan = [0] * len(cells)
        for q, i in enumerate(active):
            plan[i] = 1 + own[i] if bits[q] else 0
        return plan

    value = lambda on: evaluate(assignment([1 if q in on else 0 for q in range(n)]))["objective"]  # noqa: E731
    zero = value(())
    single = np.array([value((q,)) - zero for q in range(n)])
    pair = np.zeros((n, n))
    for i, j in combinations(range(n), 2):
        pair[i, j] = value((i, j)) - zero - single[i] - single[j]
    variables = [{"qubit": q, "label": cells[i]["id"], "detail": f"{demand[i]:.0f} Mbps wanted; 1 = sub-band {own[i] + 1}"}
                 for q, i in enumerate(active)]

    def outcome(bits):
        result = evaluate(assignment(bits))
        return {"fairness_score": round(result["objective"], 4), "total_capacity_mbps": round(float(result["capacity"].sum()), 0),
                "weakest_cell_mbps": round(float(result["capacity"].min()), 1), "average_sinr_db": round(float(result["sinr_db"].mean()), 2),
                "demand_served_pct": round(100 * result["served"], 1), "cells_on_full_band": len(cells) - int(sum(bits)),
                "cells_on_sub_bands": int(sum(bits))}

    context = {"location": TOWERS[location]["name"], "bandwidth_mhz": bandwidth, "cells_fixed_on_full_band": len(cells) - n,
               "full_band_plan": outcome([0] * n)}
    return Problem("spectrum", dataset, n, variables, Qubo(-single, -pair, -zero, [v["label"] for v in variables]),
                   outcome, lambda bits: [], context, "fairness score", {
        "location": TOWERS[location]["name"], "bandwidth": bandwidth, "area": city["area_km"][0], "active": active, "own": own,
        "cells": [{"id": c["id"], "kind": c["kind"], "home": c["tower_id"] == location, "x": c["site"][0], "y": c["site"][1], "azimuth": c["azimuth"],
                   "demand": float(c["demand"])} for c in cells],
        "power": evaluate.power.tolist(), "widths": evaluate.widths.tolist(), "overlap": evaluate.overlap.tolist(), "noise_density": evaluate.noise_density,
        "implementation": IMPLEMENTATION_FACTOR, "efficiency_cap": SPECTRAL_EFFICIENCY_CAP})


BUILDERS = {"kpi": kpi_problem, "routing": routing_problem, "placement": placement_problem, "spectrum": spectrum_problem}


def build(goal: str, dataset: str, samples: pd.DataFrame, qubits: int) -> Problem:
    if qubits not in SIZES:
        raise ValueError(f"Only {' or '.join(map(str, SIZES))} decision variables are supported.")
    problem = BUILDERS[goal](dataset, samples, qubits)
    if not len(problem.variables) == problem.qubo.n == qubits:
        raise AssertionError("The number of decision variables must equal the number of qubits.")
    return problem
