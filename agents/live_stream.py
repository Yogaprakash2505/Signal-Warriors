"""Simulated live telemetry for all locations.

Every value here is synthetic and labelled source="simulated": there is no
radio hardware behind it. Each location drifts around its own averages with
the spread learned from the data, and now and then goes through a short
episode (weak coverage, congestion or a slow transport link). Readings are
judged by the anomaly model (agents/kpi_model.py), not by the language model:
a reading every second or two is too fast for one AI call each. The AI judges
the 15-minute windows.
"""

import random
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd

from agents.kpi_catalog import KPI_BY_KEY, KPI_KEYS
from agents.kpi_model import judge, model
from api.data_sources import TOWERS

# How far (in spreads) each KPI is pushed to its bad side during an episode.
EPISODES = {
    "coverage": {"Signal": 2.4, "Dropped": 2.0, "Handovers": 1.8, "Download": 1.2},
    "congestion": {"Congestion": 2.4, "Download": 2.0, "Upload": 1.6, "Video": 1.6},
    "transport": {"Latency": 2.4, "Ping": 2.2, "Jitter": 2.0},
}
REVERSION = 0.18
NOISE = 0.22
EPISODE_CHANCE = 0.012  # per location and reading


@lru_cache(maxsize=1)
def _location_means() -> dict[str, dict[str, float]]:
    return {tower_id: pd.read_csv(tower["file"])[KPI_KEYS].mean().to_dict() for tower_id, tower in TOWERS.items()}


class LocationSimulator:
    def __init__(self, tower_id: str, rng: random.Random):
        self.tower_id, self.rng = tower_id, rng
        self.profile = model()["window"]
        self.mean = _location_means()[tower_id]
        self.state = {key: rng.gauss(self.mean[key], 0.4 * self.profile[key]["std"]) for key in KPI_KEYS}
        self.episode: str | None = None
        self.left = self.length = 0

    def next(self) -> dict:
        if self.episode is None and self.rng.random() < EPISODE_CHANCE:
            self.episode, self.length = self.rng.choice(list(EPISODES)), self.rng.randint(12, 22)
            self.left = self.length
        strength = 0.0
        if self.episode:
            self.left -= 1
            strength = min(1.0, (self.length - self.left) / 3, self.left / 3)  # ramp in, fade out
            if self.left <= 0:
                self.episode = None
        pushes = EPISODES.get(self.episode, {})
        kpis = {}
        for key in KPI_KEYS:
            learned = self.profile[key]
            sign = -1 if KPI_BY_KEY[key].worse == "<" else 1
            target = self.mean[key] + sign * pushes.get(key, 0) * strength * learned["std"]
            value = self.state[key] + REVERSION * (target - self.state[key]) + self.rng.gauss(0, NOISE * learned["std"])
            self.state[key] = min(max(value, learned["min"]), learned["max"])
            kpis[key] = round(self.state[key], 2)
        verdict = judge(kpis)
        return {
            "tower_id": self.tower_id, "kpis": kpis, "risk": verdict["risk"], "severity": verdict["severity"],
            "bad_kpis": verdict["bad_kpis"], "scenario": self.episode or "normal",
        }


class LiveNetwork:
    """One reading from every location per tick."""

    def __init__(self, seed: int | None = None):
        rng = random.Random(seed)
        self.locations = [LocationSimulator(tower_id, rng) for tower_id in TOWERS]
        self.seq = 0

    def tick(self) -> dict:
        self.seq += 1
        return {
            "seq": self.seq, "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "simulated", "locations": [location.next() for location in self.locations],
        }
