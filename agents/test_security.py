import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from agents import pq_crypto, tower_link
from agents.audit_trail import AuditTrail
from agents.operations import OperationsCoordinator, load_team

NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}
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


def approver_codes() -> dict[str, str]:
    pq_crypto.approver_store(load_team())  # creates the codes on first use
    text = (Path(_keys.name) / "approver_codes.txt").read_text(encoding="utf-8")
    return {line.split()[0]: line.split()[-1] for line in text.splitlines()[1:] if re.search(r"[A-Z0-9]{4}-[A-Z0-9]{4}$", line)}


class HybridLinkTest(unittest.TestCase):
    def test_round_trip_and_tamper_detection(self):
        envelope = pq_crypto.seal(b"timestamp,tower_id\n", "kpi_x.csv")
        self.assertEqual(pq_crypto.open_envelope(envelope, "kpi_x.csv"), b"timestamp,tower_id\n")
        self.assertGreater(len(envelope), 1088 + 32)  # carries the ML-KEM ciphertext and the X25519 key
        changed = bytearray(envelope)
        changed[-5] ^= 1
        with self.assertRaises(ValueError):
            pq_crypto.open_envelope(bytes(changed), "kpi_x.csv")
        with self.assertRaises(ValueError):  # bound to the file name
            pq_crypto.open_envelope(envelope, "kpi_y.csv")

    def test_two_envelopes_of_the_same_file_differ(self):
        self.assertNotEqual(pq_crypto.seal(b"same", "a"), pq_crypto.seal(b"same", "a"))


CAPTURE = (b"timestamp,tower_id,Signal\n2026-12-03T00:00:00,delhi,9\n"
           b"2026-12-03T00:00:00,mumbai,8\n2026-12-03T00:01:00,delhi,7\n")


class TowerSignatureTest(unittest.TestCase):
    def test_each_tower_signs_its_own_rows(self):
        raw, signed_by = tower_link.verify_capture(tower_link.sign_capture(CAPTURE, "kpi_x.csv"), "kpi_x.csv")
        self.assertEqual((raw, signed_by), (CAPTURE, ["delhi", "mumbai"]))

    def test_unsigned_file_is_refused_even_when_sealed_for_the_noc(self):
        forged = pq_crypto.seal(CAPTURE, "kpi_x.csv")  # needs only the NOC's public key
        with self.assertRaisesRegex(ValueError, "not signed"):
            tower_link.verify_capture(pq_crypto.open_envelope(forged, "kpi_x.csv"), "kpi_x.csv")

    def test_changed_value_moved_row_and_other_file_are_refused(self):
        package = tower_link.sign_capture(CAPTURE, "kpi_x.csv")
        for old, new in ((b"delhi,9", b"delhi,1"), (b"delhi,7", b"mumbai,7"), (b"Signal", b"Upload")):
            with self.assertRaisesRegex(ValueError, "refused"):
                tower_link.verify_capture(package.replace(old, new), "kpi_x.csv")
        with self.assertRaisesRegex(ValueError, "refused"):
            tower_link.verify_capture(package, "kpi_y.csv")

    def test_one_tower_cannot_sign_for_another(self):
        real = pq_crypto.signer
        with patch.object(tower_link, "signer", lambda tower_id: real("delhi")):
            forged = tower_link.sign_capture(CAPTURE, "kpi_x.csv")
        with self.assertRaisesRegex(ValueError, "Mumbai was not signed"):
            tower_link.verify_capture(forged, "kpi_x.csv")

    def test_damaged_packages_and_unknown_towers_are_refused(self):
        package = tower_link.sign_capture(CAPTURE, "kpi_x.csv")
        for size in (0, 4, 5, 20, 3000, 6600, 6700):
            with self.assertRaises(ValueError):
                tower_link.verify_capture(package[:size], "kpi_x.csv")
        with self.assertRaisesRegex(ValueError, "unknown tower"):
            tower_link.sign_capture(CAPTURE.replace(b"mumbai", b"atlantis"), "kpi_x.csv")


