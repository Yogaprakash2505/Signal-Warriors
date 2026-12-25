"""Reads the 15-minute KPI capture files in data/batches.

Each file holds 15 workbook measurements per location, played as one
15-minute window. The IngestAgent turns one file into one KPIReading per
location (the window average) plus the worst value seen in the window.

Before the agents read a file it goes over a simulated tower-to-NOC link: the
towers sign their own samples with ML-DSA-65 (agents/tower_link.py), the file
is encrypted with hybrid ML-KEM-768 + X25519 (agents/pq_crypto.py), and the NOC
decrypts it and checks every signature. A file that was changed on the way, or
data that did not come from the tower it names, is refused.
"""

import io
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from agents.base import BaseAgent, KPIReading, KPIValues
from agents.kpi_catalog import CONTEXT_COLUMNS, KPIS
from agents.pq_crypto import KEM_ALGORITHM, SIGNATURE_ALGORITHM, noc_keys, open_envelope, seal
from agents.tower_link import sign_capture, verify_capture
from api.data_sources import DATA_DIR, TOWERS

BATCH_DIR = DATA_DIR / "batches"
BATCH_GLOB = "kpi_*.csv"
WINDOW_MINUTES = 15
REQUIRED_COLUMNS = {"timestamp", "tower_id", "measured_at", *KPIValues.model_fields, *CONTEXT_COLUMNS}
# For the "worst value" column: which direction is bad for each KPI.
LOWER_IS_WORSE = {kpi.key for kpi in KPIS if kpi.worse == "<"}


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
    mix: dict[str, dict[str, int]] = {}  # network type, carrier, band, device: how many samples each
    measured_from: str = ""  # original workbook times
    measured_to: str = ""


class SecureTransfer(BaseModel):
    algorithm: str = KEM_ALGORITHM
    plaintext_bytes: int
    envelope_bytes: int
    overhead_bytes: int
    seal_ms: float
    open_ms: float
    verified: bool
    receiver_fingerprint: str
    signature_algorithm: str = SIGNATURE_ALGORITHM
    signed_by: list[str]  # towers whose signature was checked


class BatchWindow(BaseModel):
    file: str
    window_start: datetime
    window_minutes: int = WINDOW_MINUTES
    rows: int
    towers: list[TowerWindow]
    transfer: SecureTransfer | None = None


class IngestInput(BaseModel):
    file: str
    seq: int


def read_batch(path: Path, seq: int, data: bytes | None = None) -> BatchWindow:
    frame = pd.read_csv(io.BytesIO(data) if data is not None else path)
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
            mix={column: {str(k): int(v) for k, v in rows[column].value_counts().items()} for column in CONTEXT_COLUMNS},
            measured_from=str(rows["measured_at"].min()),
            measured_to=str(rows["measured_at"].max()),
        ))
    return BatchWindow(file=path.name, window_start=window_start, rows=len(frame), towers=towers)


class IngestAgent(BaseAgent):
    name = "IngestAgent"
    role = "Reads one 15-minute KPI capture file and averages each location's samples into one window reading."
    input_model = IngestInput
    output_model = BatchWindow

    def __init__(self, event_sink=None, batch_dir: Path = BATCH_DIR):
        super().__init__(event_sink)
        self.batch_dir = batch_dir

    def _input_summary(self, payload: IngestInput) -> str:
        return f"Capture file {payload.file} (window #{payload.seq + 1})."

    def _output_summary(self, output: BatchWindow) -> str:
        secure = " Received encrypted (ML-KEM-768 + X25519) and signed by the sites (ML-DSA-65)." if output.transfer else ""
        return (
            f"Read {output.rows} samples for {len(output.towers)} locations in the "
            f"{output.window_minutes}-minute window starting {output.window_start:%d %b %H:%M}.{secure}"
        )

    async def process(self, payload: IngestInput) -> BatchWindow:
        path = (self.batch_dir / payload.file).resolve()
        if path.parent != self.batch_dir.resolve() or not path.is_file():
            raise ValueError("Unknown capture file.")
        raw = path.read_bytes()
        started = time.perf_counter()
        envelope = seal(sign_capture(raw, path.name), path.name)  # tower side: sign, then encrypt
        sealed = time.perf_counter()
        # NOC side: raises if the file was changed or a tower's signature is wrong
        received, signed_by = verify_capture(open_envelope(envelope, path.name), path.name)
        opened = time.perf_counter()
        window = read_batch(path, payload.seq, received)
        window.transfer = SecureTransfer(
            plaintext_bytes=len(raw), envelope_bytes=len(envelope), overhead_bytes=len(envelope) - len(raw),
            seal_ms=round((sealed - started) * 1000, 3), open_ms=round((opened - sealed) * 1000, 3),
            verified=received == raw, receiver_fingerprint=noc_keys().fingerprint, signed_by=signed_by,
        )
        return window
