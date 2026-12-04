"""Remediation actions and the plan-scoring model shared by the AI and quantum solvers.

For one incident, the decision is which remediation actions to apply in the
next maintenance window. That is a binary choice per action (apply / don't),
scored as a QUBO (quadratic unconstrained binary optimisation):

    score(x) = sum_i (benefit_i - cost_i) x_i
             - sum_{i<j} (overlap_ij + conflict_ij + COORDINATION) x_i x_j

* benefit_i: how much action i helps the KPIs this incident breaches (or is
  predicted to breach), weighted by how badly each KPI is breached.
* cost_i: effort and risk of the change.
* overlap_ij: two actions fixing the same KPI do not add up fully.
* conflict_ij: pairs that must not run in the same window.
* COORDINATION: every extra simultaneous change makes the window harder.

The same function is solved three ways: by the AI optimizer (language model
picks actions), by BF-DCQO on a simulated quantum computer (QAOA as a
baseline), and exactly by
checking every combination (the reference used to grade both).
"""

from dataclasses import dataclass
from itertools import combinations

import numpy as np
from pydantic import BaseModel

from agents.detection_agent import DetectionOutput

BENEFIT_SCALE = 10.0
OVERLAP_SHARE = 0.5
COORDINATION = 0.6
ADDRESSED_EFFECT = 0.5  # combined effect on a KPI needed to count it as addressed

KPI_LABELS = {
    "RSRQ": "signal quality (RSRQ)",
    "SINR": "interference (SINR)",
    "Latency": "latency",
    "PacketLoss": "packet loss",
    "Throughput": "throughput",
    "CQI": "channel quality (CQI)",
    "Congestion": "congestion",
}


@dataclass(frozen=True)
class Action:
    id: str
    title: str
    description: str
    owner_role: str
    cost: float
    risk: str  # low | medium | high
    effects: dict  # KPI -> effect strength 0..1


ACTIONS: tuple[Action, ...] = (
    Action("tilt", "Adjust antenna tilt", "Change the electrical down-tilt of the affected sectors to reduce overshoot and improve signal quality.", "rf_engineer", 1.5, "medium", {"RSRQ": 0.6, "SINR": 0.5, "CQI": 0.3}),
    Action("power", "Reduce neighbour transmit power", "Lower the transmit power of the strongest interfering neighbour sectors.", "rf_engineer", 1.5, "medium", {"SINR": 0.7, "RSRQ": 0.4, "CQI": 0.4}),
    Action("subband", "Move to a cleaner sub-band", "Re-plan the cell onto a less interfered part of the spectrum (see Network planning > Spectrum).", "rf_engineer", 2.5, "medium", {"SINR": 0.8, "CQI": 0.6, "Throughput": 0.3}),
    Action("loadbalance", "Load-balance to neighbours", "Hand over some users to neighbouring cells by adjusting handover offsets.", "capacity_engineer", 1.5, "low", {"Congestion": 0.7, "Throughput": 0.4, "Latency": 0.3}),
    Action("reroute", "Reroute backhaul traffic", "Move traffic from the congested backhaul link onto spare links (see Network planning > Routing).", "transport_engineer", 1.5, "medium", {"Latency": 0.7, "PacketLoss": 0.6}),
    Action("qos", "Apply QoS traffic shaping", "Rate-limit low-priority traffic so voice and critical data keep their quality.", "noc_engineer", 0.8, "low", {"Congestion": 0.4, "Latency": 0.4, "PacketLoss": 0.3}),
    Action("carrier", "Activate an extra carrier", "Switch on an additional carrier or carrier aggregation to add capacity.", "capacity_engineer", 3.0, "medium", {"Throughput": 0.8, "Congestion": 0.6}),
    Action("smallcell", "Activate standby small cell", "Bring a standby small cell or mobile cell (COW) online near the hotspot (see Network planning > Placement).", "field_engineer", 4.0, "high", {"Throughput": 0.6, "Congestion": 0.5, "RSRQ": 0.3}),
)
ACTION_IDS = [action.id for action in ACTIONS]
ACTION_BY_ID = {action.id: action for action in ACTIONS}
# Pairs that must not be changed in the same maintenance window.
CONFLICTS = {
    frozenset(("subband", "carrier")): 6.0,  # both re-plan the spectrum
    frozenset(("tilt", "smallcell")): 2.0,  # both reshape coverage of the same area
}


class ActionRef(BaseModel):
    id: str
    title: str
    description: str
    owner_role: str
    risk: str
    helps: list[str]


class PlanScore(BaseModel):
    score: float
    pct_of_best: float
    kpis_addressed: list[str]
    kpis_unaddressed: list[str]
    conflicts: list[str]