class AuditTrailTest(unittest.TestCase):
    def setUp(self):
        self.trail = AuditTrail()
        self.trail.append("INC-1", "Plan signed", "QuantumAgent", "system", "system", {"solution": "quantum"})
        self.trail.append("INC-1", "Approved", "Arjun Nair", "duty_engineer", "duty_engineer", {"solution": "quantum", "comment": "ok"})
        self.trail.append("INC-1", "Started work", "Kavya Rao", "rf_engineer", "rf_engineer", {"note": ""})

    def test_untouched_trail_verifies(self):
        self.assertTrue(self.trail.verify()["ok"])

    def test_changed_record_is_caught(self):
        self.trail.records[1].detail["solution"] = "ai"
        result = self.trail.verify()
        self.assertFalse(result["ok"])
        self.assertIn(2, [problem["seq"] for problem in result["problems"]])

    def test_deleted_record_breaks_the_chain(self):
        del self.trail.records[1]
        self.assertFalse(self.trail.verify()["ok"])

    def test_deleting_the_newest_records_is_caught(self):
        del self.trail.records[-1]
        result = self.trail.verify()
        self.assertFalse(result["ok"])
        self.assertIn("1 record(s) deleted", result["problems"][0]["reason"])
        self.trail.records.clear()
        self.assertFalse(self.trail.verify()["ok"])

    def test_changed_record_count_is_caught(self):
        del self.trail.records[-1]
        self.trail.head.count, self.trail.head.last_hash = 2, self.trail.records[-1].hash
        self.assertFalse(self.trail.verify()["ok"])
        self.trail.head = None
        self.assertFalse(self.trail.verify()["ok"])

    def test_tamper_test_leaves_the_real_trail_alone(self):
        result = self.trail.tamper_test()
        self.assertFalse(result["deletion"]["result"]["ok"])
        self.assertFalse(result["result"]["ok"])
        self.assertTrue(self.trail.verify()["ok"])


class SignedApprovalFlowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.coordinator = OperationsCoordinator()
        with patch.dict("os.environ", NO_AI):
            processed = await self.coordinator.process_next_batch()
            await self.coordinator.wait_idle()
        self.processed = processed
        self.incident = next(i for i in self.coordinator.incidents.values() if i.severity == "high")

    async def test_capture_file_arrives_encrypted_and_plans_are_signed(self):
        transfer = self.processed.transfer
        self.assertTrue(transfer.verified)
        self.assertGreater(transfer.overhead_bytes, 1088 + 8 * tower_link.SIGNATURE_BYTES)
        self.assertCountEqual(transfer.signed_by, ["chennai", "delhi", "kolkata", "mumbai", "berlin", "new-york", "san-francisco", "tokyo"])
        actions = [record.action for record in self.coordinator.audit.for_incident(self.incident.id)]
        self.assertEqual(actions.count("Plan signed"), 2)

    async def test_only_the_approval_group_may_decide(self):
        self.assertEqual(self.incident.severity, "high")
        with self.assertRaises(PermissionError):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "", None, signer_role="field_engineer")
        with patch.dict("os.environ", NO_AI):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "Go", None, signer_role="noc_shift_manager")
        record = self.coordinator.audit.records[-1]
        self.assertEqual((record.action, record.signer, record.detail["solution"]), ("Approval vote", "noc_shift_manager", "quantum"))
        self.assertEqual(self.incident.status, "awaiting_approval")  # one vote is not enough
        self.assertTrue(self.coordinator.audit.verify()["ok"])

    async def test_two_of_three_signed_votes_approve_a_high_severity_plan(self):
        with self.assertRaisesRegex(ValueError, "same plan"):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "", None, signer_role="noc_shift_manager")
            await self.coordinator.decide(self.incident.id, "approve", "ai", "", None, signer_role="rf_engineer")
        with self.assertRaisesRegex(ValueError, "already signed"):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "", None, signer_role="noc_shift_manager")
        with patch.dict("os.environ", NO_AI):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "OK", None, signer_role="rf_engineer")
            await self.coordinator.wait_idle()
        self.assertEqual(self.incident.status, "approved")
        self.assertEqual(sorted(self.incident.quorum.certificate["signers"]), ["noc_shift_manager", "rf_engineer"])
        self.assertEqual(self.incident.quorum.certificate["certificate_bytes"], 2 * 3309)
        self.assertEqual(self.coordinator.audit.records[-1].action, "Approved by group")
        self.assertTrue(self.coordinator.audit.verify()["ok"])

    async def test_request_changes_clears_the_votes(self):
        await self.coordinator.decide(self.incident.id, "approve", "quantum", "", None, signer_role="duty_engineer")
        with patch.dict("os.environ", NO_AI):
            await self.coordinator.decide(self.incident.id, "request_changes", None, "Less risk.", None, signer_role="rf_engineer")
            await self.coordinator.wait_idle()
        self.assertEqual(self.incident.quorum.votes, [])

    async def test_witness_checkpoint_catches_deletion_with_a_stolen_head_key(self):
        self.assertTrue(self.coordinator.audit.checkpoints)
        result = self.coordinator.audit.tamper_test()["stolen_key"]
        self.assertTrue(result["done"])
        self.assertTrue(result["without_witnesses"]["ok"])  # the head alone is fooled by the stolen key
        self.assertFalse(result["with_witnesses"]["ok"])
        self.assertIn("witness checkpoint", " ".join(p["reason"] for p in result["with_witnesses"]["problems"]))
        self.assertTrue(self.coordinator.audit.verify()["ok"])

    async def test_plan_changed_after_signing_cannot_be_approved(self):
        self.incident.quantum.actions = self.incident.quantum.actions[:-1] or self.incident.ai.actions
        if [a.id for a in self.incident.quantum.actions] == [a.id for a in self.incident.ai.actions]:
            self.incident.quantum.evaluation.score += 1  # make sure the plan really differs
        with self.assertRaises(ValueError):
            await self.coordinator.decide(self.incident.id, "approve", "quantum", "", None, signer_role=self.incident.approver_role)
        self.assertEqual(self.incident.status, "awaiting_approval")
        self.assertEqual(self.incident.quorum.votes, [])  # no vote was signed for a changed plan


    async def test_changed_steps_or_reason_cannot_be_approved(self):
        for kind, field, value in (("ai", "steps", ["Do something else"]), ("ai", "issue_summary", "All fine"),
                                   ("quantum", "rationale", "Because")):
            plan = getattr(self.incident, kind)
            before = getattr(plan, field)
            setattr(plan, field, value)
            with self.assertRaisesRegex(ValueError, "no longer matches"):
                await self.coordinator.decide(self.incident.id, "approve", kind, "", None, signer_role=self.incident.approver_role)
            setattr(plan, field, before)
        self.assertEqual(self.incident.status, "awaiting_approval")

    async def test_start_over_keeps_the_audit_trail(self):
        count = len(self.coordinator.audit.records)
        await self.coordinator.reset("duty_engineer")
        records = self.coordinator.audit.records
        self.assertEqual((len(self.coordinator.incidents), len(records)), (0, count + 1))
        self.assertEqual((records[-1].action, records[-1].signer), ("Started over", "duty_engineer"))
        self.assertTrue(self.coordinator.audit.verify()["ok"])


