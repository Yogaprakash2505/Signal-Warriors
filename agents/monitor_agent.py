"""KPI threshold rules used by detection, the CSV snapshot and the chatbot."""

from dataclasses import dataclass
from typing import Literal

import pandas as pd


@dataclass(frozen=True)
class ThresholdRule:
    metric: str
    operator: Literal["<", ">"]
    threshold: float
    label: str

    def matches(self, value: float) -> bool:
        if self.operator == "<":
            return value < self.threshold
        return value > self.threshold


THRESHOLD_RULES = (
    ThresholdRule("RSRQ", "<", -15, "Poor Signal Quality"),
    ThresholdRule("SINR", "<", 5, "Low SINR"),
    ThresholdRule("Latency", ">", 100, "High Latency"),
    ThresholdRule("PacketLoss", ">", 5, "High Packet Loss"),
    ThresholdRule("Throughput", "<", 20, "Low Throughput"),
    ThresholdRule("CQI", "<", 5, "Low CQI"),
    ThresholdRule("Congestion", ">", 1, "Network Congestion"),
)


def assess_kpis(data: dict) -> dict:
    flags = [
        rule.label
        for rule in THRESHOLD_RULES
        if rule.matches(float(data[rule.metric]))
    ]
    flag_count = len(flags)
    severity = "high" if flag_count >= 4 else "medium" if flag_count else "healthy"
    return {
        "flags": flags,
        "flag_count": flag_count,
        "severity": severity,
    }


def detect_poor_network(file_path):

    df = pd.read_csv(file_path)
    bad_rows = []

    for idx, row in df.iterrows():
        result = assess_kpis(row.to_dict())
        if result["flags"]:
            bad_rows.append({
                "row_index": idx,
                "data": row.to_dict(),
                "issues": result["flags"]
            })

    return bad_rows
