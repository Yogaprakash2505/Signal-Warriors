"""Generate the KPI files for the planning scenarios in data/scenarios.

Each scenario starts from the last 2 hours (8 rows) of every tower's own CSV
and applies the changes listed in data/scenarios/scenarios.json: failed
towers carry no traffic, traffic multipliers scale Throughput, and
kpi_changes set the listed KPIs (with small row-to-row variation).
Run: python -m scripts.make_scenarios
"""

import json

import numpy as np
import pandas as pd

from api.data_sources import DATA_DIR, TOWERS

SCENARIO_DIR = DATA_DIR / "scenarios"
ROWS = 8
COLUMNS = ["timestamp", "tower_id", "RSRP", "RSRQ", "SINR", "Latency", "PacketLoss", "Throughput", "CQI", "Congestion"]


def build(scenario: dict, rng) -> pd.DataFrame:
    frames = []
    failed = set(scenario.get("failed_towers", []))
    for tower_id, tower in TOWERS.items():
        frame = pd.read_csv(tower["file"]).tail(ROWS).copy()
        frame.insert(1, "tower_id", tower_id)
        if tower_id in failed:
            frame[["Throughput", "Congestion", "CQI"]] = 0.0
            frame[["RSRP"]] = -140.0
            frame[["RSRQ"]] = -20.0
            frame[["SINR"]] = -10.0
            frame[["Latency"]] = 0.0
            frame[["PacketLoss"]] = 100.0
        else:
            frame["Throughput"] = frame["Throughput"] * scenario.get("traffic", {}).get(tower_id, 1.0)
            for kpi, value in scenario.get("kpi_changes", {}).get(tower_id, {}).items():
                frame[kpi] = value * (1 + rng.normal(0, 0.04, len(frame)))
        frames.append(frame)
    result = pd.concat(frames)[COLUMNS]
    numeric = COLUMNS[2:]
    result[numeric] = result[numeric].round(2)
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