class ApproverApiTest(unittest.TestCase):
    def test_app_startup_creates_approver_codes(self):
        from api.main import app

        with tempfile.TemporaryDirectory() as key_directory:
            try:
                with patch.dict("os.environ", {"SW_KEY_DIR": key_directory}):
                    pq_crypto.reset_key_cache()
                    with TestClient(app):
                        pass
                    self.assertTrue((Path(key_directory) / "approver_codes.txt").is_file())
            finally:
                pq_crypto.reset_key_cache()

    def test_decisions_need_a_valid_approver_code(self):
        from api.main import app
        from api.operations_routes import coordinator

        codes = approver_codes()
        with TestClient(app) as client, patch.dict("os.environ", NO_AI):
            self.assertEqual(client.post("/api/ops/reset").status_code, 401)  # not signed in
            manager = {"X-Approver-Role": "noc_shift_manager", "X-Approver-Code": codes["noc_shift_manager"]}
            self.assertEqual(client.post("/api/ops/reset", headers=manager).status_code, 200)
            client.post("/api/ops/batches/next")
            incident_id = next(iter(coordinator.incidents))
            for _ in range(300):  # the agents run in the background
                if coordinator.get(incident_id).status == "awaiting_approval":
                    break
                time.sleep(0.1)
            role = coordinator.get(incident_id).approver_role
            url = f"/api/ops/incidents/{incident_id}/decision"
            body = {"decision": "reject", "comment": "Not now."}
            self.assertEqual(client.post(url, json=body).status_code, 401)
            self.assertEqual(client.post(url, json=body, headers={"X-Approver-Role": role, "X-Approver-Code": "AAAA-AAAA"}).status_code, 401)
            self.assertEqual(client.post("/api/security/login", json={"role": role, "code": codes[role]}).status_code, 200)
            response = client.post(url, json=body, headers={"X-Approver-Role": role, "X-Approver-Code": codes[role]})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(client.post("/api/security/audit/verify").json()["ok"])
            self.assertEqual(len(client.get("/api/security/benchmark").json()), 4)
            self.assertTrue(client.get("/api/security/link").json()["transfers"][0]["verified"])

    def test_five_wrong_codes_lock_the_role(self):
        store = pq_crypto.approver_store(load_team())
        for _ in range(pq_crypto.MAX_FAILED_LOGINS):
            with self.assertRaises(PermissionError):
                store.check("field_engineer", "WRONG-CODE")
        with self.assertRaisesRegex(PermissionError, "Too many"):
            store.check("field_engineer", approver_codes()["field_engineer"])


if __name__ == "__main__":
    unittest.main()
