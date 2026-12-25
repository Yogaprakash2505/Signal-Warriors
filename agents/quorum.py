"""Group (quorum) signatures: 2-of-3 approvals and witness checkpoints.

Idea taken from threshold ML-DSA research (the "Freshet" note): no single
person or key should be able to approve a risky change, or rewrite history,
on their own.

What is REAL here (standard FIPS 204 signatures from the `cryptography`
package):

* Approval group. A high-severity plan needs votes from any 2 of 3 people
  (NOC shift manager, duty engineer, RF engineer). Each vote is a normal
  ML-DSA-65 signature. A certificate is the list of votes; it counts only if
  2 different members of the group signed the same incident, solution and plan
  fingerprint.
* Root-signed group. Which keys belong to the group, and how many votes are
  needed, is written in a policy signed by a long-lived ML-DSA-87 root key.
  A key that is not in the signed policy is never counted.
* Bound votes. Every vote is signed with the context
  "signal-warriors/quorum-vote/v1|<incident id>", so a vote for one incident
  can never be reused for another.
* Witness checkpoints. Three ML-DSA-87 witness keys sign the audit trail's
  record count and newest hash every 15-minute window. A checkpoint counts if
  2 of 3 witnesses signed it. Someone who steals the system key can no longer
  delete records quietly.

What is NOT real: true threshold ML-DSA, where the shares combine into ONE
standard signature, is still research and no audited library offers it. The
Attack lab shows it as a clearly labelled simulation; here we use a list of
signatures, which gives the same security rule (2 of 3) at a larger size.

In this demo all keys sit on one server (data/keys/). In a real network each
person's key and each witness key would live on a separate device or HSM.
"""

import base64
import hashlib
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from agents.pq_crypto import ROOT_ALGORITHM, SIGNATURE_ALGORITHM, canonical, fingerprint, signer, verify_signature

ROOT_IDENTITY = "root-enrolment"
ROOT_CONTEXT = b"signal-warriors/quorum-policy/v1"
VOTE_CONTEXT = b"signal-warriors/quorum-vote/v1|"
CHECKPOINT_CONTEXT = b"signal-warriors/audit-checkpoint/v1"
QUORUM_MEMBERS = ("noc_shift_manager", "duty_engineer", "rf_engineer")
QUORUM_THRESHOLD = 2
WITNESSES = ("witness-noc", "witness-regional", "witness-security")
WITNESS_THRESHOLD = 2
SIGNATURE_BYTES = {65: 3309, 87: 4627}
# From the Freshet note (simulated benchmarks, 25 signers): one threshold
# signature versus a list of 17 normal signatures.
FRESHET_N25 = {"signers": 25, "needed": 17, "threshold_cert_bytes": 3357, "list_cert_bytes": 56259}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def vote_context(incident_id: str) -> bytes:
    return VOTE_CONTEXT + incident_id.encode()[:200]


def vote_message(incident_id: str, solution: str, plan_digest: str) -> bytes:
    return canonical({"incident_id": incident_id, "decision": "approve", "solution": solution, "plan_digest": plan_digest})


# ---- policy ----------------------------------------------------------------
class Member(BaseModel):
    role: str
    name: str
    fingerprint: str
    public_key: str  # base64


class QuorumPolicy(BaseModel):
    """Who is in the approval group and how many votes are needed, signed by the ML-DSA-87 root."""
    name: str = "High-severity change board"
    threshold: int
    members: list[Member]
    root_fingerprint: str
    root_algorithm: str = ROOT_ALGORITHM
    vote_algorithm: str = SIGNATURE_ALGORITHM
    signature: str = ""

    def signed_part(self) -> bytes:
        return canonical({"name": self.name, "threshold": self.threshold,
                          "members": [m.model_dump() for m in self.members]})

    def public(self) -> dict:
        data = self.model_dump()
        for member in data["members"]:
            member["public_key"] = member["public_key"][:24] + "…"
        data["signature_bytes"] = len(base64.b64decode(self.signature)) if self.signature else 0
        data["signature"] = self.signature[:32] + "…"
        return data


def make_policy(members: list[tuple[str, str, bytes]], threshold: int, root, name: str = "High-severity change board") -> QuorumPolicy:
    """members: (role, display name, ML-DSA-65 public key). root: any object with sign() and fingerprint (ML-DSA-87)."""
    policy = QuorumPolicy(
        name=name, threshold=threshold, root_fingerprint=root.fingerprint,
        members=[Member(role=role, name=person, fingerprint=fingerprint(public), public_key=base64.b64encode(public).decode())
                 for role, person, public in members],
    )
    policy.signature = base64.b64encode(root.sign(policy.signed_part(), ROOT_CONTEXT)).decode()
    return policy


def policy_ok(policy: QuorumPolicy, root_public: bytes) -> bool:
    return (fingerprint(root_public) == policy.root_fingerprint
            and verify_signature(root_public, policy.signed_part(), base64.b64decode(policy.signature), ROOT_CONTEXT, level=87))


def team_policy(team: dict) -> tuple[QuorumPolicy, bytes]:
    """The real approval group of this NOC, signed by the root key in data/keys/."""
    root = signer(ROOT_IDENTITY, 87)
    members = [(role, team[role]["name"], signer(role).public_bytes) for role in QUORUM_MEMBERS]
    return make_policy(members, QUORUM_THRESHOLD, root), root.public_bytes


