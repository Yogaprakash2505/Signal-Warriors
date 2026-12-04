"""Split the tower KPI CSVs into one capture file per 15-minute window.

Real networks report KPIs second by second. This demo has no live radio
feed, so each row of the tower CSVs (one row = one 15-minute window) is
expanded into 15 per-minute samples with small random variation. The
samples are centred so their average equals the original row exactly; the
agents work on that window average, so results match the source CSVs.

Run:  python -m scripts.make_batches [--windows 100]
Output: data/batches/kpi_YYYYMMDD_HHMM.csv (all four towers per file)
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from api.data_sources import DATA_DIR, TOWERS

BATCH_DIR = DATA_DIR / "batches"
SAMPLES_PER_WINDOW = 15  # one sample per minute
KPI_COLUMNS = ["RSRP", "RSRQ", "SINR", "Latency", "PacketLoss", "Throughput", "CQI", "Congestion"]
# Relative spread of the per-minute variation around the window average.
JITTER = {
    "RSRP": 2.0, "RSRQ": 1.0, "SINR": 1.5, "Latency": 8.0,
    "PacketLoss": 0.6, "Throughput": 10.0, "CQI": 0.8, "Congestion": 0.3,
}


def build_window(timestamp: pd.Timestamp, rows: dict[str, pd.Series], rng: np.random.Generator) -> pd.DataFrame:
    records = []
    for tower_id, row in rows.items():
        noise = {
            key: rng.normal(0, JITTER[key], SAMPLES_PER_WINDOW) for key in KPI_COLUMNS
        }
        for key in KPI_COLUMNS:
            noise[key] -= noise[key].mean()  # keep the window average equal to the source row
        for minute in range(SAMPLES_PER_WINDOW):
            sample = {"timestamp": (timestamp + pd.Timedelta(minutes=int(minute))).isoformat(), "tower_id": tower_id}
            for key in KPI_COLUMNS:
                sample[key] = round(float(row[key]) + float(noise[key][minute]), 4)
            records.append(sample)
    return pd.DataFrame(records)


def main(windows: int) -> None:
    frames = {tower_id: pd.read_csv(tower["file"]) for tower_id, tower in TOWERS.items()}
    available = min(len(frame) for frame in frames.values())
    windows = min(windows, available)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    for old in BATCH_DIR.glob("kpi_*.csv"):
        old.unlink()
    rng = np.random.default_rng(15)
    for index in range(windows):
        timestamp = pd.Timestamp(frames["tower-1"].iloc[index]["timestamp"])
        rows = {tower_id: frame.iloc[index] for tower_id, frame in frames.items()}
        batch = build_window(timestamp, rows, rng)
        name = f"kpi_{timestamp.strftime('%Y%m%d_%H%M')}.csv"
        batch.to_csv(BATCH_DIR / name, index=False)
    print(f"Wrote {windows} files to {BATCH_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=int, default=100)
    main(parser.parse_args().windows)
