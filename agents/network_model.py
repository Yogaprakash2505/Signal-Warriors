"""Shared synthetic network layout and current tower state.

The KPI CSVs contain no coordinates, links or demand data, so the routing,
placement and spectrum planners read a synthetic layout from
data/network_topology.json and combine it with each tower's recent KPIs.
"""

import json
import math
from functools import lru_cache
from pathlib import Path

import pandas as pd

from api.data_sources import DATA_DIR, TOWERS

TOPOLOGY_FILE = DATA_DIR / "network_topology.json"
RECENT_READINGS = 8  # two hours of 15-minute CSV rows


@lru_cache(maxsize=1)
def _load(path: str, modified: float) -> dict:
    with Path(path).open(encoding="utf-8") as file:
        topology = json.load(file)
    known = set(TOWERS)
    for tower in topology["towers"]:
        if tower["id"] not in known:
            raise ValueError(f"Topology tower {tower['id']} is not in the tower allowlist.")
    return topology


def load_topology() -> dict:
    """Return the layout, re-reading the file if it changed on disk."""
    return _load(str(TOPOLOGY_FILE), TOPOLOGY_FILE.stat().st_mtime)


def tower_layout() -> dict[str, dict]:
    topology = load_topology()
    return {
        tower["id"]: {**tower, "name": TOWERS[tower["id"]]["name"], "area": TOWERS[tower["id"]]["area"]}
        for tower in topology["towers"]
    }


def distance_km(a: dict, b: dict) -> float:
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def recent_tower_state(window: int = RECENT_READINGS) -> dict[str, dict[str, float]]:
    """Average of each tower's most recent CSV readings (its current state)."""
    state = {}
    for tower_id, tower in TOWERS.items():
        frame = pd.read_csv(tower["file"]).tail(window)
        means = frame.mean(numeric_only=True)
        state[tower_id] = {key: round(float(value), 3) for key, value in means.items()}
    return state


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
    """Average KPIs per tower for a scenario (its own KPI file, or the tower CSVs)."""
    frame = scenario_frame(scenario)
    if frame is None:
        return recent_tower_state()
    state = {}
    for tower_id, rows in frame.groupby("tower_id"):
        means = rows.mean(numeric_only=True)
        state[tower_id] = {key: round(float(value), 3) for key, value in means.items()}
    return state


def scenario_topology(scenario: dict) -> dict:
    """The layout with the scenario applied: failed towers and cut links removed
    from the backhaul graph, extra demand centres added, small-cell demand scaled."""
    topology = json.loads(json.dumps(load_topology()))  # deep copy
    failed = set(scenario.get("failed_towers", []))
    cut = {tuple(sorted(pair)) for pair in scenario.get("cut_links", [])}
    topology["links"] = [
        link for link in topology["links"]
        if link["from"] not in failed and link["to"] not in failed
        and tuple(sorted((link["from"], link["to"]))) not in cut
    ]
    topology["population_centres"] += scenario.get("extra_population", [])
    scale = scenario.get("extra_small_cell_demand", {})
    for cell in topology.get("small_cells", []):
        cell["demand_mbps"] = round(cell["demand_mbps"] * scale.get(cell["id"], 1.0), 2)
    topology["failed_towers"] = sorted(failed)
    topology["cut_links"] = [list(pair) for pair in sorted(cut)]
    topology["jammer"] = scenario.get("jammer")
    return topology
