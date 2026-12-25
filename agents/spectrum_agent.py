"""Spectrum allocation for dense networks: channel assignment against interference.

Radio interference only happens inside one city, so one location is planned at
a time: its monitored site (three sectors), two assumed neighbour sites and a
dense layer of six assumed small cells. The monitored site's traffic, signal
and congestion come from its KPIs. For every cell we estimate the signal at a
service point it serves and the interference each
other cell causes there, using a 3GPP-style sector antenna pattern (omni for
small cells) and log-distance path loss.

The band can be split into N equal sub-bands. Each cell uses either the full
band or one sub-band. Interference between two cells is scaled by how much
their channels overlap, and each cell's power is spread over its own channel
width, so a narrow channel has higher power density but less capacity.

For each N the planner assigns channels with a greedy start plus local search,
maximising the demand-weighted sum of log-capacities (proportional fairness:
more total capacity without starving any cell), then picks the best N.

Baselines: reuse-1 (every cell on the full band) and reuse-3 (macro sectors
split by direction, small cells spread over the three sub-bands). Results are
model estimates, not measurements.
"""

import math
import random
from itertools import combinations
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from agents.base import BaseAgent
from agents.network_model import city_cells, get_scenario, scenario_state, scenario_topology
from api.data_sources import TOWERS
from agents.quantum_engine import CostFunction, solve
from agents.quantum_planning import CompareRow, QuantumPlan, best_indexes

METHOD = (
    "Interference-aware channel assignment (full band or sub-band per cell), greedy + local "
    "search, proportional-fair objective (deterministic, no AI)"
)
SECTOR_NAMES = ("A", "B", "C")
MAX_SUBBANDS = 4
SPECTRAL_EFFICIENCY_CAP = 5.5  # bit/s/Hz, roughly the top practical modulation
IMPLEMENTATION_FACTOR = 0.75   # share of Shannon capacity reached in practice
RESTARTS = 6
BAND_START_MHZ = 3400.0


class CellPlan(BaseModel):
    id: str
    kind: Literal["macro", "small"]
    tower_id: str | None
    site_name: str | None
    sector: str | None
    azimuth_deg: float | None
    x: float
    y: float
    demand_mbps: float
    channel: str
    channel_mhz: list[float]
    sinr_db: float
    capacity_mbps: float
    reuse1_sinr_db: float
    reuse1_capacity_mbps: float
    reuse3_sinr_db: float
    reuse3_capacity_mbps: float


class ChannelOption(BaseModel):
    subbands: int
    subband_width_mhz: float
    full_band_cells: int
    total_capacity_mbps: float
    min_cell_capacity_mbps: float
    mean_sinr_db: float
    demand_served: float = Field(description="Share of cell demand the capacity can carry.")
    objective: float


class InterferencePair(BaseModel):
    victim: str
    source: str
    interference_to_signal_db: float
    overlap: float = Field(ge=0, le=1, description="Share of the victim's channel the source overlaps.")


class PlanTotals(BaseModel):
    label: str
    total_capacity_mbps: float
    min_cell_capacity_mbps: float
    mean_sinr_db: float
    demand_served: float


class SpectrumResult(BaseModel):
    method: str = METHOD
    scenario: str = "current"
    location: str
    location_name: str
    site_working: bool
    kpis: dict[str, float] = Field(description="The KPI values of the location used in this plan.")
    failed_towers: list[str] = Field(default_factory=list)
    jammer: dict | None = None
    band: str
    total_bandwidth_mhz: float
    subbands: int
    subband_width_mhz: float
    cells: list[CellPlan]
    options: list[ChannelOption]
    plans: list[PlanTotals]
    strongest_interference: list[InterferencePair]
    area_km: list[float]
    summary: str
    quantum: QuantumPlan | None = None


def _gain_db(angle_off_boresight: float, beamwidth: float, front_to_back: float) -> float:
    angle = (angle_off_boresight + 180) % 360 - 180
    return -min(12 * (angle / beamwidth) ** 2, front_to_back)


def _bearing(from_xy, to_xy) -> float:
    dx, dy = to_xy[0] - from_xy[0], to_xy[1] - from_xy[1]
    return math.degrees(math.atan2(dx, dy)) % 360  # clockwise from north


