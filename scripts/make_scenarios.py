"""Generate the KPI files for the planning scenarios in data/scenarios.

Each scenario starts from the last 2 hours (8 windows) of every location's KPI
file and applies the changes listed in data/scenarios/scenarios.json: failed
sites carry no traffic, traffic multipliers scale Download and Upload, and
kpi_changes set the listed KPIs (with small row-to-row variation).
Run: python -m scripts.make_scenarios
"""

import json

import numpy as np
import pandas as pd

from agents.kpi_catalog import KPI_KEYS
from api.data_sources import DATA_DIR, TOWERS

SCENARIO_DIR = DATA_DIR / "scenarios"
ROWS = 8
MAXIMUM = {"Congestion": 3.0, "Dropped": 100.0, "Video": 5.0}
OFF_AIR = {"Signal": -140.0, "Dropped": 100.0, "Video": 1.0}  # every other KPI is 0


def build(scenario: dict, rng) -> pd.DataFrame:
    frames = []
    failed = set(scenario.get("failed_towers", []))
    for tower_id, tower in TOWERS.items():
        frame = pd.read_csv(tower["file"]).tail(ROWS)[["timestamp", *KPI_KEYS]].copy()
        frame[KPI_KEYS] = frame[KPI_KEYS].astype(float)
        frame.insert(1, "tower_id", tower_id)
        if tower_id in failed:
            for key in KPI_KEYS:
                frame[key] = OFF_AIR.get(key, 0.0)
        else:
            frame[["Download", "Upload"]] *= scenario.get("traffic", {}).get(tower_id, 1.0)
            for kpi, value in scenario.get("kpi_changes", {}).get(tower_id, {}).items():
                frame[kpi] = np.minimum(value * (1 + rng.normal(0, 0.03, len(frame))), MAXIMUM.get(kpi, np.inf))
        frames.append(frame)
    result = pd.concat(frames)
    result[KPI_KEYS] = result[KPI_KEYS].round(2)
    return result


def main():
    config = json.loads((SCENARIO_DIR / "scenarios.json").read_text(encoding="utf-8"))
    for index, scenario in enumerate(config["scenarios"]):
        if not scenario.get("kpi_file"):
            continue
        frame = build(scenario, np.random.default_rng(100 + index))
        frame.to_csv(SCENARIO_DIR / scenario["kpi_file"], index=False)
        print(f"{scenario['kpi_file']}: {len(frame)} rows")


if __name__ == "__main__":
    main()
