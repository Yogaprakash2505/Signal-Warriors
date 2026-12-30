"""Attack lab: real attacks on a copy of the tower-to-NOC link, and what stops each one.

Every check below runs the project's real cryptography (ML-KEM-768 + X25519,
AES-256-GCM, ML-DSA-65, SHA3-256, scrypt). The lab works on its own copy of
the link: it never changes incidents, the audit trail, key files or approver
codes. Attackers get keys that live only in memory.

A KPI report travels like this:

    tower:  report (tower, sequence number, time, 8 KPI values)
            -> signed by the tower (ML-DSA-65)
            -> sealed for the NOC (ML-KEM-768 + X25519 -> AES-256-GCM)
    NOC:    gateway -> rate limit -> quick check -> open the seal
            -> check the tower's signature -> check it is new (not a replay)

Honest limits: the DDoS run uses a virtual clock and a gateway that can serve
250 requests per second, so a laptop can show the effect in a second. The
crypto checks inside that run are real.
"""

import base64
import csv
import hashlib
import json
import random
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from agents.kpi_catalog import KPI_BY_KEY, KPI_KEYS
from agents.kpi_model import judge, model
from agents.pq_crypto import (
    CODE_ALPHABET, ENVELOPE_MAGIC, LOCKOUT_SECONDS, MAX_FAILED_LOGINS, ApproverStore,
    _derive_key, _hash_code, _new_code, canonical, fingerprint, noc_keys, open_envelope, seal,
    signer, verify_signature,
)
from api.data_sources import TOWERS

KPI_NAMES = tuple(KPI_KEYS)
LAB_CONTEXT = b"signal-warriors/lab-report/v1"
REPORT_MAGIC = b"SWR1"
CLASSICAL_MAGIC = b"SWQ0"  # what a downgraded, classical-only envelope would carry
LABEL = "lab/kpi-report"
FRESH_SECONDS = 300
HEALTHY = {key: round(entry["mean"], 2) for key, entry in model()["window"].items()}  # a normal window
DEMO_ROWS = 100
ENVELOPE_OVERHEAD = len(ENVELOPE_MAGIC) + 32 + 1088 + 12 + 16


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)


def _short(data: bytes, size: int = 16) -> str:
    return data.hex()[:size]


@lru_cache(maxsize=8)
def tower_kpis(tower_id: str) -> dict:
    """The location's worst demo window, so an attacker has a real problem to hide."""
    tower = TOWERS[tower_id]
    try:
        with tower["file"].open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))[-DEMO_ROWS:]
        readings = [{name: float(row[name]) for name in KPI_NAMES} for row in rows]
        return max(readings, key=lambda kpis: judge(kpis)["risk"])
    except (OSError, KeyError, ValueError):
        return dict(HEALTHY)


def tower_name(tower_id: str) -> str:
    return TOWERS[tower_id]["name"] if tower_id in TOWERS else tower_id


# ---- report format ---------------------------------------------------------
def make_report(tower_id: str, seq: int, sent_at: datetime, kpis: dict) -> dict:
    return {"tower_id": tower_id, "seq": seq, "sent_at": sent_at.isoformat(), "kpis": kpis}


def pack(report: dict, signature: bytes) -> bytes:
    body = canonical(report)
    return REPORT_MAGIC + len(body).to_bytes(2, "big") + body + signature


def unpack(inner: bytes) -> tuple[dict, bytes, bytes]:
    if inner[:4] != REPORT_MAGIC or len(inner) < 6:
        raise ValueError("Not a KPI report.")
    size = int.from_bytes(inner[4:6], "big")
    body = inner[6:6 + size]
    return json.loads(body), body, inner[6 + size:]


def tower_sends(report: dict) -> bytes:
    """What a real tower does: sign with its own key, then seal for the NOC."""
    signature = signer(report["tower_id"]).sign(canonical(report), LAB_CONTEXT)
    return seal(pack(report, signature), LABEL)


def seal_classical(data: bytes) -> bytes:
    """An envelope locked with X25519 only, as most systems do today (for comparison)."""
    noc = noc_keys()
    ephemeral_key = x25519.X25519PrivateKey.generate()
    ephemeral = ephemeral_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    key = _classical_key(ephemeral_key.exchange(noc.x25519_public), ephemeral)
    nonce = secrets.token_bytes(12)
    return CLASSICAL_MAGIC + ephemeral + nonce + AESGCM(key).encrypt(nonce, data, LABEL.encode())


