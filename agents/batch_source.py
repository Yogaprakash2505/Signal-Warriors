"""Reads the 15-minute KPI capture files in data/batches.

Each file holds the per-minute samples captured for every tower during one
15-minute window. The IngestAgent turns one file into one KPIReading per
tower (the window average) plus the worst value seen in the window.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from agents.base import BaseAgent, KPIReading, KPIValues
from api.data_sources import DATA_DIR, TOWERS

BATCH_DIR = DATA_DIR / "batches"
BATCH_GLOB = "kpi_*.csv"
WINDOW_MINUTES = 15
REQUIRED_COLUMNS = {"timestamp", "tower_id", *KPIValues.model_fields}
# For the "worst value" column: which direction is bad for each KPI.
LOWER_IS_WORSE = {"RSRP", "RSRQ", "SINR", "Throughput", "CQI"}


def list_batch_files(batch_dir: Path = BATCH_DIR) -> list[Path]:
    return sorted(batch_dir.glob(BATCH_GLOB))


class TowerWindow(BaseModel):
    tower_id: str
    tower_name: str
    samples: int
    reading: KPIReading  # window average
    minimum: KPIValues
    maximum: KPIValues
    worst: KPIValues


class BatchWindow(BaseModel):
    file: str
    window_start: datetime
    window_minutes: int = WINDOW_MINUTES
    rows: int
    towers: list[TowerWindow]


class IngestInput(BaseModel):
    file: str
    seq: int


def read_batch(path: Path, seq: int) -> BatchWindow:
    frame = pd.read_csv(path)
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"{path.name} is missing columns: {', '.join(sorted(missing))}")
    if frame.empty:
        raise ValueError(f"{path.name} has no rows.")
    unknown = set(frame["tower_id"]) - set(TOWERS)
    if unknown:
        raise ValueError(f"{path.name} has unknown tower IDs: {', '.join(sorted(unknown))}")
    timestamps = pd.to_datetime(frame["timestamp"], utc=False)
    window_start = timestamps.min().to_pydatetime()

    towers = []
    for tower_id in TOWERS:
        rows = frame[frame["tower_id"] == tower_id]
        if rows.empty:
            continue
        kpis = list(KPIValues.model_fields)
        mean = rows[kpis].mean()
        low = rows[kpis].min()
        high = rows[kpis].max()
        worst = {key: float(low[key] if key in LOWER_IS_WORSE else high[key]) for key in kpis}
        towers.append(TowerWindow(
            tower_id=tower_id,
            tower_name=TOWERS[tower_id]["name"],
            samples=len(rows),
            reading=KPIReading(
                seq=seq,
                timestamp=window_start,
                tower_id=tower_id,
                source="replay",
                scenario="15_min_capture_file",
                row_index=seq,
                kpis=KPIValues(**{key: round(float(mean[key]), 3) for key in kpis}),
            ),
            minimum=KPIValues(**{key: float(low[key]) for key in kpis}),
            maximum=KPIValues(**{key: float(high[key]) for key in kpis}),
            worst=KPIValues(**worst),
        ))
    return BatchWindow(file=path.name, window_start=window_start, rows=len(frame), towers=towers)


class IngestAgent(BaseAgent):
    name = "IngestAgent"
    role = "Reads one 15-minute KPI capture file and averages each tower's samples into one window reading."
    input_model = IngestInput
    output_model = BatchWindow

    def __init__(self, event_sink=None, batch_dir: Path = BATCH_DIR):
        super().__init__(event_sink)
        self.batch_dir = batch_dir

    def _input_summary(self, payload: IngestInput) -> str:
        return f"Capture file {payload.file} (window #{payload.seq + 1})."

    def _output_summary(self, output: BatchWindow) -> str:
        return (
            f"Read {output.rows} samples for {len(output.towers)} towers in the "
            f"{output.window_minutes}-minute window starting {output.window_start:%d %b %H:%M}."
        )

    async def process(self, payload: IngestInput) -> BatchWindow:
        path = (self.batch_dir / payload.file).resolve()
        if path.parent != self.batch_dir.resolve() or not path.is_file():
            raise ValueError("Unknown capture file.")
        return read_batch(path, payload.seq)
