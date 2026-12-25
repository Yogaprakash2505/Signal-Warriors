"""Tower and base-station placement for maximum coverage, including disaster mode.

All 8 cities are planned together, side by side as square tiles, so the planner
also decides which city needs a new site most. Demand is modelled on a 1 km
grid from the assumed districts in data/network_topology.json, weighted by the
DataUsed KPI. The reach of each monitored site follows its Signal KPI.
Candidate sites sit on a coarser grid. A site covers every grid cell within its
radius, inside its own city only.

* Planning mode: find the fewest new macro sites (on top of the working
  towers) that reach the coverage target.
* Disaster mode: the listed towers have failed. Find the fewest emergency
  cells on wheels (smaller radius) that restore coverage to the target,
  which defaults to the coverage before the failure.

Each step solves a maximal covering location problem as a mixed-integer
programme with scipy's HiGHS solver, with a greedy fallback.
"""

import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import Bounds, LinearConstraint, milp

from agents.base import BaseAgent
from agents.network_model import city_tiles, get_scenario, scenario_state, scenario_topology
from agents.quantum_engine import CostFunction, solve
from agents.quantum_planning import CompareRow, QuantumPlan, best_indexes

METHOD = "Maximal covering location problem solved as a MILP (scipy HiGHS), greedy fallback"
MIN_DEMAND = 0.01  # ignore near-empty grid cells
SOLVER_SECONDS = 10
# HiGHS can spin forever (and block the whole server) when several request threads
# call it at the same time, so every solve runs on this one long-lived thread.
_solver_thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="placement-solver")


class Site(BaseModel):
    id: str
    name: str
    x: float
    y: float
    radius_km: float
    kind: Literal["existing", "failed", "new_macro", "emergency"]
    covered_share: float = Field(description="Demand share this site adds on top of the sites before it.")


class GridCell(BaseModel):
    x: float
    y: float
    demand: float
    covered_before: bool
    covered_after: bool


class Hotspot(BaseModel):
    name: str
    x: float
    y: float
    uncovered_share: float


class CityCoverage(BaseModel):
    id: str
    name: str
    x: float
    y: float
    size: float
    signal_dbm: float | None = None
    coverage_before: float
    coverage_after: float


class PlacementResult(BaseModel):
    method: str = METHOD
    scenario: str = "current"
    failed_towers: list[str] = Field(default_factory=list)
    mode: Literal["planning", "disaster"]
    target_coverage: float
    radius_km: float
    baseline_coverage: float = Field(description="Coverage with every tower working.")
    coverage_before: float = Field(description="Coverage before new sites (after failures in disaster mode).")
    coverage_after: float
    target_met: bool
    solver: str
    sites: list[Site]
    new_sites: list[Site]
    grid: list[GridCell]
    uncovered_hotspots: list[Hotspot]
    cities: list[CityCoverage]
    area_km: list[float]
    summary: str
    population_centres: list[dict] = Field(default_factory=list)
    quantum: QuantumPlan | None = None
    quantum_note: str | None = None


def demand_grid(topology: dict) -> tuple[np.ndarray, np.ndarray]:
    width, height = topology["area_km"]
    step, tile = topology["planning"]["grid_step_km"], topology["planning"]["tile_km"]
    xs = np.arange(step / 2, width, step)
    ys = np.arange(step / 2, height, step)
    points = np.array([(x, y) for y in ys for x in xs])
    demand = np.zeros(len(points))
    for centre in topology["population_centres"]:
        distance2 = (points[:, 0] - centre["x"]) ** 2 + (points[:, 1] - centre["y"]) ** 2
        inside = _same_tile(points, (centre["x"], centre["y"]), tile)
        demand += inside * centre["weight"] * np.exp(-distance2 / (2 * centre["spread_km"] ** 2))
    demand[demand < MIN_DEMAND] = 0.0
    return points, demand / demand.sum()


def candidate_sites(topology: dict) -> np.ndarray:
    width, height = topology["area_km"]
    step = topology["planning"]["candidate_step_km"]
    return np.array([
        (x, y)
        for y in np.arange(step / 2, height, step)
        for x in np.arange(step / 2, width, step)
    ])