def _classical_key(shared: bytes, ephemeral: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=b"signal-warriors/classical-only/v0|" + ephemeral).derive(shared)


# ---- the NOC gateway -------------------------------------------------------
class Gateway:
    """The NOC's front door: cheap checks first, the expensive quantum-safe checks last."""

    def __init__(self):
        self.last_seq: dict[str, int] = {}

    def quick_check(self, envelope: bytes) -> str | None:
        if envelope[:4] == CLASSICAL_MAGIC:
            return "Refused: classical-only lock (X25519 alone). Policy accepts only the hybrid ML-KEM-768 + X25519 lock."
        if envelope[:4] != ENVELOPE_MAGIC:
            return "Refused: not a KPI envelope (wrong first bytes)."
        if not ENVELOPE_OVERHEAD + 100 <= len(envelope) <= ENVELOPE_OVERHEAD + 6000:
            return "Refused: wrong size for a KPI report."
        return None

    def inspect(self, envelope: bytes, now: datetime | None = None, remember: bool = True) -> dict:
        """Run every check in order and stop at the first failure."""
        now = now or _now()
        checks = []

        def step(name, algorithm, ok, detail, ms):
            checks.append({"check": name, "algorithm": algorithm, "ok": ok, "detail": detail, "ms": ms})
            return ok

        started = time.perf_counter()
        problem = self.quick_check(envelope)
        if not step("Quick check", "size and format, no crypto", problem is None,
                    problem or f"Looks like a hybrid KPI envelope ({len(envelope):,} bytes).", _ms(started)):
            return self._result(checks, None)

        started = time.perf_counter()
        try:
            inner = open_envelope(envelope, LABEL)
        except ValueError:
            step("Open the lock", "ML-KEM-768 + X25519 -> AES-256-GCM", False,
                 "The AES-GCM tag does not match: the bytes were changed on the way, or the file was not locked for this NOC.",
                 _ms(started))
            return self._result(checks, None)
        step("Open the lock", "ML-KEM-768 + X25519 -> AES-256-GCM", True,
             "Both secrets agreed and the AES-GCM tag matches, so not one byte changed on the way.", _ms(started))

        started = time.perf_counter()
        try:
            report, body, signature = unpack(inner)
        except ValueError as exc:
            step("Read the report", "format", False, str(exc), _ms(started))
            return self._result(checks, None)
        tower_id = report.get("tower_id")
        if tower_id not in TOWERS:
            step("Check the signature", "ML-DSA-65", False,
                 f"Unknown tower '{tower_id}'. Only the 4 registered towers have a key.", _ms(started))
            return self._result(checks, report)
        registered = signer(tower_id)
        ok = verify_signature(registered.public_bytes, body, signature, LAB_CONTEXT)
        step("Check the signature", "ML-DSA-65", ok,
             f"Signed by {tower_name(tower_id)}'s registered key {registered.fingerprint}." if ok else
             f"The signature does not fit {tower_name(tower_id)}'s registered key {registered.fingerprint}, "
             f"or the report changed after signing (SHA3-256 of the report: {hashlib.sha3_256(body).hexdigest()[:16]}).",
             _ms(started))
        if not ok:
            return self._result(checks, report)

        started = time.perf_counter()
        last = self.last_seq.get(tower_id, 0)
        age = (now - datetime.fromisoformat(report["sent_at"])).total_seconds()
        if report["seq"] <= last:
            fresh, detail = False, f"Replay: report number {report['seq']} was already used. The newest one from this tower is {last}."
        elif abs(age) > FRESH_SECONDS:
            fresh, detail = False, f"Too old: sent {age / 60:.0f} minutes ago. Reports must arrive within {FRESH_SECONDS // 60} minutes."
        else:
            fresh, detail = True, f"Report number {report['seq']} is new (last was {last}) and {max(age, 0):.0f} s old."
        step("Check it is new", "signed number and time", fresh, detail, _ms(started))
        if fresh and remember:
            self.last_seq[tower_id] = report["seq"]
        return self._result(checks, report)

    @staticmethod
    def _result(checks, report):
        failed = next((c for c in checks if not c["ok"]), None)
        return {"accepted": failed is None, "blocked_by": failed["check"] if failed else None,
                "checks": checks, "report": report}


def _health(kpis: dict) -> dict:
    result = judge(kpis)
    return {"severity": result["severity"], "risk": result["risk"],
            "problems": [KPI_BY_KEY[key].label for key in result["bad_kpis"]]}


