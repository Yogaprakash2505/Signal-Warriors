"""The 15 KPIs of the 8-location data set, in one place.

`worse` says which direction is bad. It comes from what the KPI means, not
from a limit: how far is too far is learned from the data (agents/kpi_model.py)
and judged by the AI (agents/detection_agent.py). KPIs with worse=None describe
the phone or the session, so they are shown as context and never raise an issue.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Kpi:
    key: str
    name: str
    unit: str
    source: str  # column in the workbooks
    worse: Literal["<", ">"] | None  # "<": low is bad, ">": high is bad
    label: str = ""  # name of the problem when it goes bad
    low: float | None = None  # physical bounds, for forecasts
    high: float | None = None


KPIS: tuple[Kpi, ...] = (
    Kpi("Signal", "signal strength", "dBm", "Signal Strength", "<", "Weak Signal", high=0),
    Kpi("Download", "download speed", "Mbps", "Download Speed", "<", "Slow Download", low=0),
    Kpi("Upload", "upload speed", "Mbps", "Upload Speed", "<", "Slow Upload", low=0),
    Kpi("Latency", "latency", "ms", "Latency", ">", "High Latency", low=0),
    Kpi("Jitter", "jitter", "ms", "Jitter", ">", "High Jitter", low=0),
    Kpi("Ping", "internet ping", "ms", "Ping to Google", ">", "Slow Internet Ping", low=0),
    Kpi("Congestion", "congestion level", "of 3", "Network Congestion Level", ">", "Network Congestion", low=1, high=3),
    Kpi("Dropped", "dropped connections", "%", "Dropped Connection", ">", "Dropped Connections", low=0, high=100),
    Kpi("Handovers", "handovers", "", "Handover Count", ">", "Too Many Handovers", low=0),
    Kpi("Video", "video quality", "of 5", "Video Streaming Quality", "<", "Poor Video Quality", low=1, high=5),
    Kpi("VoNR", "voice over 5G use", "%", "VoNR Enabled", None, low=0, high=100),
    Kpi("Temperature", "phone temperature", "°C", "Temperature", None),
    Kpi("Battery", "phone battery", "%", "Battery Level", None, low=0, high=100),
    Kpi("DataUsed", "data used", "MB", "Data Usage", None, low=0),
    Kpi("Duration", "connected time", "min", "Connected Duration", None, low=0),
)
KPI_KEYS = [kpi.key for kpi in KPIS]
KPI_BY_KEY = {kpi.key: kpi for kpi in KPIS}
JUDGED = tuple(kpi for kpi in KPIS if kpi.worse)
JUDGED_KEYS = [kpi.key for kpi in JUDGED]
KPI_BY_LABEL = {kpi.label: kpi for kpi in JUDGED}
CONTEXT_COLUMNS = ["network_type", "carrier", "band", "device"]
