import json
import unittest
from unittest.mock import patch

from agents.base import KPIValues
from agents.batch_source import list_batch_files, read_batch
from agents.detection_agent import DetectionAgent
from agents.kpi_catalog import JUDGED, KPI_BY_KEY, KPI_KEYS
from agents.kpi_model import judge, limit, model, past_limit
from agents.live_stream import LiveNetwork
from api.data_sources import TOWERS

AI_ENV = {"GROQ_API_KEY": "test-key", "SW_AI_PROVIDER": "", "SW_GROQ_MODEL": ""}
NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}


def normal_window(**changes):
    return {**{key: entry["mean"] for key, entry in model()["window"].items()}, **changes}


class ModelTest(unittest.TestCase):
    def test_catalog_matches_the_reading_model(self):
        self.assertEqual(KPI_KEYS, list(KPIValues.model_fields))

    def test_limits_are_on_the_bad_side_of_normal(self):
        for kpi in JUDGED:
            mean = model()["window"][kpi.key]["mean"]
            self.assertTrue(limit(kpi.key) < mean if kpi.worse == "<" else limit(kpi.key) > mean, kpi.key)
            self.assertFalse(past_limit(kpi.key, mean))

    def test_normal_is_healthy_and_a_bad_window_is_high(self):
        self.assertEqual(judge(normal_window())["severity"], "healthy")
        verdict = judge(normal_window(Latency=15, Ping=78, Jitter=3.7))
        self.assertEqual(verdict["severity"], "high")
        self.assertEqual(set(verdict["bad_kpis"]), {"Latency", "Ping", "Jitter"})

    def test_context_kpis_never_raise_a_problem(self):
        self.assertEqual(judge(normal_window(Battery=1, Temperature=60, Duration=0))["severity"], "healthy")


class DetectionAgentTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.windows = read_batch(list_batch_files()[0], 0).towers
        self.verdicts = {w.tower_id: judge(w.reading.kpis.model_dump()) for w in self.windows}
        self.high = next(k for k, v in self.verdicts.items() if v["severity"] == "high")
        self.calm = min(self.verdicts, key=lambda k: self.verdicts[k]["risk"])

    async def run_agent(self, answer=None, env=AI_ENV):
        with patch.dict("os.environ", env), patch("agents.base.generate_text", return_value=answer) as call:
            result = await DetectionAgent().run({"locations": [{"window": w} for w in self.windows]}, run_id="t")
        return result, {item.tower_id: item for item in result.locations}, call

    async def test_one_ai_call_judges_every_location(self):
        target = next(k for k, v in self.verdicts.items() if v["severity"] == "medium")
        kpi = self.verdicts[target]["bad_kpis"][0]
        answer = json.dumps({
            "healthy": [k for k in self.verdicts if k not in (target, self.high)],
            "problems": [{"id": target, "severity": "medium", "bad_kpis": [kpi], "reason": "Users see a problem."},
                         {"id": self.high, "severity": "high", "bad_kpis": self.verdicts[self.high]["bad_kpis"], "reason": "Bad."}],
        })
        result, by_id, call = await self.run_agent(answer)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(result.status, "done")
        self.assertEqual([i.tower_id for i in result.locations], list(TOWERS))
        self.assertTrue(all(i.generation == "ai" for i in result.locations))
        self.assertEqual((by_id[target].status, by_id[target].flags), ("incident", [KPI_BY_KEY[kpi].label]))
        self.assertEqual(by_id[target].reason, "Users see a problem.")

    async def test_the_ai_cannot_lower_a_high_window(self):
        _, by_id, _ = await self.run_agent(json.dumps({"healthy": list(self.verdicts), "problems": []}))
        self.assertEqual(by_id[self.high].severity, "high")
        self.assertTrue(by_id[self.high].safety_raised)
        self.assertTrue(by_id[self.high].breaches)
        medium = next(k for k, v in self.verdicts.items() if v["severity"] == "medium")
        self.assertNotEqual(by_id[medium].status, "incident")  # below high, the AI decides

    async def test_a_claim_about_a_good_kpi_is_not_accepted(self):
        good = min(self.verdicts[self.calm]["evidence"], key=lambda k: self.verdicts[self.calm]["evidence"][k]["deviation"])
        answer = json.dumps({"healthy": [], "problems": [{"id": self.calm, "severity": "high", "bad_kpis": [good, "Invented"], "reason": "x"}]})
        _, by_id, _ = await self.run_agent(answer)
        self.assertEqual((by_id[self.calm].generation, by_id[self.calm].severity), ("model", "healthy"))

    async def test_unusable_answers_and_no_key_fall_back_to_the_model(self):
        for answer, env in (("not json", AI_ENV), ("[]", AI_ENV), ('{"healthy": 5}', AI_ENV), ('{"problems": [3]}', AI_ENV), (None, NO_AI)):
            with self.subTest(answer=answer):
                result, by_id, _ = await self.run_agent(answer, env)
                self.assertEqual(result.status, "ai_unavailable")
                self.assertTrue(all(i.generation == "model" for i in result.locations))
                self.assertEqual(by_id[self.high].severity, "high")


class LiveStreamTest(unittest.TestCase):
    def test_every_location_reads_every_kpi_and_episodes_raise_problems(self):
        network = LiveNetwork(seed=4)
        ticks = [network.tick() for _ in range(300)]
        self.assertTrue(all(t["source"] == "simulated" for t in ticks))
        self.assertEqual([i["tower_id"] for i in ticks[0]["locations"]], list(TOWERS))
        self.assertEqual(list(ticks[0]["locations"][0]["kpis"]), KPI_KEYS)
        readings = [i for t in ticks for i in t["locations"]]
        share = sum(i["severity"] != "healthy" for i in readings) / len(readings)
        self.assertGreater(share, 0.02)
        self.assertLess(share, 0.4)


if __name__ == "__main__":
    unittest.main()
