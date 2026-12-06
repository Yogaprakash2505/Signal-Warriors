"""Signed, hash-chained audit trail.

Every agent plan and every human action becomes one record. Each record is
signed with the actor's ML-DSA-65 key (FIPS 204) and holds the hash of the
record before it, so changing, deleting or reordering any record breaks the
check in verify(). The trail is kept in memory, like the rest of the demo.
"""

import base64
import copy
import hashlib
import threading
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from agents.pq_crypto import SIGNATURE_ALGORITHM, canonical, signer, verify_signature

GENESIS = "0" * 64


class AuditRecord(BaseModel):
    seq: int
    at: str
    incident_id: str
    action: str
    actor: str
    actor_role: str
    detail: dict = Field(default_factory=dict)
    prev_hash: str
    signer: str
    fingerprint: str
    algorithm: str = SIGNATURE_ALGORITHM
    signature: str
    hash: str

    def signed_part(self) -> dict:
        return {
            "seq": self.seq, "at": self.at, "incident_id": self.incident_id, "action": self.action,
            "actor": self.actor, "actor_role": self.actor_role, "detail": self.detail,
            "prev_hash": self.prev_hash, "signer": self.signer,
        }

    def public(self) -> dict:
        data = self.model_dump()
        data["signature_bytes"] = len(base64.b64decode(self.signature))
        data["signature"] = self.signature[:32] + "…"
        return data


def _record_hash(payload: bytes, signature: bytes) -> str:
    return hashlib.sha3_256(payload + signature).hexdigest()


def plan_digest(incident_id: str, kind: str, plan) -> str:
    """Fingerprint of exactly what a human approves: the actions and their score."""
    body = {
        "incident_id": incident_id,
        "solution": kind,
        "actions": [action.id for action in plan.actions],
        "score": plan.evaluation.score,
    }
    return hashlib.sha3_256(canonical(body)).hexdigest()


class AuditTrail:
    def __init__(self):
        self.records: list[AuditRecord] = []
        self.public_keys: dict[str, bytes] = {}
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self.records = []

    def append(self, incident_id: str, action: str, actor: str, actor_role: str, identity: str, detail: dict | None = None) -> AuditRecord:
        key = signer(identity)
        with self._lock:
            self.public_keys[identity] = key.public_bytes
            body = {
                "seq": len(self.records) + 1,
                "at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "incident_id": incident_id, "action": action, "actor": actor, "actor_role": actor_role,
                "detail": detail or {}, "prev_hash": self.records[-1].hash if self.records else GENESIS,
                "signer": identity,
            }
            payload = canonical(body)
            signature = key.sign(payload)
            record = AuditRecord(
                **body, fingerprint=key.fingerprint,
                signature=base64.b64encode(signature).decode("ascii"),
                hash=_record_hash(payload, signature),
            )
            self.records.append(record)
            return record

    def for_incident(self, incident_id: str) -> list[AuditRecord]:
        return [record for record in self.records if record.incident_id == incident_id]

    def latest_plan(self, incident_id: str, kind: str) -> AuditRecord | None:
        return next((record for record in reversed(self.records)
                     if record.incident_id == incident_id and record.action == "Plan signed"
                     and record.detail.get("solution") == kind), None)

    def check_record(self, record: AuditRecord) -> str | None:
        public = self.public_keys.get(record.signer)
        if public is None:
            return "unknown signer"
        payload = canonical(record.signed_part())
        signature = base64.b64decode(record.signature)
        if not verify_signature(public, payload, signature):
            return "signature does not match the record (the record was changed)"
        if _record_hash(payload, signature) != record.hash:
            return "stored hash does not match"
        return None

    def verify(self, records: list[AuditRecord] | None = None) -> dict:
        records = self.records if records is None else records
        problems, previous = [], GENESIS
        for index, record in enumerate(records):
            if record.seq != index + 1:
                problems.append({"seq": record.seq, "reason": f"out of order: expected record #{index + 1}"})
            if record.prev_hash != previous:
                problems.append({"seq": record.seq, "reason": "chain broken: a record before it was changed, removed or reordered"})
            reason = self.check_record(record)
            if reason:
                problems.append({"seq": record.seq, "reason": reason})
            previous = record.hash
        return {
            "ok": not problems, "checked": len(records), "problems": problems,
            "algorithm": SIGNATURE_ALGORITHM,
            "summary": (f"All {len(records)} records are signed correctly and the chain is unbroken."
                        if not problems else f"{len(problems)} problem(s) found in {len(records)} records."),
        }

    def tamper_test(self) -> dict:
        """Change one record in a copy of the trail and show that verify() catches it."""
        if not self.records:
            return {"done": False, "message": "No records yet. Process a capture file first."}
        trail = copy.deepcopy(self.records)
        target = next((record for record in reversed(trail) if record.actor_role != "system"), trail[-1])
        if "solution" in target.detail and target.detail["solution"] in ("ai", "quantum"):
            before = target.detail["solution"]
            target.detail["solution"] = "quantum" if before == "ai" else "ai"
            change = f"record #{target.seq} ({target.action} by {target.actor}): solution {before} → {target.detail['solution']}"
        else:
            before = target.actor
            target.actor = "Someone else"
            change = f"record #{target.seq} ({target.action}): actor {before} → Someone else"
        result = self.verify(trail)
        return {"done": True, "changed": change, "result": result,
                "message": "The real trail was not changed; this test edits a copy."}