# ---- votes and the certificate ----------------------------------------------
class Vote(BaseModel):
    role: str
    name: str
    fingerprint: str
    solution: str
    plan_digest: str
    signature: str  # base64 ML-DSA-65 signature
    at: str = Field(default_factory=_now)

    def public(self) -> dict:
        data = self.model_dump()
        data["signature_bytes"] = len(base64.b64decode(self.signature))
        data["signature"] = self.signature[:24] + "…"
        return data


def cast_vote(key, role: str, name: str, incident_id: str, solution: str, plan_digest: str) -> Vote:
    """key: any object with sign(message, context) and fingerprint."""
    signature = key.sign(vote_message(incident_id, solution, plan_digest), vote_context(incident_id))
    return Vote(role=role, name=name, fingerprint=key.fingerprint, solution=solution, plan_digest=plan_digest,
                signature=base64.b64encode(signature).decode())


def check_certificate(policy: QuorumPolicy, root_public: bytes, incident_id: str, solution: str,
                      plan_digest: str, votes: list[Vote]) -> dict:
    """Check every vote against the root-signed policy. Returns each check so the UI can show it."""
    checks = []
    root_ok = policy_ok(policy, root_public)
    checks.append({"check": "Group policy", "algorithm": ROOT_ALGORITHM, "ok": root_ok,
                   "detail": (f"The list of {len(policy.members)} members and the rule '{policy.threshold} of {len(policy.members)}' "
                              f"are signed by the root key {policy.root_fingerprint}.") if root_ok else
                             "The group policy is not signed by the registered root key, so no vote can be trusted."})
    members = {m.fingerprint: m for m in policy.members}
    message = vote_message(incident_id, solution, plan_digest)
    counted: list[str] = []
    for vote in votes:
        member = members.get(vote.fingerprint)
        if not root_ok:
            ok, detail = False, "Not checked: the group policy failed."
        elif member is None:
            ok, detail = False, f"Key {vote.fingerprint} is not one of the {len(policy.members)} keys the root signed. Vote ignored."
        elif member.role != vote.role:
            ok, detail = False, f"The vote says it is from {vote.role}, but key {vote.fingerprint} belongs to {member.role}."
        elif vote.solution != solution or vote.plan_digest != plan_digest:
            ok, detail = False, "This vote is for a different plan (its plan fingerprint does not match)."
        elif not verify_signature(base64.b64decode(member.public_key), message, base64.b64decode(vote.signature),
                                  vote_context(incident_id)):
            ok, detail = False, (f"The ML-DSA-65 signature does not fit {member.name}'s key for {incident_id}. "
                                 "It was made for another incident or another plan, or it was changed.")
        elif member.role in counted:
            ok, detail = False, f"{member.name} already voted. The same person counts only once."
        else:
            ok, detail = True, f"Real ML-DSA-65 signature by {member.name} ({member.fingerprint}) for {incident_id}."
            counted.append(member.role)
        checks.append({"check": f"Vote from {vote.name}", "algorithm": SIGNATURE_ALGORITHM, "ok": ok, "detail": detail,
                       "role": vote.role, "fingerprint": vote.fingerprint})
    enough = root_ok and len(counted) >= policy.threshold
    checks.append({"check": "Enough different people", "algorithm": f"{policy.threshold} of {len(policy.members)}", "ok": enough,
                   "detail": f"{len(counted)} valid vote(s) from different members; {policy.threshold} needed."})
    return {"ok": enough, "valid": len(counted), "needed": policy.threshold, "signers": counted, "checks": checks,
            "certificate_bytes": sum(len(base64.b64decode(v.signature)) for v in votes)}


# ---- witness checkpoints ---------------------------------------------------
class Checkpoint(BaseModel):
    """2-of-3 witnesses sign how many audit records exist and which one is newest."""
    count: int
    last_hash: str
    at: str
    window: str = ""
    signatures: dict[str, str] = Field(default_factory=dict)  # witness identity -> base64 ML-DSA-87

    def signed_part(self) -> bytes:
        return canonical({"count": self.count, "last_hash": self.last_hash, "at": self.at, "window": self.window})

    def public(self) -> dict:
        return {"count": self.count, "last_hash": self.last_hash[:16] + "…", "at": self.at, "window": self.window,
                "witnesses": sorted(self.signatures), "signature_bytes": sum(len(base64.b64decode(s)) for s in self.signatures.values())}


def witness_keys() -> dict[str, tuple[str, bytes]]:
    return {identity: (signer(identity, 87).fingerprint, signer(identity, 87).public_bytes) for identity in WITNESSES}


def make_checkpoint(count: int, last_hash: str, window: str = "", witnesses=WITNESSES) -> Checkpoint:
    checkpoint = Checkpoint(count=count, last_hash=last_hash, at=_now(), window=window)
    for identity in witnesses:
        checkpoint.signatures[identity] = base64.b64encode(
            signer(identity, 87).sign(checkpoint.signed_part(), CHECKPOINT_CONTEXT)).decode()
    return checkpoint


def checkpoint_witnesses(checkpoint: Checkpoint, keys: dict[str, tuple[str, bytes]]) -> list[str]:
    """The witnesses whose signature on the checkpoint is valid."""
    good = []
    for identity, signature in checkpoint.signatures.items():
        if identity in keys and verify_signature(keys[identity][1], checkpoint.signed_part(),
                                                 base64.b64decode(signature), CHECKPOINT_CONTEXT, level=87):
            good.append(identity)
    return good


def digest_short(data: bytes) -> str:
    return hashlib.sha3_256(data).hexdigest()[:16]