def build_cells(city: dict) -> list[dict]:
    macro, small = city["spectrum"]["macro"], city["spectrum"]["small_cell"]
    cells = []
    for site in city["sites"]:
        azimuths = site["sector_azimuths"]
        for index, azimuth in enumerate(azimuths):
            radians = math.radians(azimuth)
            reach = macro["service_distance_km"]
            cells.append({
                "id": f"{site['name']} {SECTOR_NAMES[index]}",
                "kind": "macro",
                "tower_id": site["id"],
                "site_name": site["name"],
                "sector": SECTOR_NAMES[index],
                "sector_index": index,
                "azimuth": azimuth,
                "site": (site["x"], site["y"]),
                "service": (site["x"] + reach * math.sin(radians), site["y"] + reach * math.cos(radians)),
                "demand": site["traffic"] / len(azimuths),
                "radio": macro,
                "offset_db": site["signal_offset_db"],
            })
    for index, cell in enumerate(city["small_cells"]):
        reach = small["service_distance_km"]
        cells.append({
            "id": f"Small cell {index + 1}",
            "kind": "small",
            "tower_id": None,
            "site_name": None,
            "sector": None,
            "sector_index": index,
            "azimuth": None,
            "site": (cell["x"], cell["y"]),
            "service": (cell["x"] + reach, cell["y"]),
            "demand": float(cell["demand_mbps"]),
            "radio": small,
            "offset_db": 0.0,
        })
    return cells


def received_power_mw(city: dict, cells: list[dict]) -> np.ndarray:
    """power[i, j]: power (mW) from cell j at cell i's service point."""
    spectrum = city["spectrum"]
    n = len(cells)
    power = np.zeros((n, n))
    for i, target in enumerate(cells):
        for j, source in enumerate(cells):
            radio = source["radio"]
            distance = max(math.dist(source["site"], target["service"]), 0.02)
            gain = radio["antenna_gain_dbi"]
            if source["azimuth"] is not None:
                off_axis = _bearing(source["site"], target["service"]) - source["azimuth"]
                gain += _gain_db(off_axis, radio["sector_beamwidth_deg"], radio["front_to_back_db"])
            loss = spectrum["reference_loss_db"] + 10 * spectrum["path_loss_exponent"] * math.log10(distance)
            power[i, j] = 10 ** ((radio["tx_power_dbm"] + source["offset_db"] + gain - loss) / 10)
    return power


def channel_blocks(bandwidth: float, subbands: int) -> list[tuple[str, float, float]]:
    """The full band, plus `subbands` equal sub-bands when subbands > 1."""
    blocks = [("Full band", 0.0, bandwidth)]
    if subbands > 1:
        width = bandwidth / subbands
        blocks += [(f"Sub-band {index + 1}", index * width, (index + 1) * width) for index in range(subbands)]
    return blocks


def _overlap_matrix(blocks) -> np.ndarray:
    size = len(blocks)
    overlap = np.zeros((size, size))
    for a, (_, start_a, end_a) in enumerate(blocks):
        for b, (_, start_b, end_b) in enumerate(blocks):
            overlap[a, b] = max(0.0, min(end_a, end_b) - max(start_a, start_b))
    return overlap


def jammer_power_mw(city: dict, cells: list[dict]) -> np.ndarray:
    """Power (mW) an external interferer puts at each cell's service point (omni antenna)."""
    jammer = city["jammer"]
    if not jammer:
        return np.zeros(len(cells))
    spectrum = city["spectrum"]
    values = []
    for cell in cells:
        distance = max(math.dist((jammer["x"], jammer["y"]), cell["service"]), 0.02)
        loss = spectrum["reference_loss_db"] + 10 * spectrum["path_loss_exponent"] * math.log10(distance)
        values.append(10 ** ((jammer["power_dbm"] - loss) / 10))
    return np.array(values)


def _jam_share(blocks, jammer) -> np.ndarray:
    """For each channel block, the share of the jammer's power that falls inside it."""
    if not jammer:
        return np.zeros(len(blocks))
    width = jammer["end_mhz"] - jammer["start_mhz"]
    return np.array([
        max(0.0, min(end, jammer["end_mhz"]) - max(start, jammer["start_mhz"])) / width
        for _, start, end in blocks
    ])


