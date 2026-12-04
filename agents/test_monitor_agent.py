import tempfile
import unittest
from pathlib import Path

import pandas as pd

from agents.monitor_agent import detect_poor_network


class MonitorAgentTest(unittest.TestCase):
    def test_congestion_index_above_one_is_flagged(self):
        frame = pd.DataFrame(
            [
                {
                    "RSRP": -80,
                    "RSRQ": -10,
                    "SINR": 20,
                    "Latency": 20,
                    "PacketLoss": 0,
                    "Throughput": 100,
                    "CQI": 10,
                    "Congestion": 1,
                },
                {
                    "RSRP": -80,
                    "RSRQ": -10,
                    "SINR": 20,
                    "Latency": 20,
                    "PacketLoss": 0,
                    "Throughput": 100,
                    "CQI": 10,
                    "Congestion": 2,
                },
            ]
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kpis.csv"
            frame.to_csv(path, index=False)
            incidents = detect_poor_network(str(path))

        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0]["row_index"], 1)
        self.assertIn("Network Congestion", incidents[0]["issues"])


if __name__ == "__main__":
    unittest.main()
