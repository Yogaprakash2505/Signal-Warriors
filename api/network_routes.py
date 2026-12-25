"""Network planning endpoints: routing, tower placement and spectrum allocation.

Every planner accepts ?scenario=<id> (see /api/network/scenarios) and
?quantum=true to add the quantum answer (BF-DCQO on a simulated quantum
computer, QAOA baseline, exact grading). The quantum run takes a few seconds,
so it is only computed when asked for.
"""

from fastapi import APIRouter, HTTPException, Query

from agents.network_model import (
    get_scenario,
    scenario_frame,
    scenario_state,
    scenario_topology,
    scenarios,
    tower_layout,
)
from agents.placement_agent import plan_placement
from agents.routing_agent import plan_routing
from agents.spectrum_agent import MAX_SUBBANDS, plan_spectrum

router = APIRouter(prefix="/api/network")


def _scenario(scenario_id: str):
    try:
        return get_scenario(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/scenarios")
def network_scenarios():
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "story": item["story"],
            "kpi_file": item.get("kpi_file"),
            "focus": item["focus"],
            "failed_towers": item.get("failed_towers", []),
            "cut_links": item.get("cut_links", []),
            "jammer": item.get("jammer"),
            "extra_population": item.get("extra_population", {}),
        }
        for item in scenarios().values()
    ]


@router.get("/scenarios/{scenario_id}")
def network_scenario(scenario_id: str):
    scenario = _scenario(scenario_id)
    frame = scenario_frame(scenario)
    return {
        "id": scenario["id"],
        "name": scenario["name"],
        "story": scenario["story"],
        "kpi_file": scenario.get("kpi_file"),
        "rows": [] if frame is None else frame.to_dict(orient="records"),
        "averages": scenario_state(scenario),
    }


@router.get("/topology")
def network_topology(scenario: str = Query(default="current")):
    item = _scenario(scenario)
    topology = scenario_topology(item)
    state = scenario_state(item)
    return {
        "scenario": item["id"],
        "note": topology["note"],
        "core": topology["core"],
        "towers": [
            {**tower, "state": state[tower_id], "failed": tower_id in topology["failed_towers"]}
            for tower_id, tower in tower_layout().items()
        ],
        "links": topology["links"],
        "cut_links": topology["cut_links"],
        "jammer": topology.get("jammer"),
    }


@router.get("/routing")
def network_routing(
    traffic_scale: float = Query(default=1.0, ge=0.1, le=3.0),
    scenario: str = Query(default="current"),
    quantum: bool = Query(default=False),
):
    _scenario(scenario)
    return plan_routing(traffic_scale, scenario_id=scenario, quantum=quantum).model_dump(mode="json")


@router.get("/placement")
def network_placement(
    target_coverage: float | None = Query(default=None, ge=0.5, le=1.0),
    max_new_sites: int = Query(default=6, ge=0, le=16),
    failed: str = Query(default="", description="Comma-separated failed location ids for disaster mode."),
    radius_km: float | None = Query(default=None, ge=1.0, le=10.0),
    scenario: str = Query(default="current"),
    quantum: bool = Query(default=False),
):
    _scenario(scenario)
    failed_towers = [item.strip() for item in failed.split(",") if item.strip()]
    try:
        result = plan_placement(target_coverage, max_new_sites, failed_towers, radius_km,
                                scenario_id=scenario, quantum=quantum)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return result.model_dump(mode="json")


@router.get("/spectrum")
def network_spectrum(
    total_bandwidth_mhz: float | None = Query(default=None, ge=10, le=400),
    subbands: int | None = Query(default=None, ge=1, le=MAX_SUBBANDS),
    location: str | None = Query(default=None, description="Location id; default is the scenario's main location."),
    scenario: str = Query(default="current"),
    quantum: bool = Query(default=False),
):
    _scenario(scenario)
    try:
        result = plan_spectrum(total_bandwidth_mhz, subbands, scenario_id=scenario, quantum=quantum, location=location)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return result.model_dump(mode="json")