def _same_tile(points: np.ndarray, site: tuple[float, float], tile_km: float) -> np.ndarray:
    return (points // tile_km == np.array(site) // tile_km).all(axis=1)


def _covers(points: np.ndarray, site: tuple[float, float], radius: float, tile_km: float) -> np.ndarray:
    near = np.hypot(points[:, 0] - site[0], points[:, 1] - site[1]) <= radius + 1e-9
    return near & _same_tile(points, site, tile_km)


def _solve_max_cover(demand, base_covered, cover_matrix, count) -> tuple[list[int], str]:
    """Choose `count` candidates maximising newly covered demand."""
    chosen, solver = _solve_cached(
        np.asarray(demand, dtype=float).tobytes(), np.asarray(base_covered, dtype=bool).tobytes(),
        np.asarray(cover_matrix, dtype=bool).tobytes(), len(cover_matrix), count,
    )
    return list(chosen), solver


@lru_cache(maxsize=256)
def _solve_cached(demand: bytes, base_covered: bytes, cover_matrix: bytes, n_sites: int, count: int):
    """Same question, same answer: the screens ask for the same plans again and again."""
    weights = np.frombuffer(demand, dtype=float)
    matrix = np.frombuffer(cover_matrix, dtype=bool).reshape(n_sites, len(weights))
    chosen, solver = _solve(weights, np.frombuffer(base_covered, dtype=bool), matrix, count)
    return tuple(chosen), solver


def _solve(demand, base_covered, cover_matrix, count) -> tuple[list[int], str]:
    open_cells = (~base_covered) & (demand > 0)
    if count == 0 or not open_cells.any():
        return [], "trivial"
    weights = demand[open_cells]
    matrix = cover_matrix[:, open_cells]  # candidates x open cells
    useful = matrix.any(axis=1)
    if not useful.any():
        return [], "trivial"
    candidates = np.flatnonzero(useful)
    matrix = matrix[candidates]
    n_sites, n_cells = matrix.shape
    count = min(count, n_sites)

    # Variables: x (site chosen, binary) then y (cell covered, 0..1).
    objective = np.concatenate([np.full(n_sites, 1e-6), -weights])  # tiny cost breaks ties
    cover_rows = np.hstack([-matrix.T.astype(float), np.eye(n_cells)])  # y_i - sum x_j <= 0
    budget_row = np.concatenate([np.ones(n_sites), np.zeros(n_cells)])
    constraints = [
        LinearConstraint(cover_rows, -np.inf, 0),
        LinearConstraint(budget_row[None, :], 0, count),
    ]
    integrality = np.concatenate([np.ones(n_sites), np.zeros(n_cells)])
    result = _solver_thread.submit(
        milp,
        objective,
        constraints=constraints,
        integrality=integrality,
        bounds=Bounds(0, 1),
        options={"time_limit": SOLVER_SECONDS},
    ).result()
    if result.x is not None:
        chosen = [int(candidates[j]) for j in np.flatnonzero(result.x[:n_sites] > 0.5)]
        return chosen, "milp_optimal" if result.status == 0 else "milp_time_limit"

    # Greedy fallback: repeatedly take the site adding the most demand.
    covered = np.zeros(n_cells, dtype=bool)
    chosen = []
    for _ in range(count):
        gains = (matrix & ~covered).astype(float) @ weights
        best = int(np.argmax(gains))
        if gains[best] <= 0:
            break
        chosen.append(int(candidates[best]))
        covered |= matrix[best]
    return chosen, "greedy"


DEFAULT_PLANNING_TARGET = 0.8


def plan_placement(
    target_coverage: float | None = None,
    max_new_sites: int = 6,
    failed_towers: list[str] | None = None,
    radius_km: float | None = None,
    scenario_id: str | None = None,
    quantum: bool = False,
) -> PlacementResult:
    scenario = get_scenario(scenario_id)
    base = scenario_topology(scenario)
    topology = city_tiles(base, scenario_state(scenario))
    layout = topology["sites"]
    failed = sorted(set(failed_towers or []) | set(base["failed_towers"]))
    unknown = [tower_id for tower_id in failed if tower_id not in layout]
    if unknown:
        raise ValueError(f"Unknown location(s): {', '.join(unknown)}.")
    mode = "disaster" if failed else "planning"
    planning = topology["planning"]
    macro_radius, tile = planning["macro_radius_km"], planning["tile_km"]
    radius = radius_km or (planning["emergency_radius_km"] if mode == "disaster" else macro_radius)

    points, demand = demand_grid(topology)
    all_covered = np.zeros(len(points), dtype=bool)
    working_covered = np.zeros(len(points), dtype=bool)
    sites = []
    for tower_id, tower in layout.items():
        cover = _covers(points, (tower["x"], tower["y"]), tower["radius_km"], tile)
        all_covered |= cover
        is_failed = tower_id in failed
        added = float(demand[cover & ~working_covered].sum()) if not is_failed else 0.0
        if not is_failed:
            working_covered |= cover
        sites.append(Site(
            id=tower_id, name=tower["name"], x=tower["x"], y=tower["y"], radius_km=tower["radius_km"],
            kind="failed" if is_failed else "existing", covered_share=round(added, 4),
        ))

    candidates = candidate_sites(topology)
    cover_matrix = np.array([_covers(points, tuple(site), radius, tile) for site in candidates])

    coverage_before = float(demand[working_covered].sum())
    baseline = float(demand[all_covered].sum())
    if target_coverage is None:
        # Disaster mode restores the pre-failure service level by default.
        target_coverage = (
            math.floor(baseline * 1000) / 1000 if mode == "disaster" else DEFAULT_PLANNING_TARGET
        )
    chosen, solver = [], "not_needed"
    if coverage_before < target_coverage:
        for count in range(1, max_new_sites + 1):
            chosen, solver = _solve_max_cover(demand, working_covered, cover_matrix, count)
            gained = cover_matrix[chosen].any(axis=0) if chosen else np.zeros(len(points), dtype=bool)
            if float(demand[working_covered | gained].sum()) >= target_coverage - 1e-9:
                break

    final_covered = working_covered.copy()
    new_sites = []
    kind = "emergency" if mode == "disaster" else "new_macro"
    # Order new sites by the demand each adds, largest first.
    remaining = list(chosen)
    while remaining:
        gains = [float(demand[cover_matrix[j] & ~final_covered].sum()) for j in remaining]
        best = remaining.pop(int(np.argmax(gains)))
        x, y = candidates[best]
        city = _city_at(topology["tiles"], x, y)
        new_sites.append(Site(
            id=f"{kind}-{len(new_sites) + 1}",
            name=f"{city['name']} · {_spot(city, x, y)}",
            x=float(x), y=float(y), radius_km=radius, kind=kind,
            covered_share=round(max(gains), 4),
        ))
        final_covered |= cover_matrix[best]

    coverage_after = float(demand[final_covered].sum())
    hotspots = _uncovered_hotspots(topology, points, demand, final_covered)
    grid = [
        GridCell(
            x=float(x), y=float(y), demand=round(float(value), 5),
            covered_before=bool(before), covered_after=bool(after),
        )
        for (x, y), value, before, after in zip(points, demand, working_covered, final_covered)
        if value > 0
    ]
    cities = []
    for city in topology["tiles"]:
        inside = _same_tile(points, (city["x"], city["y"]), tile)
        total = demand[inside].sum()
        cities.append(CityCoverage(
            **city, coverage_before=round(float(demand[inside & working_covered].sum() / total), 4),
            coverage_after=round(float(demand[inside & final_covered].sum() / total), 4),
        ))
    target_met = coverage_after >= target_coverage - 1e-9
    summary = _summary(mode, failed, layout, baseline, coverage_before, coverage_after,
                       new_sites, target_coverage, target_met)
    quantum_plan, quantum_note = None, None
    if quantum:
        if not new_sites:
            quantum_note = "No new site is needed, so there is nothing for the quantum solver to choose."
        else:
            quantum_plan = _quantum_placement(
                demand, working_covered, cover_matrix, candidates, topology["tiles"], chosen, coverage_before,
                coverage_after, target_coverage, max_new_sites, mode, seed=len(failed) * 7 + len(scenario["id"]),
            )
    return PlacementResult(
        scenario=scenario["id"],
        failed_towers=failed,
        population_centres=topology["population_centres"],
        quantum=quantum_plan,
        quantum_note=quantum_note,
        mode=mode,
        target_coverage=target_coverage,
        radius_km=radius,
        baseline_coverage=round(baseline, 4),
        coverage_before=round(coverage_before, 4),
        coverage_after=round(coverage_after, 4),
        target_met=target_met,
        solver=solver,
        sites=sites + new_sites,
        new_sites=new_sites,
        grid=grid,
        uncovered_hotspots=hotspots,
        cities=cities,
        area_km=topology["area_km"],
        summary=summary,
    )


def _city_at(tiles: list[dict], x: float, y: float) -> dict:
    return next(t for t in tiles if 0 <= x - t["x"] < t["size"] and 0 <= y - t["y"] < t["size"])


def _spot(city: dict, x: float, y: float) -> str:
    """Position relative to the city's monitored site, for example '4.5 km south, 1.5 km east'."""
    dx, dy = x - city["x"] - city["size"] / 2, y - city["y"] - city["size"] / 2
    parts = [(abs(dy), "north" if dy > 0 else "south"), (abs(dx), "east" if dx > 0 else "west")]
    return ", ".join(f"{value:.1f} km {word}" for value, word in sorted(parts, reverse=True) if value > 0)


def _uncovered_hotspots(topology, points, demand, covered) -> list[Hotspot]:
    hotspots = []
    for centre in topology["population_centres"]:
        near = np.hypot(points[:, 0] - centre["x"], points[:, 1] - centre["y"]) <= 2 * centre["spread_km"]
        near &= _same_tile(points, (centre["x"], centre["y"]), topology["planning"]["tile_km"])
        uncovered = float(demand[near & ~covered].sum())
        if uncovered >= 0.005:
            hotspots.append(Hotspot(
                name=centre["name"], x=centre["x"], y=centre["y"], uncovered_share=round(uncovered, 4),
            ))
    return sorted(hotspots, key=lambda item: -item.uncovered_share)


def _summary(mode, failed, layout, baseline, before, after, new_sites, target, met) -> str:
    sites = f"{len(new_sites)} {'emergency cell' if mode == 'disaster' else 'new site'}{'s' if len(new_sites) != 1 else ''}"
    if mode == "disaster":
        names = ", ".join(layout[tower_id]["name"] for tower_id in failed)
        text = (
            f"With {names} down, coverage falls from {baseline:.0%} to {before:.0%}. "
            f"{sites} restore it to {after:.0%}"
        )
    else:
        text = f"The 8 monitored sites cover {before:.0%} of the assumed demand. {sites} raise it to {after:.0%}"
    if not new_sites and met:
        return f"{text.split('.')[0]}. The {target:.0%} target is already met."
    return f"{text} ({'meets' if met else 'below'} the {target:.0%} target)."


# ---------- quantum answer: which candidate sites to open ----------
QUANTUM_CANDIDATES = 14
EXACT_COUNT_PENALTY = 1.0  # coverage is a share (0..1), so one site too many or too few never pays


def _quantum_placement(demand, working_covered, cover_matrix, candidates, tiles, classical_chosen,
                       coverage_before, classical_after, target, max_sites, mode, seed=0) -> QuantumPlan:
    open_cells = (~working_covered) & (demand > 0)
    gains = (cover_matrix[:, open_cells].astype(float) @ demand[open_cells])
    # Screening (classical pre-processing): keep the spots the MILP and a greedy pass would use,
    # then fill up with the spots that add the most uncovered demand on their own.
    covered, greedy = np.zeros(int(open_cells.sum()), dtype=bool), []
    reach_all = cover_matrix[:, open_cells]
    for _ in range(max_sites):
        extra = (reach_all & ~covered).astype(float) @ demand[open_cells]
        best = int(np.argmax(extra))
        if extra[best] <= 0:
            break
        greedy.append(best)
        covered |= reach_all[best]
    pool = list(dict.fromkeys([*map(int, classical_chosen), *greedy]))
    pool += [int(j) for j in np.argsort(-gains) if gains[j] > 0 and int(j) not in pool]
    pool = pool[:QUANTUM_CANDIDATES]
    n = len(pool)
    states = np.arange(2 ** n)
    bits = ((states[:, None] >> np.arange(n)) & 1).astype(np.int8)
    reach = cover_matrix[pool][:, open_cells].astype(np.int8)  # pool x open cells
    coverage = coverage_before + ((bits @ reach) > 0).astype(float) @ demand[open_cells]
    count = bits.sum(axis=1)
    spots = [(city := _city_at(tiles, *candidates[j]))["name"] + ", " + _spot(city, *candidates[j]) for j in pool]
    labels = [f"site {spot}" for spot in spots]
    # Same procedure as the classical planner: for k = 1, 2, ... find the k sites with the most
    # coverage; stop at the first k that meets the target. Cost = -coverage + penalty * (count - k)^2.
    report, chosen, runs = None, [], 0
    for k in range(1, min(max_sites, n) + 1):
        energies = -coverage + EXACT_COUNT_PENALTY * (count - k) ** 2
        chosen, report = solve(
            CostFunction(energies, labels), f"Best {k} of {n} candidate sites ({n} qubits)", seed + k,
        )
        runs += 1
        if coverage[sum(1 << q for q in chosen)] >= target - 1e-9:
            break
    state = sum(1 << q for q in chosen)
    q_sites, q_coverage = len(chosen), float(coverage[state])
    reaching = np.flatnonzero(coverage >= target - 1e-9)
    if len(reaching):
        fewest = int(count[reaching].min())
        group = reaching[count[reaching] == fewest]
        best_state = int(group[np.argmax(coverage[group])])
    else:
        best_state = int(np.argmax(coverage - 1e-3 * count))
    b_sites, b_coverage = int(count[best_state]), float(coverage[best_state])
    c_sites = len(classical_chosen)
    word = "emergency cell" if mode == "disaster" else "new site"
    columns = [
        f"Classical MILP (all {len(candidates)} candidates)",
        f"Quantum BF-DCQO ({n} screened candidates)",
        f"Best possible from the same {n} candidates",
    ]
    rows = [
        CompareRow(metric=f"{word.capitalize()}s needed", values=[str(c_sites), str(q_sites), str(b_sites)],
                   best=best_indexes([c_sites, q_sites], True), hint="Fewer is better."),
        CompareRow(metric="Coverage after", values=[f"{classical_after:.1%}", f"{q_coverage:.1%}", f"{b_coverage:.1%}"],
                   best=best_indexes([round(classical_after, 6), round(q_coverage, 6)], False),
                   hint=f"Share of demand covered. Target {target:.1%}."),
        CompareRow(metric="Target met", values=["yes" if classical_after >= target - 1e-9 else "no",
                                                "yes" if q_coverage >= target - 1e-9 else "no",
                                                "yes" if b_coverage >= target - 1e-9 else "no"]),
    ]
    article = "an" if word[0] in "aeiou" else "a"
    decisions = [f"Open {article} {word} in {spots[q]} of the monitored site" for q in chosen]
    same_count = q_sites == c_sites
    quantum_best = q_sites == b_sites and abs(q_coverage - b_coverage) < 1e-9
    verdict = (
        f"The quantum answer uses {q_sites} {word}{'s' if q_sites != 1 else ''} and covers {q_coverage:.1%}"
        + (" — the best possible from its candidates (all " f"{2 ** n:,} subsets were checked)."
           if quantum_best else f"; the best from its candidates is {b_sites} covering {b_coverage:.1%}.")
        + (f" The classical MILP, which can use all {len(candidates)} candidate spots, also needs {c_sites}." if same_count
           else f" The classical MILP needs {c_sites}.")
    )
    return QuantumPlan(
        tool="placement",
        question=f"Which candidate spots should get {article} {word}?",
        formulation=(
            f"One qubit per candidate spot: {n} screened spots ({n} qubits, {2 ** n:,} possible choices). "
            f"For k = 1, 2, … sites the quantum solver finds the k spots with the most coverage (exact coverage, "
            f"overlaps counted correctly; a penalty keeps exactly k spots) and stops at the first k that reaches "
            f"the {target:.1%} target ({runs} run{'s' if runs != 1 else ''})."
        ),
        qubits=n,
        decisions=decisions,
        columns=columns,
        rows=rows,
        verdict=verdict,
        report=report,
    )


class PlacementInput(BaseModel):
    target_coverage: float | None = Field(
        default=None, ge=0.5, le=1.0,
        description="Defaults to 80% when planning and to the pre-failure coverage in disaster mode.",
    )
    max_new_sites: int = Field(default=6, ge=0, le=16)
    failed_towers: list[str] = Field(default_factory=list)
    radius_km: float | None = Field(default=None, ge=1.0, le=10.0)


class PlacementAgent(BaseAgent):
    name = "PlacementAgent"
    role = (
        "Chooses the fewest new or emergency sites that reach a coverage target, solving a "
        "maximal covering location problem; disaster mode re-plans around failed sites. Deterministic."
    )
    input_model = PlacementInput
    output_model = PlacementResult

    async def process(self, payload: PlacementInput) -> PlacementResult:
        return plan_placement(
            payload.target_coverage,
            payload.max_new_sites,
            payload.failed_towers,
            payload.radius_km,
            quantum=False,
        )