# ---- walkthrough: how one report is locked --------------------------------
def _masked(data: bytes) -> str:
    """Show only the first 4 bytes of a secret."""
    return data[:4].hex() + "…"


def _value_span(body: bytes, name: str) -> tuple[int, int]:
    """Where `"name":value` sits inside the canonical report."""
    start = body.index(f'"{name}":'.encode())
    end = start
    while end < len(body) and body[end:end + 1] not in (b",", b"}"):
        end += 1
    return start, end


def encryption_walkthrough(tower_id: str) -> dict:
    """Lock one real report step by step, keep every in-between value, and open it again."""
    kpis = tower_kpis(tower_id)
    report = make_report(tower_id, 42, _now(), kpis)
    body = canonical(report)
    timings = {}

    started = time.perf_counter()
    digest = hashlib.sha3_256(body).digest()
    timings["hash"] = _ms(started)
    nudged = dict(report, kpis=dict(kpis, Signal=kpis["Signal"] + 0.1))
    digest_nudged = hashlib.sha3_256(canonical(nudged)).digest()
    changed_bits = sum(bin(a ^ b).count("1") for a, b in zip(digest, digest_nudged))

    tower = signer(tower_id)
    started = time.perf_counter()
    signature = tower.sign(body, LAB_CONTEXT)
    timings["sign"] = _ms(started)
    inner = pack(report, signature)

    noc = noc_keys()
    started = time.perf_counter()
    mlkem_secret, capsule = noc.mlkem_public.encapsulate()
    timings["mlkem"] = _ms(started)
    started = time.perf_counter()
    ephemeral_key = x25519.X25519PrivateKey.generate()
    ephemeral = ephemeral_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    x_secret = ephemeral_key.exchange(noc.x25519_public)
    timings["x25519"] = _ms(started)
    started = time.perf_counter()
    key = _derive_key(mlkem_secret, x_secret, ephemeral, capsule, LABEL.encode())
    timings["hkdf"] = _ms(started)
    nonce = secrets.token_bytes(12)
    started = time.perf_counter()
    sealed = AESGCM(key).encrypt(nonce, inner, LABEL.encode())
    timings["aes"] = _ms(started)
    ciphertext, tag = sealed[:-16], sealed[-16:]
    envelope = ENVELOPE_MAGIC + ephemeral + capsule + nonce + sealed

    started = time.perf_counter()
    opened = Gateway().inspect(envelope)  # the NOC opens it with its private keys
    timings["open"] = _ms(started)

    values = []
    for name in KPI_NAMES:
        start, end = _value_span(body, name)
        a, b = 6 + start, 6 + end  # offset inside `inner`, which AES-GCM encrypts byte for byte
        values.append({"name": name, "value": kpis[name], "plain": body[start:end].decode(),
                       "plain_hex": inner[a:b].hex(), "cipher_hex": ciphertext[a:b].hex(),
                       "offset": len(ENVELOPE_MAGIC) + 32 + 1088 + 12 + a})
    return {
        "tower": tower_name(tower_id), "kpis": kpis, "report_text": body.decode(),
        "report_bytes": len(body),
        "hash": {"hex": digest.hex(), "nudged_hex": digest_nudged.hex(), "changed_bits": changed_bits},
        "signature": {"bytes": len(signature), "preview": signature[:40].hex(), "fingerprint": tower.fingerprint,
                      "public_key_bytes": len(tower.public_bytes)},
        "mlkem": {"public_key_bytes": len(noc.mlkem_public.public_bytes(Encoding.Raw, PublicFormat.Raw)),
                  "capsule_bytes": len(capsule), "capsule_preview": capsule[:40].hex(), "secret": _masked(mlkem_secret)},
        "x25519": {"ephemeral_hex": ephemeral.hex(), "secret": _masked(x_secret)},
        "key": _masked(key), "nonce": nonce.hex(),
        "ciphertext": {"bytes": len(ciphertext), "preview": ciphertext[:48].hex(), "plain_preview": inner[:48].hex()},
        "tag": tag.hex(), "values": values,
        "envelope": {"bytes": len(envelope), "parts": [
            {"name": "Label", "bytes": 4}, {"name": "X25519 public part", "bytes": 32},
            {"name": "ML-KEM-768 capsule", "bytes": len(capsule)}, {"name": "Nonce", "bytes": 12},
            {"name": "Encrypted report + signature", "bytes": len(ciphertext)}, {"name": "AES-GCM tag", "bytes": 16}]},
        "opened": {"accepted": opened["accepted"], "checks": opened["checks"]},
        "timings_ms": timings,
    }


