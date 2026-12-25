"""Network layout and current state of the 8 locations, for the planning tools.

From the KPI files: each location's traffic (Download), Congestion, Signal,
Latency and DataUsed. Assumed, because the workbooks do not contain them:
links, city districts, neighbour sites and small cells
(data/network_topology.json). Link delays come from real city distances.
"""

import json
import math
from functools import lru_cache
from pathlib import Path

import pandas as pd

from agents.kpi_catalog import KPI_KEYS
from agents.kpi_model import public_limits
from api.data_sources import DATA_DIR, TOWERS

TOPOLOGY_FILE = DATA_DIR / "network_topology.json"
RECENT_READINGS = 8  # two hours of 15-minute windows
EARTH_RADIUS_KM = 6371


def distance_km(a: dict, b: dict) -> float:
    """Great-circle distance between two places with lat and lon."""
    lat1, lat2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlat, dlon = lat2 - lat1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


@lru_cache(maxsize=1)
def _load(path: str, modified: float) -> dict:
    with Path(path).open(encoding="utf-8") as file:
        topology = json.load(file)
    if {tower["id"] for tower in topology["towers"]} != set(TOWERS):
        raise ValueError("data/network_topology.json must describe exactly the monitored locations.")
    places = {place["id"]: place for place in [topology["core"], *topology["towers"]]}
    delay = topology["link_delay"]
    for link in topology["links"]:
        km = distance_km(places[link["from"]], places[link["to"]])
        link["distance_km"] = round(km)
        link["base_latency_ms"] = round(km * delay["route_factor"] / delay["km_per_ms"], 2)
    return topology


def load_topology() -> dict:
    """Return the layout, re-reading the file if it changed on disk."""
    return _load(str(TOPOLOGY_FILE), TOPOLOGY_FILE.stat().st_mtime)


def tower_layout() -> dict[str, dict]:
    by_id = {tower["id"]: tower for tower in load_topology()["towers"]}
    return {
        tower_id: {**by_id[tower_id], "name": tower["name"], "area": tower["area"]}
        for tower_id, tower in TOWERS.items()
    }


@lru_cache(maxsize=1)
def normal_values() -> dict[str, float]:
    """The learned normal value of each KPI over all locations."""
    return {item["key"]: item["normal"] for item in public_limits()}


def recent_tower_state(window: int = RECENT_READINGS) -> dict[str, dict[str, float]]:
    """Average of each location's most recent KPI windows (its current state)."""
    return {
        tower_id: {key: round(float(value), 3) for key, value in
                   pd.read_csv(tower["file"]).tail(window)[KPI_KEYS].mean().items()}
        for tower_id, tower in TOWERS.items()
    }


# ---------- planning scenarios (data/scenarios) ----------
SCENARIO_DIR = DATA_DIR / "scenarios"
SCENARIO_FILE = SCENARIO_DIR / "scenarios.json"


@lru_cache(maxsize=1)
def _load_scenarios(path: str, modified: float) -> dict:
    with Path(path).open(encoding="utf-8") as file:
        config = json.load(file)
    return {item["id"]: item for item in config["scenarios"]}


def scenarios() -> dict[str, dict]:
    return _load_scenarios(str(SCENARIO_FILE), SCENARIO_FILE.stat().st_mtime)


def get_scenario(scenario_id: str | None) -> dict:
    """Scenario by id (allowlisted). None or 'current' is the everyday network."""
    items = scenarios()
    scenario = items.get(scenario_id or "current")
    if scenario is None:
        raise ValueError(f"Unknown scenario {scenario_id!r}. Choose one of: {', '.join(items)}.")
    return scenario


def scenario_frame(scenario: dict) -> pd.DataFrame | None:
    if not scenario.get("kpi_file"):
        return None
    return pd.read_csv(SCENARIO_DIR / scenario["kpi_file"])


def scenario_state(scenario: dict) -> dict[str, dict[str, float]]:
    """Average KPIs per location for a scenario (its own KPI file, or the location CSVs)."""
    frame = scenario_frame(scenario)
    if frame is None:
        return recent_tower_state()
    return {
        tower_id: {key: round(float(value), 3) for key, value in rows[KPI_KEYS].mean().items()}
        for tower_id, rows in frame.groupby("tower_id")
    }


