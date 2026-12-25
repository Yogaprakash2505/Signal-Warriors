"""Turn the city workbooks in Updated_KPI_Parameters into the CSVs the app reads.

Each workbook row is one measurement by one device in one city. The rows
are sorted by time and grouped 15 at a time; one group = one demo window. No
value is invented or smoothed. The originals are months apart, so the demo
plays them on a new 15-minute schedule and keeps the original time in measured_at.

Output
  data/locations/<id>.csv   one row per window (the average of 15 measurements)
  data/batches/kpi_*.csv    the last 100 windows, every measurement, all cities
  data/kpi_model.json       normal ranges learned from the EARLIER windows only,
                            so the 100 demo windows are new to the model

Uses only the standard library and pandas (no Excel package needed).
Run:  python -m scripts.import_kpi_workbooks
"""

import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from agents.kpi_catalog import CONTEXT_COLUMNS, KPI_KEYS, KPIS
from agents.kpi_model import train, write_model
from api.data_sources import DATA_DIR, TOWERS

SOURCE_DIR = DATA_DIR.parent / "Updated_KPI_Parameters"
LOCATION_DIR = DATA_DIR / "locations"
BATCH_DIR = DATA_DIR / "batches"
SAMPLES_PER_WINDOW = 15
DEMO_WINDOWS = 100
DEMO_START = datetime.fromisoformat("2026-12-03T00:00:00+05:30")
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
CONTEXT_SOURCE = {"network_type": "Network Type", "carrier": "Carrier", "band": "Band", "device": "Device Model"}
CONGESTION = {"Low": 1, "Medium": 2, "High": 3}


def _column(reference: str) -> int:
    number = 0
    for char in re.match(r"[A-Z]+", reference)[0]:
        number = number * 26 + ord(char) - 64
    return number - 1


def read_workbook(path: Path) -> pd.DataFrame:
    """The first sheet of an .xlsx file."""
    with zipfile.ZipFile(path) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            root = ET.fromstring(book.read("xl/sharedStrings.xml"))
            strings = ["".join(t.text or "" for t in item.iter(NS + "t")) for item in root]
        rows = []
        for row in ET.fromstring(book.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
            cells = {}
            for cell in row.iter(NS + "c"):
                value, kind = cell.find(NS + "v"), cell.get("t")
                if kind == "inlineStr":
                    cells[_column(cell.get("r"))] = "".join(t.text or "" for t in cell.iter(NS + "t"))
                elif value is not None:
                    cells[_column(cell.get("r"))] = (
                        strings[int(value.text)] if kind == "s" else value.text if kind == "str" else float(value.text))
            rows.append(cells)
    header = rows[0]
    return pd.DataFrame([[row.get(i) for i in header] for row in rows[1:]], columns=list(header.values()))


def clean(frame: pd.DataFrame, location: str) -> pd.DataFrame:
    if set(frame["Location"]) != {location}:
        raise ValueError(f"Expected only {location} rows, found {sorted(set(frame['Location']))}.")
    result = pd.DataFrame({"measured_at": pd.Timestamp("1899-12-30") + pd.to_timedelta(frame["Timestamp"], unit="D")})
    result["measured_at"] = result["measured_at"].dt.round("s")
    for kpi in KPIS:
        # startswith: the degree sign in "Temperature (°C)" is damaged in the workbooks
        source = next(name for name in frame.columns if name.startswith(kpi.source))
        values = frame[source].map(CONGESTION) if kpi.key == "Congestion" else pd.to_numeric(frame[source])
        result[kpi.key] = values * 100 if kpi.unit == "%" and kpi.key != "Battery" else values
    for column, source in CONTEXT_SOURCE.items():
        result[column] = frame[source].astype(str)
    if result.isna().any().any():
        raise ValueError(f"{location} has missing or unreadable values.")
    if result[CONTEXT_COLUMNS].apply(lambda c: c.str.contains('[,"]')).any().any():
        raise ValueError(f"{location} has text with commas or quotes, which capture files must not use.")
    return result.sort_values("measured_at", kind="stable").reset_index(drop=True)


def main() -> None:
    samples = {}
    for tower_id, tower in TOWERS.items():
        path = SOURCE_DIR / f"5g_network_data_{tower['name'].replace(' ', '_')}.xlsx"
        samples[tower_id] = clean(read_workbook(path), tower["name"])
    windows = min(len(frame) for frame in samples.values()) // SAMPLES_PER_WINDOW
    first_demo = windows - DEMO_WINDOWS
    starts = [DEMO_START + timedelta(minutes=15 * (i - first_demo)) for i in range(windows)]

    LOCATION_DIR.mkdir(parents=True, exist_ok=True)
    averages = {}
    for tower_id, frame in samples.items():
        frame = samples[tower_id] = frame.iloc[: windows * SAMPLES_PER_WINDOW].copy()
        frame["window"] = frame.index // SAMPLES_PER_WINDOW
        mean = frame.groupby("window")[KPI_KEYS].mean().round(3)
        mean.insert(0, "timestamp", [start.isoformat() for start in starts])
        mean.to_csv(LOCATION_DIR / f"{tower_id}.csv", index=False)
        averages[tower_id] = mean

    write_model(train(
        pd.concat([frame.iloc[:first_demo] for frame in averages.values()]),
        pd.concat([frame[frame["window"] < first_demo] for frame in samples.values()]),
    ))

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    for old in BATCH_DIR.glob("kpi_*.csv"):
        old.unlink()
    for index in range(first_demo, windows):
        parts = []
        for tower_id, frame in samples.items():
            part = frame[frame["window"] == index].copy()
            part.insert(0, "timestamp", [(starts[index] + timedelta(minutes=m)).isoformat() for m in range(len(part))])
            part.insert(1, "tower_id", tower_id)
            part.insert(2, "location", TOWERS[tower_id]["name"])
            part["measured_at"] = part["measured_at"].dt.strftime("%Y-%m-%dT%H:%M:%S")
            parts.append(part)
        batch = pd.concat(parts)[["timestamp", "tower_id", "location", "measured_at", *KPI_KEYS, *CONTEXT_COLUMNS]]
        batch.to_csv(BATCH_DIR / f"kpi_{starts[index].strftime('%Y%m%d_%H%M')}.csv", index=False)
    print(f"{len(samples)} locations, {windows} windows each: model trained on the first {first_demo}, "
          f"{DEMO_WINDOWS} capture files written.")


if __name__ == "__main__":
    main()