class _Evaluator:
    def __init__(self, power, blocks, noise_figure_db, demand, jam=None, jammer=None):
        self.power = power
        self.widths = np.array([end - start for _, start, end in blocks])
        self.overlap = _overlap_matrix(blocks)
        self.jam = np.zeros(len(demand)) if jam is None else jam
        self.jam_share = _jam_share(blocks, jammer)
        self.noise_density = 10 ** ((-174 + 60 + noise_figure_db) / 10)  # mW per MHz
        self.demand = demand
        self.weights = demand / demand.sum()
        self.signal = np.diag(power)

    def __call__(self, assignment) -> dict:
        assignment = np.asarray(assignment)
        width = self.widths[assignment]
        # Interference j -> i: j's power times the share of j's channel inside i's channel.
        shared = self.overlap[assignment][:, assignment] / width[None, :]
        np.fill_diagonal(shared, 0.0)
        interference = (self.power * shared).sum(axis=1) + self.jam * self.jam_share[assignment]
        sinr = self.signal / (self.noise_density * width + interference)
        efficiency = np.minimum(np.log2(1 + sinr) * IMPLEMENTATION_FACTOR, SPECTRAL_EFFICIENCY_CAP)
        capacity = width * efficiency
        return {
            "sinr_db": 10 * np.log10(sinr),
            "capacity": capacity,
            "objective": float(np.sum(self.weights * np.log(np.maximum(capacity, 1e-6)))),
            "served": float(np.minimum(capacity, self.demand).sum() / self.demand.sum()),
        }


def assign_channels(evaluate: _Evaluator, block_count: int, seed: int = 11):
    n = len(evaluate.demand)
    if block_count == 1:
        assignment = [0] * n
        return assignment, evaluate(assignment)
    generator = random.Random(seed)
    best_assignment, best_result = None, None
    for restart in range(RESTARTS):
        assignment = [0] * n  # start from reuse-1, then improve
        if restart:
            assignment = [generator.randrange(block_count) for _ in range(n)]
        result = evaluate(assignment)
        improved = True
        while improved:
            improved = False
            for cell in range(n):
                for block in range(block_count):
                    if block == assignment[cell]:
                        continue
                    trial = assignment.copy()
                    trial[cell] = block
                    trial_result = evaluate(trial)
                    if trial_result["objective"] > result["objective"] + 1e-9:
                        assignment, result, improved = trial, trial_result, True
        if best_result is None or result["objective"] > best_result["objective"]:
            best_assignment, best_result = assignment, result
    return best_assignment, best_result


def _totals(label, result) -> PlanTotals:
    return PlanTotals(
        label=label,
        total_capacity_mbps=round(float(result["capacity"].sum()), 1),
        min_cell_capacity_mbps=round(float(result["capacity"].min()), 1),
        mean_sinr_db=round(float(result["sinr_db"].mean()), 2),
        demand_served=round(result["served"], 4),
    )


