"""Signed, hash-chained audit trail.

Every agent plan and every human action becomes one record. Each record is
signed with the actor's ML-DSA-65 key (FIPS 204) and holds the hash of the
record before it, so changing, removing or reordering a record breaks the check
in verify(). A signed head (record count + newest hash) is renewed with every
record, so deleting records from the end is caught too. "Start over" does not
clear the trail; it adds a record saying who did it.

The trail and its head are kept in memory, like the rest of the demo. In a real
system the head would also be sent to a separate machine, because someone who
controls this server could put back an older trail together with its older head.
"""

import base64
import copy
import hashlib
import threading
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from agents.pq_crypto import SIGNATURE_ALGORITHM, canonical, signer, verify_signature

GENESIS = "0" * 64
HEAD_IDENTITY = "system"
HEAD_CONTEXT = b"signal-warriors/audit-head/v1"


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
    """Fingerprint of the whole plan a human approves: actions, score, steps, reasons and every other field."""
    body = {"incident_id": incident_id, "solution": kind, "plan": plan.model_dump(mode="json")}
    return hashlib.sha3_256(canonical(body)).hexdigest()


class TrailHead(BaseModel):
    """Signed note of how many records exist and which one is newest."""
    count: int
    last_hash: str
    fingerprint: str
    signature: str = ""

    def signed_part(self) -> bytes:
        return canonical({"count": self.count, "last_hash": self.last_hash})


class AuditTrail:
    def __init__(self):
        self.records: list[AuditRecord] = []
        self.head: TrailHead | None = None
        self.public_keys: dict[str, tuple[str, bytes]] = {}  # key fingerprint -> (owner, public key)
        self._lock = threading.Lock()

    def append(self, incident_id: str, action: str, actor: str, actor_role: str, identity: str, detail: dict | None = None) -> AuditRecord:
        key, head_key = signer(identity), signer(HEAD_IDENTITY)
        with self._lock:
            for known in (key, head_key):
                self.public_keys[known.fingerprint] = (known.identity, known.public_bytes)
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
            head = TrailHead(count=record.seq, last_hash=record.hash, fingerprint=head_key.fingerprint)
            head.signature = base64.b64encode(head_key.sign(head.signed_part(), HEAD_CONTEXT)).decode("ascii")
            self.records.append(record)
            self.head = head
            return record

    def for_incident(self, incident_id: str) -> list[AuditRecord]:
        return [record for record in self.records if record.incident_id == incident_id]

    def latest_plan(self, incident_id: str, kind: str) -> AuditRecord | None:
        return next((record for record in reversed(self.records)
                     if record.incident_id == incident_id and record.action == "Plan signed"
                     and record.detail.get("solution") == kind), None)

    def check_record(self, record: AuditRecord) -> str | None:
        owner, public = self.public_keys.get(record.fingerprint, (None, b""))
        if owner != record.signer:
            return "unknown signer"
        payload = canonical(record.signed_part())
        signature = base64.b64decode(record.signature)
        if not verify_signature(public, payload, signature):
            return "signature does not match the record (the record was changed)"
        if _record_hash(payload, signature) != record.hash:
            return "stored hash does not match"
        return None

    def _check_head(self, records: list[AuditRecord], head: TrailHead | None) -> str | None:
        """The chain alone cannot show that the newest records are gone, so compare with the signed head."""
        if head is None:
            return "the signed record count is missing" if records else None
        owner, public = self.public_keys.get(head.fingerprint, (None, b""))
        if owner != HEAD_IDENTITY or not verify_signature(
                public, head.signed_part(), base64.b64decode(head.signature), HEAD_CONTEXT):
            return "the signed record count was changed"
        if len(records) < head.count:
            return f"{head.count - len(records)} record(s) deleted: {head.count} were signed, {len(records)} are left"
        if len(records) > head.count or records[-1].hash != head.last_hash:
            return "the newest record is not the one that was signed last"
        return None

    def verify(self, records: list[AuditRecord] | None = None) -> dict:
        with self._lock:
            records, head = list(self.records if records is None else records), self.head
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
        reason = self._check_head(records, head)
        if reason:
            problems.append({"seq": head.count if head else len(records), "reason": reason})
        return {
            "ok": not problems, "checked": len(records), "problems": problems,
            "algorithm": SIGNATURE_ALGORITHM,
            "summary": (f"All {len(records)} records are signed correctly, the chain is unbroken and none are missing."
                        if not problems else f"{len(problems)} problem(s) found in {len(records)} records."),
        }

    def tamper_test(self) -> dict:
        """On copies of the trail: change one record, then delete the newest one. verify() must catch both."""
        with self._lock:
            trail = copy.deepcopy(self.records)
        if not trail:
            return {"done": False, "message": "No records yet. Process a capture file first."}
        shortened = trail[:-1]
        deletion = {"changed": f"record #{trail[-1].seq} ({trail[-1].action}) deleted from the end",
                    "result": self.verify(copy.deepcopy(shortened))}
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
        return {"done": True, "changed": change, "result": result, "deletion": deletion,
                "message": "The real trail was not changed; this test edits a copy."}