# ---- scenario: change a value ----------------------------------------------
def problem_keys(tower_id: str) -> list[str]:
    """The values an attacker must change to make this location look healthy."""
    return judge(tower_kpis(tower_id))["bad_kpis"]


def tamper(tower_id: str, parameter: str, value: float, more: dict[str, float] | None = None) -> dict:
    """Change one value, or several with `more`, and try to get the report past the NOC."""
    gateway = Gateway()
    gateway.last_seq[tower_id] = 41
    original_kpis = tower_kpis(tower_id)
    report = make_report(tower_id, 42, _now(), original_kpis)
    envelope = tower_sends(report)
    new_values = {parameter: float(value), **{k: float(v) for k, v in (more or {}).items() if k != parameter}}
    changed = dict(original_kpis, **new_values)
    set_text = ", ".join(f"{k} to {v:g}" for k, v in new_values.items())
    fake = dict(report, kpis=changed)
    attacker = mldsa.MLDSA65PrivateKey.generate()
    attacker_fp = fingerprint(attacker.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))

    flipped = bytearray(envelope)
    span = _value_span(canonical(report), parameter)
    position = ENVELOPE_OVERHEAD - 16 + 6 + span[1] - 1  # the last digit of the chosen value, still encrypted
    flipped[position] ^= 0x5A
    tower_signature = signer(tower_id).sign(canonical(report), LAB_CONTEXT)
    original_hash = hashlib.sha3_256(canonical(report)).hexdigest()
    changed_hash = hashlib.sha3_256(canonical(fake)).hexdigest()
    attempts = [
        {"id": "wire", "title": "Change the bytes on the way",
         "how": f"The attacker sits on the backhaul. The report is locked, so they cannot read {parameter}. But the format is "
                f"public, so they know which byte holds its last digit (byte {position:,}) and change it "
                f"({flipped[position] ^ 0x5A:02x} -> {flipped[position]:02x}).",
         **gateway.inspect(bytes(flipped), remember=False)},
        {"id": "keep_signature", "title": "Change the value, keep the tower's signature",
         "how": f"Suppose the attacker could read the report. They set {set_text}, keep the tower's signature "
                "and lock it again with the NOC's public key (anyone can do that).",
         "hash_before": original_hash[:32], "hash_after": changed_hash[:32],
         **gateway.inspect(seal(pack(fake, tower_signature), LABEL), remember=False)},
        {"id": "own_key", "title": "Change the value and sign it with their own key",
         "how": f"The attacker signs the changed report with their own ML-DSA-65 key ({attacker_fp}) "
                f"instead of {tower_name(tower_id)}'s key ({signer(tower_id).fingerprint}).",
         **gateway.inspect(seal(pack(fake, attacker.sign(canonical(fake), LAB_CONTEXT)), LABEL), remember=False)},
        {"id": "genuine", "title": "Control: the real, unchanged report",
         "how": f"The same report straight from {tower_name(tower_id)}, nothing changed.",
         **gateway.inspect(envelope)},
    ]
    for attempt in attempts:
        attempt.pop("report", None)
    return {
        "tower": tower_name(tower_id), "parameter": parameter,
        "original_value": original_kpis[parameter], "new_value": float(value),
        "changes": [{"parameter": k, "before": original_kpis[k], "after": v} for k, v in new_values.items()],
        "health_before": _health(original_kpis), "health_after": _health(changed),
        "attempts": attempts, "envelope_bytes": len(envelope), "flipped_at": position,
    }


# ---- scenario: replay an old report ----------------------------------------
def replay(tower_id: str) -> dict:
    gateway = Gateway()
    start = _now() - timedelta(minutes=21)
    old = make_report(tower_id, 41, start, HEALTHY)
    old_envelope = tower_sends(old)
    new = make_report(tower_id, 42, start + timedelta(minutes=15), tower_kpis(tower_id))
    events = []
    for minute, label, who, envelope, now in [
        (0, "Tower sends report 41 (healthy). The attacker records a copy.", "tower", old_envelope, start),
        (15, "Tower sends report 42 (the real, current values).", "tower", tower_sends(new), start + timedelta(minutes=15)),
        (21, "Attacker sends the recorded report 41 again, to hide the problem.", "attacker", old_envelope, _now()),
    ]:
        result = gateway.inspect(envelope, now)
        report = result.pop("report") or {}
        events.append({"minute": minute, "what": label, "who": who, "seq": report.get("seq"),
                       "health": _health(report["kpis"]) if report.get("kpis") else None, **result})
    return {"tower": tower_name(tower_id), "events": events,
            "without_check": _health(HEALTHY), "real_state": _health(tower_kpis(tower_id))}