def plan_spectrum(
    total_bandwidth_mhz: float | None = None,
    subbands: int | None = None,
    state: dict | None = None,
    scenario_id: str | None = None,
    quantum: bool = False,
    location: str | None = None,
) -> SpectrumResult:
    scenario = get_scenario(scenario_id)
    location = location or scenario["focus"]
    if location not in TOWERS:
        raise ValueError(f"Unknown location {location!r}.")
    topology = scenario_topology(scenario)
    spectrum = topology["spectrum"]
    bandwidth = float(total_bandwidth_mhz or spectrum["total_bandwidth_mhz"])
    state = state or scenario_state(scenario)
    city = city_cells(topology, state, location)
    cells = build_cells(city)
    power = received_power_mw(city, cells)
    demand = np.array([cell["demand"] for cell in cells])
    noise_figure = spectrum["noise_figure_db"]
    jammer = city["jammer"]
    jam = jammer_power_mw(city, cells)
    evaluator = lambda blocks: _Evaluator(power, blocks, noise_figure, demand, jam, jammer)  # noqa: E731

    options, plans_by_count = [], {}
    for count in ([subbands] if subbands else range(1, MAX_SUBBANDS + 1)):
        blocks = channel_blocks(bandwidth, count)
        evaluate = evaluator(blocks)
        assignment, result = assign_channels(evaluate, len(blocks))
        plans_by_count[count] = (blocks, assignment, result)
        options.append(ChannelOption(
            subbands=count,
            subband_width_mhz=round(bandwidth / count, 2),
            full_band_cells=sum(block == 0 for block in assignment),
            total_capacity_mbps=round(float(result["capacity"].sum()), 1),
            min_cell_capacity_mbps=round(float(result["capacity"].min()), 1),
            mean_sinr_db=round(float(result["sinr_db"].mean()), 2),
            demand_served=round(result["served"], 4),
            objective=round(result["objective"], 4),
        ))
    best = subbands or max(options, key=lambda option: option.objective).subbands
    blocks, assignment, result = plans_by_count[best]

    reuse1 = evaluator(channel_blocks(bandwidth, 1))([0] * len(cells))
    reuse3_blocks = channel_blocks(bandwidth, 3)
    reuse3 = evaluator(reuse3_blocks)(
        [1 + cell["sector_index"] % 3 for cell in cells]
    )

    cell_plans = []
    for index, cell in enumerate(cells):
        name, start, end = blocks[assignment[index]]
        cell_plans.append(CellPlan(
            id=cell["id"],
            kind=cell["kind"],
            tower_id=cell["tower_id"],
            site_name=cell["site_name"],
            sector=cell["sector"],
            azimuth_deg=cell["azimuth"],
            x=cell["site"][0],
            y=cell["site"][1],
            demand_mbps=round(cell["demand"], 2),
            channel=name,
            channel_mhz=[round(BAND_START_MHZ + start, 2), round(BAND_START_MHZ + end, 2)],
            sinr_db=round(float(result["sinr_db"][index]), 2),
            capacity_mbps=round(float(result["capacity"][index]), 1),
            reuse1_sinr_db=round(float(reuse1["sinr_db"][index]), 2),
            reuse1_capacity_mbps=round(float(reuse1["capacity"][index]), 1),
            reuse3_sinr_db=round(float(reuse3["sinr_db"][index]), 2),
            reuse3_capacity_mbps=round(float(reuse3["capacity"][index]), 1),
        ))

    # Strongest interferers if every cell shared the full band (what the plan avoids).
    signal = np.diag(power)
    pairs = sorted(
        (
            (power[i, j] / signal[i], i, j)
            for i, j in ((i, j) for i in range(len(cells)) for j in range(len(cells)) if i != j)
        ),
        reverse=True,
    )[:6]
    overlap = _overlap_matrix(blocks)
    strongest = [
        InterferencePair(
            victim=cells[i]["id"],
            source=cells[j]["id"],
            interference_to_signal_db=round(10 * math.log10(ratio), 1),
            overlap=round(
                overlap[assignment[i], assignment[j]] / (blocks[assignment[i]][2] - blocks[assignment[i]][1]), 3,
            ),
        )
        for ratio, i, j in pairs
    ]

    plans = [
        _totals("Reuse-1 (every cell on the full band)", reuse1),
        _totals("Reuse-3 (three fixed sub-bands)", reuse3),
        _totals(
            "Optimised plan" + (f" ({best} sub-bands + full band)" if best > 1 else " (full band)"),
            result,
        ),
    ]
    reuse_1, reuse_3, optimised = plans
    moved = [plan.id for plan in cell_plans if plan.channel != "Full band"]
    summary = (
        f"{TOWERS[location]['name']}: worst cell {reuse_1.min_cell_capacity_mbps:.0f} → {optimised.min_cell_capacity_mbps:.0f} Mbps and "
        f"demand served {reuse_1.demand_served:.0%} → {optimised.demand_served:.0%} versus reuse-1; "
        f"total capacity {optimised.total_capacity_mbps:.0f} Mbps (reuse-1 {reuse_1.total_capacity_mbps:.0f}, "
        f"reuse-3 {reuse_3.total_capacity_mbps:.0f}). "
        + (
            f"{len(moved)} of {len(cell_plans)} cells move to sub-bands of {bandwidth / best:.4g} MHz."
            if moved else "Every cell keeps the full band."
        )
    )
    quantum_plan = None
    if quantum:
        quantum_plan = _quantum_spectrum(cells, power, demand, bandwidth, evaluator, result, reuse1, reuse3,
                                         best, seed=len(cells) + len(scenario["id"]))
    return SpectrumResult(
        scenario=scenario["id"],
        location=location,
        location_name=TOWERS[location]["name"],
        site_working=location not in topology["failed_towers"],
        kpis={key: state[location][key] for key in ("Download", "Signal", "Congestion")},
        failed_towers=topology["failed_towers"],
        jammer=jammer,
        quantum=quantum_plan,
        band=spectrum["band"],
        total_bandwidth_mhz=bandwidth,
        subbands=best,
        subband_width_mhz=round(bandwidth / best, 2),
        cells=cell_plans,
        options=options,
        plans=plans,
        strongest_interference=strongest,
        area_km=city["area_km"],
        summary=summary,
    )


