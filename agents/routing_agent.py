"""Congestion-aware traffic routing and congestion control advice.

Each tower's recent throughput is routed to the core over the backhaul graph
(fiber and microwave links from data/network_topology.json).

* Baseline: all traffic follows the lowest base-latency path, ignoring load.
* Optimised: traffic is assigned in small chunks, each placed on the path
  with the lowest load-dependent delay at that moment (incremental traffic
  assignment). Link delay grows with utilisation like a queue,
  delay = base / (1 - utilisation), so busy links are avoided.

Congestion control advice covers links that remain overloaded and towers
whose radio congestion index exceeds the monitor's threshold. All output is
advisory; nothing is applied to the network.
"""

import heapq
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from agents.base import BaseAgent
from agents.network_model import get_scenario, scenario_state, scenario_topology, tower_layout
from agents.quantum_engine import CostFunction, solve
from agents.quantum_planning import CompareRow, QuantumPlan, best_indexes

CHUNKS_PER_TOWER = 20
CONGESTED_UTILISATION = 0.9
BUSY_UTILISATION = 0.7
RADIO_CONGESTION_THRESHOLD = 1.0
MAX_OFFLOAD_SHARE = 0.3
METHOD = "Incremental congestion-aware traffic assignment with queueing delay (deterministic, no AI)"


class RoutePath(BaseModel):
    path: list[str]
    mbps: float
    share: float = Field(ge=0, le=1)


class TowerRoute(BaseModel):
    tower_id: str
    name: str
    load_mbps: float
    radio_latency_ms: float
    congestion_index: float
    baseline_path: list[str]
    paths: list[RoutePath]
    baseline_backhaul_ms: float
    backhaul_ms: float
    end_to_end_ms: float
    rerouted: bool


class LinkState(BaseModel):
    source: str
    target: str
    type: str
    capacity_mbps: float
    base_latency_ms: float
    baseline_load_mbps: float
    baseline_utilisation: float
    load_mbps: float
    utilisation: float
    status: Literal["ok", "busy", "congested"]


class Recommendation(BaseModel):
    kind: Literal["reroute", "offload", "capacity", "shaping"]
    priority: Literal["high", "medium", "low"]
    tower_id: str | None = None
    text: str


class RoutingResult(BaseModel):
    method: str = METHOD
    scenario: str = "current"
    failed_towers: list[str] = Field(default_factory=list)
    cut_links: list[list[str]] = Field(default_factory=list)
    traffic_scale: float
    nodes: list[dict]
    links: list[LinkState]
    routes: list[TowerRoute]
    recommendations: list[Recommendation]
    baseline_max_utilisation: float
    max_utilisation: float
    baseline_congested_links: int
    congested_links: int
    baseline_avg_backhaul_ms: float
    avg_backhaul_ms: float
    summary: str
    quantum: QuantumPlan | None = None