def scenario_topology(scenario: dict) -> dict:
    """The layout with the scenario applied: failed sites and cut links removed
    from the link graph, extra demand centres added."""
    topology = json.loads(json.dumps(load_topology()))  # deep copy
    failed = set(scenario.get("failed_towers", []))
    cut = {tuple(sorted(pair)) for pair in scenario.get("cut_links", [])}
    topology["links"] = [
        link for link in topology["links"]
        if link["from"] not in failed and link["to"] not in failed
        and tuple(sorted((link["from"], link["to"]))) not in cut
    ]
    extra = scenario.get("extra_population", {})
    for tower in topology["towers"]:
        tower["districts"] += extra.get(tower["id"], [])
    topology["failed_towers"] = sorted(failed)
    topology["cut_links"] = [list(pair) for pair in sorted(cut)]
    topology["jammer"] = scenario.get("jammer")
    topology["small_cell_scale"] = scenario.get("extra_small_cell_demand", {})
    return topology


def city_tiles(topology: dict, state: dict) -> dict:
    """All cities side by side for the placement planner, one square tile each.

    A site's reach follows its measured signal: weaker than normal means a
    smaller radius (log-distance path loss). A city's demand is weighted by
    the data its users consume.
    """
    planning = topology["placement"]
    size = planning["tile_km"]
    normal = normal_values()["Signal"]
    used = {tower["id"]: max(state[tower["id"]]["DataUsed"], 0) for tower in topology["towers"]}
    # A failed site reports no use, but its people are still there: count it as average.
    working = [value for value in used.values() if value > 0]
    average = sum(working) / len(working)
    sites, centres, tiles = {}, [], []
    for tower in topology["towers"]:
        tower_id, name = tower["id"], TOWERS[tower["id"]]["name"]
        left, bottom = tower["tile"][0] * size, tower["tile"][1] * size
        x, y = left + size / 2, bottom + size / 2
        signal = state[tower_id]["Signal"]
        failed = tower_id in topology["failed_towers"]
        shift = 0 if failed else signal - normal
        sites[tower_id] = {
            "name": name, "x": x, "y": y,
            "radius_km": round(planning["macro_radius_km"] * 10 ** (shift / (10 * planning["signal_exponent"])), 2),
        }
        tiles.append({"id": tower_id, "name": name, "x": left, "y": bottom, "size": size,
                      "signal_dbm": None if failed else round(signal, 1)})
        weight = (used[tower_id] or average) / average
        for district in tower["districts"]:
            centres.append({"name": f"{name} {district['name']}", "x": x + district["dx"], "y": y + district["dy"],
                            "weight": round(district["weight"] * weight, 4), "spread_km": district["spread_km"]})
    area = [max(tile["x"] for tile in tiles) + size, max(tile["y"] for tile in tiles) + size]
    return {"area_km": area, "planning": planning, "population_centres": centres, "sites": sites, "tiles": tiles}


def city_cells(topology: dict, state: dict, location: str) -> dict:
    """The radio cells of one city for the spectrum planner: the monitored site
    (its measured traffic and signal) plus assumed neighbour sites and small cells."""
    config, size = topology["city_cells"], topology["city_cells"]["area_km"]
    tower = next(item for item in topology["towers"] if item["id"] == location)
    failed = location in topology["failed_towers"]
    kpis, normal = state[location], normal_values()
    traffic = normal["Download"] if failed else kpis["Download"]
    # Busier cells push more users onto the small cells.
    busy = 1.0 if failed else kpis["Congestion"] / normal["Congestion"]
    busy *= topology["small_cell_scale"].get(location, 1.0)
    centre = size / 2
    sites = [] if failed else [{
        "id": location, "name": TOWERS[location]["name"], "x": centre, "y": centre, "traffic": traffic,
        "signal_offset_db": kpis["Signal"] - normal["Signal"], "sector_azimuths": tower["sector_azimuths"],
    }]
    sites += [{
        "id": item["id"], "name": item["name"], "x": centre + item["dx"], "y": centre + item["dy"],
        "traffic": traffic * config["neighbour_traffic_share"], "signal_offset_db": 0.0,
        "sector_azimuths": tower["sector_azimuths"],
    } for item in config["neighbours"]]
    small = [{"id": item["id"], "x": centre + item["dx"], "y": centre + item["dy"],
              "demand_mbps": round(item["traffic_share"] * traffic * busy, 2)} for item in config["small_cells"]]
    jammer = topology.get("jammer")
    if jammer and jammer["location"] == location:
        jammer = {**jammer, "x": centre + jammer["dx"], "y": centre + jammer["dy"]}
    else:
        jammer = None
    return {"area_km": [size, size], "sites": sites, "small_cells": small, "jammer": jammer,
            "spectrum": topology["spectrum"]}
