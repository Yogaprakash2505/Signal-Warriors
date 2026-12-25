"""Quantum-safe security endpoints: approver sign-in, signed audit trail,
the encrypted tower link and a timing benchmark."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from agents.pq_crypto import KEM_ALGORITHM, ROOT_ALGORITHM, SIGNATURE_ALGORITHM, benchmark, noc_keys, signer
from agents.quorum import QUORUM_THRESHOLD, ROOT_IDENTITY, WITNESS_THRESHOLD, WITNESSES, team_policy
from api.approver_auth import signed_in_role
from api.data_sources import TOWERS
from api.operations_routes import coordinator

router = APIRouter(prefix="/api/security")


class LoginRequest(BaseModel):
    role: str = Field(max_length=40)
    code: str = Field(max_length=20)


@router.post("/login")
def login(request: LoginRequest):
    role = signed_in_role(request.role, request.code)
    person = coordinator.team[role]
    key = signer(role)
    return {"role": role, "name": person["name"], "title": person["title"], "fingerprint": key.fingerprint}


@router.get("/keys")
def keys():
    identities = [("system", "HybridQuantumAI_5g6g_KPI_Prediction_routing agents", "Signs agent plans and automatic approvals")]
    identities += [(role, person["name"], person["title"]) for role, person in coordinator.team.items()]
    identities += [(tower_id, tower["name"], "Signs its own KPI samples") for tower_id, tower in TOWERS.items()]
    noc = noc_keys()
    return {
        "signature_algorithm": SIGNATURE_ALGORITHM,
        "kem_algorithm": KEM_ALGORITHM,
        "signers": [
            {"role": role, "name": name, "title": title, "fingerprint": signer(role).fingerprint,
             "public_key_bytes": len(signer(role).public_bytes), "algorithm": SIGNATURE_ALGORITHM, "age": signer(role).age()}
            for role, name, title in identities
        ] + [
            {"role": identity, "name": name, "title": title, "fingerprint": signer(identity, 87).fingerprint,
             "public_key_bytes": len(signer(identity, 87).public_bytes), "algorithm": ROOT_ALGORITHM,
             "age": signer(identity, 87).age()}
            for identity, name, title in [(ROOT_IDENTITY, "Enrolment root", "Signs the 2-of-3 approval group (long-lived)")]
            + [(w, {"witness-noc": "Witness: NOC"}.get(w, w.replace("witness-", "Witness: ").title()), "Signs audit checkpoints (2 of 3 needed)") for w in WITNESSES]
        ],
        "noc": {"fingerprint": noc.fingerprint, "public_key_bytes": noc.public_size},
    }


@router.get("/quorum")
def quorum():
    """The 2-of-3 approval group, the witness checkpoints and how old each key is."""
    policy, _ = team_policy(coordinator.team)
    checkpoints = [item.public() for item in reversed(coordinator.audit.checkpoints[-8:])]
    return {
        "policy": policy.public(),
        "rule": f"{QUORUM_THRESHOLD} of {len(policy.members)}",
        "witnesses": {"names": list(WITNESSES), "threshold": WITNESS_THRESHOLD, "algorithm": ROOT_ALGORITHM},
        "checkpoints": checkpoints,
        "records": len(coordinator.audit.records),
    }


@router.get("/audit")
def audit(incident_id: str | None = None):
    records = coordinator.audit.for_incident(incident_id) if incident_id else coordinator.audit.records
    return [record.public() for record in reversed(records)]


@router.post("/audit/verify")
def verify_audit():
    return coordinator.audit.verify()


@router.post("/audit/tamper-test")
def tamper_test():
    return coordinator.audit.tamper_test()


@router.get("/link")
def link():
    noc = noc_keys()
    transfers = [
        {"file": item.file, "processed_at": item.processed_at, **item.transfer.model_dump()}
        for item in reversed(coordinator.processed) if item.transfer
    ]
    return {"algorithm": KEM_ALGORITHM, "noc_fingerprint": noc.fingerprint, "noc_public_key_bytes": noc.public_size,
            "transfers": transfers[:20]}


@router.get("/benchmark")
def crypto_benchmark():
    return benchmark()