def _link_key(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def _delay(base_ms: float, load: float, capacity: float) -> float:
    """Queue-like delay that rises steeply as a link fills up."""
    utilisation = load / capacity
    if utilisation < 0.95:
        return base_ms / (1 - utilisation)
    # Past 95% keep the cost finite but very steep so overload is a last resort.
    return base_ms / 0.05 * (1 + 20 * (utilisation - 0.95))


def _shortest_path(adjacency, source, target, weight) -> list[str]:
    queue = [(0.0, source, [source])]
    seen = set()
    while queue:
        cost, node, path = heapq.heappop(queue)
        if node == target:
            return path
        if node in seen:
            continue
        seen.add(node)
        for neighbour, link in adjacency[node]:
            if neighbour not in seen:
                heapq.heappush(queue, (cost + weight(link), neighbour, [*path, neighbour]))
    raise ValueError(f"No backhaul path from {source} to {target}.")


def _path_links(path: list[str]) -> list[tuple[str, str]]:
    return [_link_key(a, b) for a, b in zip(path, path[1:])]


def _path_delay(path, links, loads) -> float:
    return sum(
        _delay(links[key]["base_latency_ms"], loads[key], links[key]["capacity_mbps"])
        for key in _path_links(path)
    )


def _status(utilisation: float) -> str:
    if utilisation > CONGESTED_UTILISATION:
        return "congested"
    if utilisation > BUSY_UTILISATION:
        return "busy"
    return "ok"


def _label(node_id: str, layout: dict) -> str:
    return layout[node_id]["name"] if node_id in layout else "core"


def plan_routing(
    traffic_scale: float = 1.0,
    state: dict | None = None,
    scenario_id: str | None = None,
    quantum: bool = False,
) -> RoutingResult:
    scenario = get_scenario(scenario_id)
    topology = scenario_topology(scenario)
    failed = set(topology["failed_towers"])
    layout = {tower_id: tower for tower_id, tower in tower_layout().items() if tower_id not in failed}
    state = state or scenario_state(scenario)
    core = topology["core"]["id"]

    links = {}
    adjacency = {core: [], **{tower_id: [] for tower_id in layout}}
    for link in topology["links"]:
        key = _link_key(link["from"], link["to"])
        links[key] = link
        adjacency[link["from"]].append((link["to"], key))
        adjacency[link["to"]].append((link["from"], key))

    demands = {
        tower_id: round(state[tower_id]["Throughput"] * traffic_scale, 3)
        for tower_id in layout
    }

    # Baseline: lowest base latency, ignoring load.
    baseline_paths = {
        tower_id: _shortest_path(
            adjacency, tower_id, core, lambda key: links[key]["base_latency_ms"],
        )
        for tower_id in layout
    }
    baseline_loads = {key: 0.0 for key in links}
    for tower_id, path in baseline_paths.items():
        for key in _path_links(path):
            baseline_loads[key] += demands[tower_id]

    # Optimised: incremental assignment, biggest demands first in each round.
    loads = {key: 0.0 for key in links}
    assigned: dict[str, dict[tuple, float]] = {tower_id: {} for tower_id in layout}
    order = sorted(layout, key=lambda tower_id: -demands[tower_id])
    for _ in range(CHUNKS_PER_TOWER):
        for tower_id in order:
            chunk = demands[tower_id] / CHUNKS_PER_TOWER
            path = _shortest_path(
                adjacency,
                tower_id,
                core,
                lambda key, chunk=chunk: _delay(
                    links[key]["base_latency_ms"], loads[key] + chunk, links[key]["capacity_mbps"],
                ),
            )
            for key in _path_links(path):
                loads[key] += chunk
            assigned[tower_id][tuple(path)] = assigned[tower_id].get(tuple(path), 0.0) + chunk

    routes = []
    for tower_id in layout:
        demand = demands[tower_id]
        paths = [
            RoutePath(path=list(path), mbps=round(mbps, 2), share=round(mbps / demand, 3) if demand else 0)
            for path, mbps in sorted(assigned[tower_id].items(), key=lambda item: -item[1])
        ]
        backhaul = sum(
            item.share * _path_delay(item.path, links, loads) for item in paths
        )
        baseline_backhaul = _path_delay(baseline_paths[tower_id], links, baseline_loads)
        radio_latency = state[tower_id]["Latency"]
        routes.append(TowerRoute(
            tower_id=tower_id,
            name=layout[tower_id]["name"],
            load_mbps=demand,
            radio_latency_ms=round(radio_latency, 2),
            congestion_index=round(state[tower_id]["Congestion"], 2),
            baseline_path=baseline_paths[tower_id],
            paths=paths,
            baseline_backhaul_ms=round(baseline_backhaul, 2),
            backhaul_ms=round(backhaul, 2),
            end_to_end_ms=round(radio_latency + backhaul, 2),
            rerouted=[item.path for item in paths] != [baseline_paths[tower_id]],
        ))

    link_states = []
    for key, link in links.items():
        capacity = link["capacity_mbps"]
        link_states.append(LinkState(
            source=link["from"],
            target=link["to"],
            type=link["type"],
            capacity_mbps=capacity,
            base_latency_ms=link["base_latency_ms"],
            baseline_load_mbps=round(baseline_loads[key], 2),
            baseline_utilisation=round(baseline_loads[key] / capacity, 3),
            load_mbps=round(loads[key], 2),
            utilisation=round(loads[key] / capacity, 3),
            status=_status(loads[key] / capacity),
        ))

    recommendations = _recommendations(routes, link_states, layout, state, demands, topology)
    total = sum(demands.values()) or 1
    baseline_avg = sum(route.baseline_backhaul_ms * route.load_mbps for route in routes) / total
    optimised_avg = sum(route.backhaul_ms * route.load_mbps for route in routes) / total
    baseline_max = max(link.baseline_utilisation for link in link_states)
    optimised_max = max(link.utilisation for link in link_states)
    baseline_congested = sum(link.baseline_utilisation > CONGESTED_UTILISATION for link in link_states)
    congested = sum(link.status == "congested" for link in link_states)

    nodes = [
        {"id": core, "name": topology["core"]["name"], "x": topology["core"]["x"], "y": topology["core"]["y"], "kind": "core"},
        *[
            {"id": tower_id, "name": tower["name"], "x": tower["x"], "y": tower["y"], "kind": "tower",
             "load_mbps": demands[tower_id], "congestion_index": round(state[tower_id]["Congestion"], 2)}
            for tower_id, tower in layout.items()
        ],
    ]
    summary = (
        f"Busiest link {baseline_max:.0%} → {optimised_max:.0%} utilised; "
        f"congested links {baseline_congested} → {congested}; "
        f"average backhaul delay {baseline_avg:.1f} → {optimised_avg:.1f} ms."
    )
    quantum_plan = None
    if quantum:
        quantum_plan = _quantum_routing(
            adjacency, links, layout, demands, core, baseline_paths, routes,
            baseline_max, optimised_max, baseline_congested, congested, baseline_avg, optimised_avg,
            seed=int(traffic_scale * 100) + len(scenario["id"]),
        )
    return RoutingResult(
        scenario=scenario["id"],
        failed_towers=sorted(failed),
        cut_links=topology["cut_links"],
        quantum=quantum_plan,
        traffic_scale=traffic_scale,
        nodes=nodes,
        links=link_states,
        routes=routes,
        recommendations=recommendations,
        baseline_max_utilisation=round(baseline_max, 3),
        max_utilisation=round(optimised_max, 3),
        baseline_congested_links=baseline_congested,
        congested_links=congested,
        baseline_avg_backhaul_ms=round(baseline_avg, 2),
        avg_backhaul_ms=round(optimised_avg, 2),
        summary=summary,
    )


def _recommendations(routes, link_states, layout, state, demands, topology) -> list[Recommendation]:
    advice = []
    label = lambda node_id: _label(node_id, layout)  # noqa: E731

    for route in routes:
        if not route.rerouted:
            continue
        alternates = [item for item in route.paths if item.path != route.baseline_path]
        for item in alternates[:2]:
            via = " → ".join(label(node) for node in item.path[1:-1]) or "direct link"
            advice.append(Recommendation(
                kind="reroute",
                priority="high" if route.baseline_backhaul_ms > 2 * route.backhaul_ms else "medium",
                tower_id=route.tower_id,
                text=(
                    f"Send {item.share:.0%} of {route.name} traffic ({item.mbps:.0f} Mbps) via {via}; "
                    f"backhaul delay {route.baseline_backhaul_ms:.1f} → {route.backhaul_ms:.1f} ms."
                ),
            ))

    for link in link_states:
        if link.status != "congested":
            continue
        excess = link.load_mbps - CONGESTED_UTILISATION * link.capacity_mbps
        name = f"{label(link.source)} – {label(link.target)}"
        advice.append(Recommendation(
            kind="capacity",
            priority="high",
            text=(
                f"{name} {link.type} link stays at {link.utilisation:.0%} after rerouting. Add about "
                f"{excess:.0f} Mbps capacity, or shape best-effort traffic by that amount."
            ),
        ))

    capacity = {tower_id: tower["cell_capacity_mbps"] for tower_id, tower in layout.items()}
    neighbours = {tower_id: set() for tower_id in layout}
    for link in topology["links"]:
        if link["from"] in layout and link["to"] in layout:
            neighbours[link["from"]].add(link["to"])
            neighbours[link["to"]].add(link["from"])
    for tower_id in sorted(layout, key=lambda item: -state[item]["Congestion"]):
        congestion = state[tower_id]["Congestion"]
        if congestion <= RADIO_CONGESTION_THRESHOLD:
            continue
        share = min(MAX_OFFLOAD_SHARE, 1 - RADIO_CONGESTION_THRESHOLD / congestion)
        wanted = demands[tower_id] * share
        candidates = sorted(
            (
                (state[other]["Congestion"], other)
                for other in neighbours[tower_id]
                if state[other]["Congestion"] < congestion
                and capacity[other] - demands[other] > 0
            ),
        )
        name = layout[tower_id]["name"]
        if not candidates:
            advice.append(Recommendation(
                kind="shaping",
                priority="high",
                tower_id=tower_id,
                text=(
                    f"{name} radio congestion index {congestion:.2f} (> {RADIO_CONGESTION_THRESHOLD:g}) with no "
                    f"less-loaded neighbour. Apply admission control or QoS shaping to about {wanted:.0f} Mbps."
                ),
            ))
            continue
        target_congestion, target = candidates[0]
        spare = capacity[target] - demands[target]
        moved = min(wanted, spare * 0.5)
        advice.append(Recommendation(
            kind="offload",
            priority="high" if congestion > 2 * RADIO_CONGESTION_THRESHOLD else "medium",
            tower_id=tower_id,
            text=(
                f"{name} radio congestion index {congestion:.2f}: enable mobility load balancing to hand "
                f"over cell-edge users (about {moved:.0f} Mbps) to {layout[target]['name']} "
                f"(index {target_congestion:.2f}, {spare:.0f} Mbps spare)."
            ),
        ))

    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(advice, key=lambda item: order[item.priority])


# ---------- quantum answer: split each tower's traffic over two paths ----------
MAX_QUBITS = 16


def _simple_paths(adjacency, source, target, max_hops=3) -> list[list[str]]:
    found, stack = [], [(source, [source])]
    while stack:
        node, path = stack.pop()
        if node == target:
            found.append(path)
            continue
        if len(path) > max_hops:
            continue
        for neighbour, _ in adjacency[node]:
            if neighbour not in path:
                stack.append((neighbour, [*path, neighbour]))
    return found


def _link_delays(loads: np.ndarray, base: np.ndarray, capacity: np.ndarray) -> np.ndarray:
    """Vectorised _delay for arrays of loads (any shape, last axis = links)."""
    utilisation = loads / capacity
    safe = np.minimum(utilisation, 0.95)
    return np.where(utilisation < 0.95, base / (1 - safe), base / 0.05 * (1 + 20 * (utilisation - 0.95)))


def _quantum_routing(adjacency, links, layout, demands, core, baseline_paths, routes,
                     baseline_max, optimised_max, baseline_congested, congested, baseline_avg, optimised_avg,
                     seed=0) -> QuantumPlan:
    keys = list(links)
    base = np.array([links[key]["base_latency_ms"] for key in keys])
    capacity = np.array([links[key]["capacity_mbps"] for key in keys])
    towers = [tower_id for tower_id in layout if demands[tower_id] > 0]
    pairs = {}
    for tower_id in towers:
        paths = _simple_paths(adjacency, tower_id, core)
        paths.sort(key=lambda path: (sum(links[key]["base_latency_ms"] for key in _path_links(path)), len(path)))
        if len(paths) >= 2:
            pairs[tower_id] = (paths[0], paths[1])  # main path, best alternative
    movable = list(pairs)
    bits_per_tower = max(1, min(5, MAX_QUBITS // max(1, len(movable))))
    levels = 2 ** bits_per_tower - 1  # moved share = m / levels, m written in binary
    total = sum(demands[tower_id] for tower_id in towers) or 1

    # Fixed load: towers with a single path, and every tower's main path before any chunk moves.
    fixed = np.zeros(len(keys))
    for tower_id in towers:
        main = pairs[tower_id][0] if tower_id in pairs else baseline_paths[tower_id]
        for key in _path_links(main):
            fixed[keys.index(key)] += demands[tower_id]
    # Qubit (tower, k) is bit k of m: it moves d * 2^k / levels from the main path to the alternative.
    variables = [(tower_id, k) for tower_id in movable for k in range(bits_per_tower)]
    n = len(variables)
    delta = np.zeros((n, len(keys)))
    for a, (tower_id, k) in enumerate(variables):
        size = demands[tower_id] * 2 ** k / levels
        main, alternative = pairs[tower_id]
        for key in _path_links(main):
            delta[a, keys.index(key)] -= size
        for key in _path_links(alternative):
            delta[a, keys.index(key)] += size

    labels = [f"{tower_id}#bit{k}" for tower_id, k in variables]
    report, decisions, quantum_eval, best_eval = None, [], None, None
    if n:
        # Exact cost of every chunk assignment under the queue-delay model (no approximation).
        states = np.arange(2 ** n)
        bits = ((states[:, None] >> np.arange(n)) & 1).astype(float)
        loads = fixed + bits @ delta
        avg = (loads * _link_delays(loads, base, capacity)).sum(axis=1) / total
        best_state = int(np.argmin(avg))
        chosen, report = solve(
            CostFunction(avg, labels),
            f"Split each tower's traffic over two paths in {levels + 1} levels ({n} qubits)", seed,
        )
        x = np.zeros(n)
        x[chosen] = 1

        def evaluate(vector):
            load = fixed + vector @ delta
            util = load / capacity
            return {"max_utilisation": float(util.max()), "congested": int((util > CONGESTED_UTILISATION).sum()),
                    "avg_ms": float((load * _link_delays(load, base, capacity)).sum() / total)}

        quantum_eval, best_eval = evaluate(x), evaluate(bits[best_state])
        label = lambda node: layout[node]["name"] if node in layout else "Core"  # noqa: E731
        for tower_id in movable:
            moved = sum(int(x[a]) * 2 ** k for a, (owner, k) in enumerate(variables) if owner == tower_id)
            main, alternative = pairs[tower_id]
            share = moved / levels
            route = lambda path: " → ".join(label(node) for node in path)  # noqa: E731
            if moved == 0:
                decisions.append(f"{layout[tower_id]['name']}: all traffic on {route(main)}")
            else:
                decisions.append(
                    f"{layout[tower_id]['name']}: {1 - share:.0%} on {route(main)}, {share:.0%} on {route(alternative)}"
                )
    columns = [
        "Shortest path (no planning)",
        "Classical: 20 small steps, any path",
        f"Quantum BF-DCQO: {levels + 1} split levels, 2 paths",
        "Best possible with the same levels",
    ]

    def row(metric, values, fmt, hint=""):
        shown = [fmt.format(value) if value is not None else "—" for value in values]
        usable = [value if value is not None else float("inf") for value in values]
        return CompareRow(metric=metric, values=shown, best=best_indexes(usable[:3], True), hint=hint)

    q = quantum_eval or {"max_utilisation": None, "congested": None, "avg_ms": None}
    b = best_eval or {"max_utilisation": None, "congested": None, "avg_ms": None}
    pct = lambda value: None if value is None else 100 * value  # noqa: E731
    rows = [
        row("Busiest link (% full)", [pct(baseline_max), pct(optimised_max), pct(q["max_utilisation"]), pct(b["max_utilisation"])],
            "{:.0f}%", "Lower is better; above 90% a link is congested."),
        row("Congested links", [baseline_congested, congested, q["congested"], b["congested"]], "{:.0f}"),
        row("Average backhaul delay (ms)", [baseline_avg, optimised_avg, q["avg_ms"], b["avg_ms"]], "{:.1f}",
            "Traffic-weighted delay from tower to core (queue model)."),
    ]
    if quantum_eval is None:
        verdict = "No tower has a second backhaul path in this scenario, so there is nothing to split."
    else:
        gap = quantum_eval["avg_ms"] - best_eval["avg_ms"]
        verdict = (
            f"The quantum plan gives {quantum_eval['avg_ms']:.1f} ms average delay"
            + (" — the best possible with these split levels (all " f"{2 ** n:,} combinations were checked)."
               if gap < 1e-6 else f"; the best possible with these split levels is {best_eval['avg_ms']:.1f} ms.")
            + f" The classical method, which moves traffic in 20 small steps over any path, gives {optimised_avg:.1f} ms."
            + (" Quantum is better here." if quantum_eval["avg_ms"] < optimised_avg - 1e-6
               else " Classical is better or equal here: it can use any path and finer steps.")
        )
    return QuantumPlan(
        tool="routing",
        question="How much of each tower's traffic should move from its main path to its alternative path?",
        formulation=(
            f"For each tower, {bits_per_tower} qubits hold a binary number m = 0…{levels}: the share m/{levels} of its traffic "
            f"moves from its main path to its best alternative path ({n} qubits). Cost = average delay from the queue model, base/(1 − utilisation) "
            "on every link, used exactly (it contains many-qubit terms, not only pairs)."
        ),
        qubits=n,
        decisions=decisions,
        columns=columns,
        rows=rows,
        verdict=verdict,
        report=report,
    ) if report else None


class RoutingInput(BaseModel):
    traffic_scale: float = Field(default=1.0, ge=0.1, le=3.0)


class RoutingAgent(BaseAgent):
    name = "RoutingAgent"
    role = (
        "Routes each tower's traffic over the backhaul graph with congestion-aware traffic "
        "assignment and suggests rerouting, offload, shaping or capacity upgrades. Deterministic."
    )
    input_model = RoutingInput
    output_model = RoutingResult

    async def process(self, payload: RoutingInput) -> RoutingResult:
        return plan_routing(payload.traffic_scale, quantum=False)