# ---- scenario: pretend to be a tower ---------------------------------------
def impersonate(tower_id: str) -> dict:
    gateway = Gateway()
    attacker = mldsa.MLDSA65PrivateKey.generate()
    attacker_fp = fingerprint(attacker.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
    attempts = []
    for title, claimed in [(f"Claims to be {tower_name(tower_id)}", tower_id), ("Claims to be a new 'Tower 99'", "tower-99")]:
        fake = make_report(claimed, 99, _now(), HEALTHY)
        envelope = seal(pack(fake, attacker.sign(canonical(fake), LAB_CONTEXT)), LABEL)
        result = gateway.inspect(envelope, remember=False)
        result.pop("report", None)
        attempts.append({"title": title, **result})
    return {"tower": tower_name(tower_id), "attacker_fingerprint": attacker_fp,
            "registered_fingerprint": signer(tower_id).fingerprint, "attempts": attempts}


# ---- scenario: harvest now, decrypt later ----------------------------------
def harvest(tower_id: str, guesses: int = 2000) -> dict:
    report = make_report(tower_id, 42, _now(), tower_kpis(tower_id))
    inner = pack(report, signer(tower_id).sign(canonical(report), LAB_CONTEXT))
    noc = noc_keys()

    # Old lock (X25519 only). A future quantum computer runs Shor's algorithm and gets the X25519 secret.
    old = seal_classical(inner)
    started = time.perf_counter()
    ephemeral, nonce, body = old[4:36], old[36:48], old[48:]
    shared = noc.x25519.exchange(x25519.X25519PublicKey.from_public_bytes(ephemeral))  # stands in for Shor
    opened = AESGCM(_classical_key(shared, ephemeral)).decrypt(nonce, body, LABEL.encode())
    stolen = unpack(opened)[0]
    old_ms = _ms(started)

    # Hybrid lock. The attacker gets the X25519 secret the same way, but also needs the ML-KEM-768 secret.
    new = seal(inner, LABEL)
    h = len(ENVELOPE_MAGIC)
    ephemeral, kem_ct, nonce, body = new[h:h + 32], new[h + 32:h + 1120], new[h + 1120:h + 1132], new[h + 1132:]
    shared = noc.x25519.exchange(x25519.X25519PublicKey.from_public_bytes(ephemeral))
    started, opened_new = time.perf_counter(), 0
    for _ in range(guesses):
        key = _derive_key(secrets.token_bytes(32), shared, ephemeral, kem_ct, LABEL.encode())
        try:
            AESGCM(key).decrypt(nonce, body, LABEL.encode())
            opened_new += 1
        except InvalidTag:
            pass
    return {
        "tower": tower_name(tower_id), "recorded_bytes": {"old": len(old), "new": len(new)},
        "old_lock": {"opened": True, "ms": old_ms, "stolen_kpis": stolen["kpis"], "tower_id": stolen["tower_id"]},
        "new_lock": {"opened": opened_new > 0, "guesses": guesses, "ms": _ms(started),
                     "space": "2²⁵⁶ possible ML-KEM secrets", "x25519_known": True},
    }


# ---- scenario: downgrade ---------------------------------------------------
def downgrade(tower_id: str) -> dict:
    gateway = Gateway()
    report = make_report(tower_id, 42, _now(), tower_kpis(tower_id))
    inner = pack(report, signer(tower_id).sign(canonical(report), LAB_CONTEXT))
    attempts = []
    for title, how, envelope in [
        ("Ask for the old lock", "The attacker makes the tower use the classical X25519-only lock, which a future quantum computer can open.", seal_classical(inner)),
        ("Remove the ML-KEM part", "The attacker cuts the 1,088-byte ML-KEM capsule out of a hybrid envelope.", (lambda e: e[:36] + e[36 + 1088:])(seal(inner, LABEL))),
        ("Control: normal hybrid lock", "The tower uses ML-KEM-768 + X25519 as usual.", seal(inner, LABEL)),
    ]:
        result = gateway.inspect(envelope, remember=False)
        result.pop("report", None)
        attempts.append({"title": title, "how": how, "bytes": len(envelope), **result})
    return {"tower": tower_name(tower_id), "attempts": attempts}


# ---- scenario: guess the sign-in code --------------------------------------
def brute_force(guesses: int = 30) -> dict:
    """Uses the real ApproverStore.check() on a throw-away role kept in memory."""
    role = "lab_target"
    code, salt = _new_code(), secrets.token_bytes(16)
    store = ApproverStore.__new__(ApproverStore)
    store.roles = {role: {"name": "Lab target", "title": "Test role"}}
    store.stored = {role: {"salt": salt.hex(), "hash": _hash_code(code, salt).hex()}}
    store._failures, store._lock, store.path = {}, threading.Lock(), None
    attempts = []
    for number in range(1, guesses + 2):
        real_person = number == guesses + 1
        guess = code if real_person else "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        started = time.perf_counter()
        try:
            store.check(role, guess)
            outcome, detail = "accepted", "Signed in."
        except PermissionError as exc:
            detail = str(exc)
            outcome = "locked" if "Too many" in detail else "wrong"
        attempts.append({"n": number, "who": "real person, right code" if real_person else "attacker",
                         "outcome": outcome, "detail": detail, "ms": _ms(started)})
    codes = len(CODE_ALPHABET) ** 8
    per_year = MAX_FAILED_LOGINS * (365 * 24 * 3600 / LOCKOUT_SECONDS)
    return {"attempts": attempts, "possible_codes": codes, "tries_per_year": int(per_year),
            "years_for_half": round(codes / 2 / per_year), "lockout_seconds": LOCKOUT_SECONDS,
            "max_failed": MAX_FAILED_LOGINS}


# ---- scenario: steal one approver's key ------------------------------------
class _LabKey:
    """An in-memory key for the lab, so the real approver keys are never touched."""

    def __init__(self, level: int = 65):
        self._key = (mldsa.MLDSA87PrivateKey if level == 87 else mldsa.MLDSA65PrivateKey).generate()
        self.public_bytes = self._key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.fingerprint = fingerprint(self.public_bytes)

    def sign(self, message: bytes, context: bytes) -> bytes:
        return self._key.sign(message, context)


def steal_key(stolen: str = "duty_engineer") -> dict:
    """The attacker has one approver's key and code. Can they approve a risky plan?"""
    from agents.quorum import FRESHET_N25, QUORUM_MEMBERS, SIGNATURE_BYTES, cast_vote, check_certificate, make_policy

    names = {"noc_shift_manager": "Meera (shift manager)", "duty_engineer": "Arjun (duty engineer)",
             "rf_engineer": "Kavya (RF engineer)"}
    if stolen not in names:
        stolen = "duty_engineer"
    root = _LabKey(87)
    keys = {role: _LabKey() for role in QUORUM_MEMBERS}
    attacker = _LabKey()
    members = [(role, names[role], keys[role].public_bytes) for role in QUORUM_MEMBERS]
    group = make_policy(members, 2, root)
    single = make_policy(members, 1, root, name="Old rule: one approver")

    incident, solution = "INC-0042", "quantum"
    plan = hashlib.sha3_256(b"INC-0042|quantum|tilt -2, power +1, reroute backhaul").hexdigest()
    bad_plan = hashlib.sha3_256(b"INC-0042|quantum|switch off sector 3 (attacker's plan)").hexdigest()
    honest = [role for role in QUORUM_MEMBERS if role != stolen]
    vote = lambda role, key=None, inc=incident, digest=plan: cast_vote(  # noqa: E731
        key or keys[role], role, names[role], inc, solution, digest)

    def attempt(title, how, policy, votes, digest=plan, who=None):
        started = time.perf_counter()
        result = check_certificate(policy, root.public_bytes, incident, solution, digest, votes)
        return {"title": title, "how": how, "accepted": result["ok"], "valid": result["valid"], "needed": result["needed"],
                "checks": result["checks"], "ms": _ms(started), "bytes": result["certificate_bytes"],
                "voters": who or [v.role for v in votes]}

    forged = vote(honest[1], key=attacker)  # attacker's own key, claiming to be another member
    attempts = [
        attempt("Old rule: one approver is enough",
                f"Before this change one person approved high-severity plans. The attacker signs with {names[stolen]}'s stolen key.",
                single, [vote(stolen)]),
        attempt("Approve with the stolen key alone",
                "Same attack under the new rule: any 2 of 3 different people must sign.", group, [vote(stolen)]),
        attempt("Sign twice with the stolen key",
                "The attacker sends two votes, both made with the stolen key, hoping they count as two.",
                group, [vote(stolen), vote(stolen)]),
        attempt("Add a vote from their own key",
                f"The attacker makes a second vote with their own ML-DSA-65 key ({attacker.fingerprint}) and labels it "
                f"as {names[honest[1]]}.", group, [vote(stolen), forged]),
        attempt("Reuse a real vote from another incident",
                f"{names[honest[0]]} really approved INC-0007 last week. The attacker copies that signed vote into INC-0042.",
                group, [vote(stolen), vote(honest[0], inc="INC-0007")]),
        attempt("Swap the plan after a real vote",
                f"{names[honest[0]]} signed the real plan. The attacker swaps in their own plan, signs it with the stolen key "
                f"and edits {names[honest[0]].split()[0]}'s vote to point at the new plan.",
                group, [vote(stolen, digest=bad_plan), vote(honest[0]).model_copy(update={"plan_digest": bad_plan})],
                digest=bad_plan),
        attempt("Control: two real people approve",
                f"{names[honest[0]]} and {names[honest[1]]} each sign the real plan on their own devices.",
                group, [vote(honest[0]), vote(honest[1])]),
    ]
    sig = SIGNATURE_BYTES[65]
    return {
        "stolen": stolen, "stolen_name": names[stolen], "members": [{"role": r, "name": names[r], "fingerprint": keys[r].fingerprint}
                                                                     for r in QUORUM_MEMBERS],
        "attacker_fingerprint": attacker.fingerprint, "root_fingerprint": root.fingerprint,
        "policy": {"threshold": 2, "members": 3, "root_algorithm": "ML-DSA-87", "root_signature_bytes": len(base64.b64decode(group.signature))},
        "attempts": attempts,
        "sizes": {
            "real_list": {"label": "Today (real): list of 2 ML-DSA-65 signatures", "bytes": 2 * sig},
            "threshold_sim": {"label": "Threshold ML-DSA (simulated): one signature", "bytes": sig},
            "freshet_n25": FRESHET_N25,
        },
        "simulated_note": ("Threshold ML-DSA, where shares combine into one standard signature, is research (the Freshet note) "
                           "and is not in any audited library yet. The size comparison and the 'shares combine' picture are a "
                           "simulation. Every check in the list above is real ML-DSA-65 / ML-DSA-87."),
    }


# ---- scenario: DDoS flood --------------------------------------------------
TICK = 0.1
SECONDS = 10
CAPACITY = 250          # requests per second the demo gateway can serve
QUEUE_LIMIT = 400       # requests that can wait; more are dropped
BOT_BURST, BOT_RATE = 2, 1.0          # per unknown address
PUBLIC_BURST, PUBLIC_RATE = 40, 40.0  # all unknown addresses together
TOWER_BURST, TOWER_RATE = 3, 2.0      # per registered tower address


class Bucket:
    __slots__ = ("tokens", "rate", "burst", "at")

    def __init__(self, burst, rate):
        self.tokens, self.rate, self.burst, self.at = float(burst), rate, burst, 0.0

    def take(self, now) -> bool:
        self.tokens = min(self.burst, self.tokens + (now - self.at) * self.rate)
        self.at = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def _flood(bots: int, rate: int, protected: bool, seed: int) -> dict:
    rng = random.Random(seed)
    gateway = Gateway()
    start = _now()
    tower_ids = list(TOWERS)
    seqs = {t: 0 for t in tower_ids}
    bot_buckets: dict[int, Bucket] = {}
    public = Bucket(PUBLIC_BURST, PUBLIC_RATE)
    tower_buckets = {t: Bucket(TOWER_BURST, TOWER_RATE) for t in tower_ids}
    queue: deque = deque()
    ticks, log = [], []
    totals = dict(bot_sent=0, tower_sent=0, rate_limited=0, quick_dropped=0, overloaded=0,
                  crypto_rejected=0, accepted=0, tower_lost=0, real_checks=0)
    real_ms, delays = 0.0, []
    carry = 0.0
    lookalike_body = ENVELOPE_OVERHEAD + 700

    def note(t, kind, text):
        if len(log) < 600:
            log.append({"t": round(t, 1), "kind": kind, "text": text})

    for index in range(int(SECONDS / TICK)):
        now = index * TICK
        tick = dict(t=round(now, 1), bot_sent=0, tower_sent=0, rate_limited=0, quick_dropped=0,
                    overloaded=0, crypto_rejected=0, accepted=0, tower_lost=0)
        arrivals = []
        carry += bots * rate * TICK
        count, carry = int(carry), carry - int(carry)
        for _ in range(count):
            arrivals.append(("bot", rng.randrange(bots), now + rng.random() * TICK))
        if index % 10 == 0:  # each tower sends one report per (virtual) second
            for tower_id in tower_ids:
                arrivals.append(("tower", tower_id, now + rng.random() * TICK))
        arrivals.sort(key=lambda item: item[2])

        for kind, who, at in arrivals:
            tick[f"{kind}_sent"] += 1
            if protected:
                if kind == "bot":
                    bucket = bot_buckets.setdefault(who, Bucket(BOT_BURST, BOT_RATE))
                    allowed = bucket.take(at) and public.take(at)
                else:
                    allowed = tower_buckets[who].take(at)
                if not allowed:
                    tick["rate_limited"] += 1
                    if tick["rate_limited"] == 1:
                        note(at, "rate", f"Address 10.66.{who // 250}.{who % 250} is sending too fast: dropped at the edge, no crypto spent."
                             if kind == "bot" else f"{tower_name(who)} over its limit.")
                    continue
            if kind == "bot":
                junk = rng.random() < 0.6
                envelope = secrets.token_bytes(rng.randrange(40, 400)) if junk else ENVELOPE_MAGIC + secrets.token_bytes(lookalike_body)
                if protected and gateway.quick_check(envelope):
                    tick["quick_dropped"] += 1
                    if tick["quick_dropped"] == 1:
                        note(at, "quick", f"{len(envelope)} random bytes are not a KPI envelope: dropped by the quick check.")
                    continue
            else:
                seqs[who] += 1
                envelope = tower_sends(make_report(who, seqs[who], start + timedelta(seconds=at), tower_kpis(who)))
            if len(queue) >= QUEUE_LIMIT:
                tick["overloaded"] += 1
                if kind == "tower":
                    tick["tower_lost"] += 1
                    note(at, "lost", f"{tower_name(who)}'s report {seqs[who]} was LOST: the server queue is full.")
                continue
            # registered towers skip the line when protection is on
            (queue.appendleft if protected and kind == "tower" else queue.append)((kind, who, at, envelope))

        served = 0
        while queue and served < CAPACITY * TICK:
            kind, who, at, envelope = queue.popleft()
            served += 1
            started = time.perf_counter()
            result = gateway.inspect(envelope, start + timedelta(seconds=now + TICK))
            real_ms += (time.perf_counter() - started) * 1000
            totals["real_checks"] += 1
            if result["accepted"] and kind == "tower":
                tick["accepted"] += 1
                delays.append((now + TICK - at) * 1000)
                if tick["accepted"] == 1 and index % 10 == 0:
                    note(now, "ok", f"{tower_name(who)}'s report passed all checks after {(now + TICK - at) * 1000:.0f} ms.")
            else:
                tick["crypto_rejected"] += 1
                if tick["crypto_rejected"] == 1:
                    failed = next(c for c in result["checks"] if not c["ok"])
                    note(now, "crypto", f"{failed['check']} -> {failed['detail']}")
        tick["queue"] = len(queue)
        for key in totals:
            if key in tick:
                totals[key] += tick[key]
        ticks.append(tick)

    totals["tower_lost"] += sum(1 for item in queue if item[0] == "tower")
    totals["tower_stuck"] = sum(1 for item in queue if item[0] == "tower")
    return {
        "protected": protected, "ticks": ticks, "log": log, "totals": totals,
        "tower_delay_ms": round(sum(delays) / len(delays)) if delays else None,
        "tower_delivery": round(100 * totals["accepted"] / totals["tower_sent"]) if totals["tower_sent"] else 0,
        "real_crypto_ms": round(real_ms, 1),
    }


_flood_lock = threading.Lock()


def ddos(bots: int, rate: int) -> dict:
    """Run the same flood twice: without and with the defences."""
    if not _flood_lock.acquire(blocking=False):
        raise RuntimeError("Another flood test is still running. Try again in a moment.")
    try:
        seed = secrets.randbits(32)
        started = time.perf_counter()
        unprotected = _flood(bots, rate, False, seed)
        protected = _flood(bots, rate, True, seed)
        return {
            "bots": bots, "rate_per_bot": rate, "seconds": SECONDS, "tick": TICK,
            "capacity": CAPACITY, "queue_limit": QUEUE_LIMIT,
            "limits": {"per_address": BOT_RATE, "all_unknown": PUBLIC_RATE, "per_tower": TOWER_RATE},
            "unprotected": unprotected, "protected": protected, "run_ms": _ms(started),
        }
    finally:
        _flood_lock.release()