# ---------- quantum answer: full band or own sub-band, per cell ----------
QUANTUM_SUBBANDS = 3
QUANTUM_MAX_CELLS = 18


def designated_subbands(cells: list[dict], evaluate: "_Evaluator | None" = None) -> list[int]:
    """Reuse-3 pattern: macro sectors by direction, small cells spread over the three sub-bands.
    Of the 3 rotations of the pattern, keep the one whose all-sub-band plan scores best
    (this moves the jammed sub-band away from the cells that suffer most from it)."""
    options = [[(cell["sector_index"] + shift) % QUANTUM_SUBBANDS for cell in cells] for shift in range(QUANTUM_SUBBANDS)]
    if evaluate is None:
        return options[0]
    return max(options, key=lambda pattern: evaluate([1 + d for d in pattern])["objective"])


def binary_objectives(evaluate: "_Evaluator", designated: list[int], chunk: int = 1 << 15) -> np.ndarray:
    """Proportional-fair objective of every full/sub-band choice (bit i = cell i on its own sub-band),
    computed with the same formulas as _Evaluator, for all 2^n choices at once."""
    n = len(designated)
    blocks_full, sub = 0, [1 + d for d in designated]
    widths = evaluate.widths
    w_full, w_sub = widths[blocks_full], widths[sub]
    interference_power = evaluate.power.copy()
    np.fill_diagonal(interference_power, 0.0)
    same = (np.array(designated)[:, None] == np.array(designated)[None, :]).astype(float)
    full_share = evaluate.overlap[sub][:, [blocks_full]][:, 0] / widths[blocks_full]  # sub-band victim, full-band source
    jam_full = evaluate.jam * evaluate.jam_share[blocks_full]
    jam_sub = evaluate.jam * evaluate.jam_share[sub]
    row_total = interference_power.sum(axis=1)
    out = np.empty(2 ** n)
    for start in range(0, 2 ** n, chunk):
        states = np.arange(start, min(start + chunk, 2 ** n))
        x = ((states[:, None] >> np.arange(n)) & 1).astype(float)
        # victim on full band: every source counts fully; victim on its sub-band: full-band sources count
        # by the share of their power inside it, sub-band sources only if they use the same sub-band.
        on_sub = (1 - x) @ (interference_power * full_share[:, None]).T + x @ (interference_power * same).T
        interference = (1 - x) * row_total + x * on_sub
        width = (1 - x) * w_full + x * w_sub
        jam = (1 - x) * jam_full + x * jam_sub
        sinr = evaluate.signal / (evaluate.noise_density * width + interference + jam)
        efficiency = np.minimum(np.log2(1 + sinr) * IMPLEMENTATION_FACTOR, SPECTRAL_EFFICIENCY_CAP)
        out[states] = (np.log(np.maximum(width * efficiency, 1e-6)) * evaluate.weights).sum(axis=1)
    return out


