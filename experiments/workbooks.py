"""Read and check every sheet of every workbook in Updated_KPI_Parameters.

The workbooks are only read, never changed, and macros are never run. A sheet
is either included (with a list of the cleaning steps) or skipped with a reason.
"""

import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile
from functools import lru_cache
from pathlib import Path

import pandas as pd

from agents.kpi_catalog import KPI_KEYS, KPIS
from api.data_sources import TOWERS
from scripts.import_kpi_workbooks import CONTEXT_SOURCE, NS, SAMPLES_PER_WINDOW, SOURCE_DIR, _column, clean

NAME_TO_ID = {tower["name"]: tower_id for tower_id, tower in TOWERS.items()}
REQUIRED = ["Timestamp", "Location", *[kpi.source for kpi in KPIS], *CONTEXT_SOURCE.values()]
RELATIONSHIP = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
GOALS = ("kpi", "routing", "placement", "spectrum")


def _xlsx_sheets(path: Path):
    """(name, visibility, header, rows) of every sheet, with the standard library only."""
    with zipfile.ZipFile(path) as book:
        names = set(book.namelist())
        strings = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(book.read("xl/sharedStrings.xml"))
            strings = ["".join(t.text or "" for t in item.iter(NS + "t")) for item in root]
        links = {item.get("Id"): item.get("Target") for item in ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))}
        for sheet in ET.fromstring(book.read("xl/workbook.xml")).iter(NS + "sheet"):
            target = links[sheet.get(RELATIONSHIP)].lstrip("/")
            target = target if target.startswith("xl/") else f"xl/{target}"
            rows = []
            if "worksheets/" in target:  # chart sheets have no cells
                for row in ET.fromstring(book.read(target)).iter(NS + "row"):
                    cells = {}
                    for cell in row.iter(NS + "c"):
                        value, kind = cell.find(NS + "v"), cell.get("t")
                        if kind == "inlineStr":
                            cells[_column(cell.get("r"))] = "".join(t.text or "" for t in cell.iter(NS + "t"))
                        elif value is not None:
                            cells[_column(cell.get("r"))] = (
                                strings[int(value.text)] if kind == "s" else value.text if kind == "str" else float(value.text))
                    rows.append(cells)
            header = rows[0] if rows else {}
            yield (sheet.get("name"), sheet.get("state") or "visible", list(header.values()),
                   [[row.get(i) for i in header] for row in rows[1:]])


def _xls_sheets(path: Path):
    import xlrd

    visibility = {0: "visible", 1: "hidden", 2: "very hidden"}
    with xlrd.open_workbook(path) as book:
        for sheet in book.sheets():
            header = sheet.row_values(0) if sheet.nrows else []
            rows = [[None if v == "" else v for v in sheet.row_values(i)] for i in range(1, sheet.nrows)]
            yield sheet.name, visibility.get(sheet.visibility, "unknown"), header, rows


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _inspect(path: Path, name: str, state: str, header: list, rows: list) -> tuple[dict, pd.DataFrame | None]:
    frame = pd.DataFrame(rows, columns=header)
    record = {
        "id": f"{slug(path.name.split('.')[0].replace('5g_network_data', '') or 'all-locations')}__{slug(name)}",
        "workbook": path.name, "sheet": name, "visibility": state,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows": len(frame), "columns": len(header), "headers": [str(item) for item in header],
        "types": {str(col): ("number" if pd.api.types.is_numeric_dtype(frame[col]) else "text") for col in frame.columns},
        "missing_values": int(frame.isna().sum().sum()), "duplicate_rows": int(frame.duplicated().sum()),
        "invalid_values": 0, "locations": {}, "cleaning": [], "goals": {goal: False for goal in GOALS},
        "included": False, "reason": "",
    }
    missing = [name for name in REQUIRED if not any(str(col).startswith(name) for col in frame.columns)]
    if missing or frame.empty:
        record["reason"] = "No data rows." if frame.empty else f"Missing measurement columns: {', '.join(missing)}."
        return record, None
    record["locations"] = {str(k): int(v) for k, v in frame["Location"].value_counts().items()}
    unknown = sorted(set(record["locations"]) - set(NAME_TO_ID))
    if unknown:
        record["reason"] = f"Unknown locations: {', '.join(unknown)}."
        return record, None
    parts = []
    try:
        for location, group in frame.groupby("Location", sort=True):
            part = clean(group.reset_index(drop=True), str(location))
            part.insert(0, "tower_id", NAME_TO_ID[str(location)])
            part["window"] = part.index // SAMPLES_PER_WINDOW
            parts.append(part)
    except (ValueError, StopIteration) as exc:
        record["reason"] = f"Unreadable values: {exc}"
        return record, None
    samples = pd.concat(parts, ignore_index=True)
    outside = 0
    for kpi in KPIS:
        low, high = kpi.low, kpi.high
        outside += int(((samples[kpi.key] < low) if low is not None else pd.Series(False, index=samples.index)).sum())
        outside += int(((samples[kpi.key] > high) if high is not None else pd.Series(False, index=samples.index)).sum())
    leftover = {part["tower_id"].iloc[0]: len(part) % SAMPLES_PER_WINDOW for part in parts}
    record.update(
        invalid_values=outside, included=True, goals={goal: True for goal in GOALS},
        reason="Raw phone measurements with all needed columns.",
        cleaning=[
            "Sorted by the measurement time of each location.",
            "Congestion text changed to numbers: Low 1, Medium 2, High 3.",
            "Yes/no columns (VoNR, dropped connection) shown as percent.",
            f"Grouped into windows of {SAMPLES_PER_WINDOW} measurements; {sum(leftover.values())} leftover rows at the end are not used in windows.",
        ],
    )
    return record, samples


@lru_cache(maxsize=1)
def load_all() -> dict[str, tuple[dict, pd.DataFrame | None]]:
    """Every sheet: id -> (inventory record, cleaned samples or None)."""
    found = {}
    paths = sorted(p for p in SOURCE_DIR.iterdir() if re.search(r"\.xls[xm]?$", p.name, re.I) and not p.name.startswith("~$"))
    for path in paths:
        with path.open("rb") as file:
            packed = file.read(2) == b"PK"
        for name, state, header, rows in (_xlsx_sheets(path) if packed else _xls_sheets(path)):
            record, samples = _inspect(path, name, state, header, rows)
            if record["id"] in found:
                raise ValueError(f"Two sheets share the id {record['id']}.")
            found[record["id"]] = (record, samples)
    combined = [r for r, _ in found.values() if r["included"] and len(r["locations"]) > 1]
    single_rows = sum(r["rows"] for r, _ in found.values() if r["included"] and len(r["locations"]) == 1)
    for record in combined:
        if record["rows"] == single_rows:
            record["note"] = "Holds the same rows as the single-location workbooks, so it is not independent evidence."
    return found


def windows(samples: pd.DataFrame) -> pd.DataFrame:
    """Average of each full window of 15 measurements, per location, in time order."""
    sizes = samples.groupby(["tower_id", "window"])["window"].transform("size")
    full = samples[sizes == SAMPLES_PER_WINDOW]
    return full.groupby(["tower_id", "window"])[KPI_KEYS].mean().reset_index()
