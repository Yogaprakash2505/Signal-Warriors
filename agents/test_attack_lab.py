import os
import tempfile
import unittest
from datetime import timedelta

from fastapi.testclient import TestClient

from agents import attack_lab as lab
from agents import pq_crypto

_keys = tempfile.TemporaryDirectory()
_old_key_dir = os.environ.get("SW_KEY_DIR")


def setUpModule():
    os.environ["SW_KEY_DIR"] = _keys.name
    pq_crypto.reset_key_cache()


def tearDownModule():
    if _old_key_dir is None:
        os.environ.pop("SW_KEY_DIR", None)
    else:
        os.environ["SW_KEY_DIR"] = _old_key_dir
    pq_crypto.reset_key_cache()


class GatewayTest(unittest.TestCase):
    def test_genuine_report_passes_every_check(self):
        report = lab.make_report("tower-2", 1, lab._now(), lab.tower_kpis("tower-2"))
        result = lab.Gateway().inspect(lab.tower_sends(report))
        self.assertTrue(result["accepted"])
        self.assertEqual([c["check"] for c in result["checks"]],
                         ["Quick check", "Open the lock", "Check the signature", "Check it is new"])

    def test_old_report_is_too_old(self):
        report = lab.make_report("tower-2", 1, lab._now() - timedelta(hours=2), lab.HEALTHY)
        result = lab.Gateway().inspect(lab.tower_sends(report))
        self.assertEqual(result["blocked_by"], "Check it is new")


class WalkthroughTest(unittest.TestCase):
    def test_every_step_is_real_and_the_noc_can_open_it(self):
        w = lab.encryption_walkthrough("tower-2")
        self.assertTrue(w["opened"]["accepted"])
        self.assertEqual(sum(p["bytes"] for p in w["envelope"]["parts"]), w["envelope"]["bytes"])
        self.assertEqual(w["signature"]["bytes"], 3309)
        self.assertEqual(w["mlkem"]["capsule_bytes"], 1088)
        self.assertGreater(w["hash"]["changed_bits"], 80)  # a tiny change flips about half of 256 bits
        for value in w["values"]:
            self.assertEqual(len(value["plain_hex"]), len(value["cipher_hex"]))
            self.assertNotEqual(value["plain_hex"], value["cipher_hex"])
            self.assertEqual(bytes.fromhex(value["plain_hex"]).decode(), value["plain"])
        self.assertTrue(w["key"].endswith("…") and len(w["key"]) == 9)  # secrets are only partly shown

    def test_flipped_byte_sits_inside_the_chosen_value(self):
        w = lab.encryption_walkthrough("tower-2")
        offset = next(v for v in w["values"] if v["name"] == "Latency")["offset"]
        result = lab.tamper("tower-2", "Latency", 20)
        self.assertTrue(offset <= result["flipped_at"] < offset + len("\"Latency\":72.0"))


class ScenarioTest(unittest.TestCase):
    def test_every_change_to_a_value_is_refused(self):
        result = lab.tamper("tower-2", "RSRQ", -9)
        blocked = {a["id"]: a["blocked_by"] for a in result["attempts"]}
        self.assertEqual(blocked, {"wire": "Open the lock", "keep_signature": "Check the signature",
                                   "own_key": "Check the signature", "genuine": None})
        self.assertIn("Poor Signal Quality", result["health_before"]["problems"])
        self.assertNotIn("Poor Signal Quality", result["health_after"]["problems"])

    def test_replay_is_caught_by_the_signed_number(self):
        events = lab.replay("tower-2")["events"]
        self.assertEqual([e["accepted"] for e in events], [True, True, False])
        self.assertEqual(events[2]["blocked_by"], "Check it is new")
        self.assertTrue(all(c["ok"] for c in events[2]["checks"][:-1]))  # crypto was fine: only freshness catches it

    def test_fake_towers_and_downgrades_are_refused(self):
        self.assertTrue(all(not a["accepted"] for a in lab.impersonate("tower-1")["attempts"]))
        attempts = lab.downgrade("tower-3")["attempts"]
        self.assertEqual([a["accepted"] for a in attempts], [False, False, True])
        self.assertEqual(attempts[0]["blocked_by"], "Quick check")

    def test_hybrid_lock_survives_a_broken_x25519(self):
        result = lab.harvest("tower-2", guesses=200)
        self.assertTrue(result["old_lock"]["opened"])
        self.assertEqual(result["old_lock"]["stolen_kpis"], lab.tower_kpis("tower-2"))
        self.assertFalse(result["new_lock"]["opened"])

    def test_guessing_locks_the_role(self):
        attempts = lab.brute_force(8)["attempts"]
        outcomes = [a["outcome"] for a in attempts]
        self.assertEqual(outcomes[:5], ["wrong"] * 5)
        self.assertEqual(set(outcomes[5:]), {"locked"})  # even the right code waits out the lock

    def test_flood_starves_towers_only_without_defences(self):
        result = lab.ddos(300, 10)
        self.assertEqual(result["protected"]["tower_delivery"], 100)
        self.assertLess(result["unprotected"]["tower_delivery"], 50)
        self.assertLess(result["protected"]["totals"]["real_checks"], result["unprotected"]["totals"]["real_checks"])
        self.assertEqual(len(result["protected"]["ticks"]), 100)


class LabApiTest(unittest.TestCase):
    def test_endpoints_and_limits(self):
        from api.main import app

        client = TestClient(app)
        self.assertEqual(len(client.get("/api/lab/towers").json()), 4)
        self.assertEqual(client.post("/api/lab/tamper", json={"tower_id": "tower-2", "parameter": "Latency", "value": 20}).status_code, 200)
        self.assertEqual(client.post("/api/lab/tamper", json={"tower_id": "tower-9"}).status_code, 404)
        self.assertEqual(client.post("/api/lab/tamper", json={"parameter": "Password"}).status_code, 422)
        self.assertEqual(client.post("/api/lab/ddos", json={"bots": 999999}).status_code, 422)
        self.assertTrue(client.post("/api/lab/encrypt", json={"tower_id": "tower-3"}).json()["opened"]["accepted"])
        lab._flood_lock.acquire()
        try:
            self.assertEqual(client.post("/api/lab/ddos", json={}).status_code, 429)
        finally:
            lab._flood_lock.release()


if __name__ == "__main__":
    unittest.main()