def _quantum_spectrum(cells, power, demand, bandwidth, evaluator, classical, reuse1, reuse3, classical_n, seed=0):
    n = len(cells)
    if n == 0 or n > QUANTUM_MAX_CELLS:
        return None
    blocks = channel_blocks(bandwidth, QUANTUM_SUBBANDS)
    evaluate = evaluator(blocks)
    designated = designated_subbands(cells, evaluate)
    objectives = binary_objectives(evaluate, designated)
    labels = [cell["id"] for cell in cells]
    chosen, report = solve(
        CostFunction(-objectives, labels),
        f"Full band or own sub-band for {n} cells ({n} qubits)", seed,
    )
    assignment = [1 + designated[i] if i in chosen else 0 for i in range(n)]
    quantum = evaluate(assignment)
    best_state = int(np.argmax(objectives))
    best = evaluate([1 + designated[i] if best_state >> i & 1 else 0 for i in range(n)])
    plans = [reuse1, reuse3, classical, quantum, best]
    columns = [
        "Reuse-1 (all full band)",
        "Reuse-3 (fixed sub-bands)",
        f"Classical search (any channel, {classical_n} sub-band{'s' if classical_n != 1 else ''})",
        "Quantum BF-DCQO (full or own sub-band)",
        "Best possible with the same choice",
    ]

    def row(metric, values, fmt, lower=False, hint=""):
        return CompareRow(metric=metric, values=[fmt.format(value) for value in values],
                          best=best_indexes([round(value, 6) for value in values[:4]], lower), hint=hint)

    rows = [
        row("Fairness score (higher is better)", [plan["objective"] for plan in plans], "{:.3f}",
            hint="Demand-weighted sum of log(capacity): more capacity without starving any cell."),
        row("Total capacity (Mbps)", [float(plan["capacity"].sum()) for plan in plans], "{:.0f}"),
        row("Worst cell (Mbps)", [float(plan["capacity"].min()) for plan in plans], "{:.0f}",
            hint="Capacity of the weakest cell."),
        row("Demand served", [plan["served"] for plan in plans], "{:.1%}"),
    ]
    moved = [cells[i]["id"] for i in chosen]
    width = bandwidth / QUANTUM_SUBBANDS
    decisions = (
        [f"{cell} → sub-band {designated[labels.index(cell)] + 1} ({width:.4g} MHz)" for cell in moved]
        + ([f"{n - len(moved)} other cells keep the full band ({bandwidth:g} MHz)"] if len(moved) < n else [])
    )
    q_obj, c_obj, b_obj = quantum["objective"], classical["objective"], best["objective"]
    verdict = (
        f"The quantum plan scores {q_obj:.3f}"
        + (" — the best possible for full/own-sub-band choices (all " f"{2 ** n:,} were checked)."
           if q_obj >= b_obj - 1e-9 else f"; the best possible for this choice is {b_obj:.3f}.")
        + f" The classical search scores {c_obj:.3f}"
        + (": quantum is better here." if q_obj > c_obj + 1e-9 else
           ": the classical search can pick any channel per cell, which is a wider choice than full-or-own-sub-band.")
    )
    return QuantumPlan(
        tool="spectrum",
        question="Which cells should move from the full band to their own sub-band?",
        formulation=(
            f"One qubit per cell ({n} qubits, {2 ** n:,} possible plans): 0 = full {bandwidth:g} MHz band, "
            f"1 = its own sub-band from a reuse-3 pattern ({width:.4g} MHz). Cost = minus the fairness score, computed "
            "exactly from signal, interference, noise and channel width for every plan."
        ),
        qubits=n,
        decisions=decisions,
        columns=columns,
        rows=rows,
        verdict=verdict,
        report=report,
    )


class SpectrumInput(BaseModel):
    total_bandwidth_mhz: float | None = Field(default=None, ge=10, le=400)
    subbands: int | None = Field(default=None, ge=1, le=MAX_SUBBANDS)
    location: str | None = Field(default=None, description="Location id, for example tokyo.")


class SpectrumAgent(BaseAgent):
    name = "SpectrumAgent"
    role = (
        "For one location, assigns each macro or small cell the full band or a sub-band to limit co-channel "
        "interference while maximising proportional-fair capacity. Deterministic."
    )
    input_model = SpectrumInput
    output_model = SpectrumResult

    async def process(self, payload: SpectrumInput) -> SpectrumResult:
        return plan_spectrum(payload.total_bandwidth_mhz, payload.subbands, quantum=False, location=payload.location)