class Problem(BaseModel):
    """The QUBO for one incident."""
    weights: dict[str, float]  # KPI -> severity weight
    linear: list[float]  # benefit - cost per action, in ACTIONS order
    quadratic: list[list[float]]  # symmetric pair penalties (upper triangle used)
    best_score: float
    best_actions: list[str]


def kpi_weights(detection: DetectionOutput) -> dict[str, float]:
    weights = {item.metric: item.severity_weight for item in detection.breaches}
    for item in detection.predicted:
        weights.setdefault(item.metric, round(0.3 * item.probability, 3))
    return weights


def build_problem(detection: DetectionOutput) -> Problem:
    weights = kpi_weights(detection)
    n = len(ACTIONS)
    linear = []
    for action in ACTIONS:
        benefit = BENEFIT_SCALE * sum(action.effects.get(k, 0) * w for k, w in weights.items())
        linear.append(round(benefit - action.cost, 4))
    quadratic = [[0.0] * n for _ in range(n)]
    for i, j in combinations(range(n), 2):
        a, b = ACTIONS[i], ACTIONS[j]
        overlap = BENEFIT_SCALE * OVERLAP_SHARE * sum(
            min(a.effects.get(k, 0), b.effects.get(k, 0)) * w for k, w in weights.items()
        )
        penalty = overlap + CONFLICTS.get(frozenset((a.id, b.id)), 0.0) + COORDINATION
        quadratic[i][j] = quadratic[j][i] = round(penalty, 4)
    problem = Problem(weights=weights, linear=linear, quadratic=quadratic, best_score=0.0, best_actions=[])
    scores = all_scores(problem)
    best = int(np.argmax(scores))
    return problem.model_copy(update={
        "best_score": round(float(scores[best]), 4),
        "best_actions": bits_to_ids(best),
    })


def bits_to_ids(state: int) -> list[str]:
    return [ACTIONS[i].id for i in range(len(ACTIONS)) if state >> i & 1]


def ids_to_bits(ids: list[str]) -> int:
    return sum(1 << ACTION_IDS.index(item) for item in set(ids))


def all_scores(problem: Problem) -> np.ndarray:
    """Score of every one of the 2^n action combinations (index bit i = action i)."""
    n = len(problem.linear)
    states = np.arange(2 ** n)
    bits = ((states[:, None] >> np.arange(n)) & 1).astype(float)
    linear = bits @ np.array(problem.linear)
    quad = np.triu(np.array(problem.quadratic), 1)
    pairs = np.einsum("si,ij,sj->s", bits, quad, bits)
    return linear - pairs


def score_plan(problem: Problem, ids: list[str]) -> PlanScore:
    chosen = [ACTION_BY_ID[item] for item in ids]
    x = np.array([1.0 if action.id in ids else 0.0 for action in ACTIONS])
    quad = np.triu(np.array(problem.quadratic), 1)
    score = float(x @ np.array(problem.linear) - x @ quad @ x)
    addressed, unaddressed = [], []
    for kpi in problem.weights:
        effect = sum(action.effects.get(kpi, 0) for action in chosen)
        (addressed if effect >= ADDRESSED_EFFECT else unaddressed).append(KPI_LABELS.get(kpi, kpi))
    conflicts = [
        f"{ACTION_BY_ID[a].title} + {ACTION_BY_ID[b].title}"
        for a, b in combinations(ids, 2)
        if frozenset((a, b)) in CONFLICTS
    ]
    best = problem.best_score
    pct = 100.0 if best <= 0 and score >= best else (100 * score / best if best > 0 else 0.0)
    return PlanScore(
        score=round(score, 2),
        pct_of_best=round(max(0.0, pct), 1),
        kpis_addressed=addressed,
        kpis_unaddressed=unaddressed,
        conflicts=conflicts,
    )


def greedy_plan(problem: Problem) -> list[str]:
    """Add the action with the largest score gain until no action helps."""
    chosen: list[str] = []
    current = 0.0
    while True:
        best_gain, best_id = 0.0, None
        for action in ACTIONS:
            if action.id in chosen:
                continue
            gain = score_plan(problem, [*chosen, action.id]).score - current
            if gain > best_gain + 1e-9:
                best_gain, best_id = gain, action.id
        if best_id is None:
            return chosen
        chosen.append(best_id)
        current += best_gain


def action_refs(ids: list[str]) -> list[ActionRef]:
    refs = []
    for item in ACTION_IDS:  # stable order
        if item in ids:
            action = ACTION_BY_ID[item]
            refs.append(ActionRef(
                id=action.id,
                title=action.title,
                description=action.description,
                owner_role=action.owner_role,
                risk=action.risk,
                helps=[KPI_LABELS.get(k, k) for k in action.effects],
            ))
    return refs


def catalog_for_prompt() -> list[dict]:
    return [
        {
            "id": action.id,
            "title": action.title,
            "helps": action.effects,
            "cost": action.cost,
            "risk": action.risk,
        }
        for action in ACTIONS
    ]
