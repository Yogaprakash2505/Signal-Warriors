"""Post-quantum cryptography for HybridQuantumAI_5g6g_KPI_Prediction_routing.

Two NIST standards from August 2024, both from the `cryptography` package
(OpenSSL underneath):

* ML-DSA-65 (FIPS 204) signs every agent plan and every human decision, so
  the audit trail cannot be changed without the change being detected. Each
  tower also signs its own KPI samples (agents/tower_link.py).
* ML-DSA-87 (FIPS 204, the strongest level) is used for the few long-lived
  "root" keys: the enrolment root that vouches for the 2-of-3 approval group
  and the three audit witnesses (agents/quorum.py).
* ML-KEM-768 (FIPS 203), combined with X25519, protects the 15-minute KPI
  files on their way from a tower to the network operations centre (NOC).
  Using both is the "hybrid" approach recommended during the migration: the
  link stays safe if either of the two methods is ever broken.

Private keys and the approver codes live in data/keys/ (ignored by git) and
are created on first use. Set SW_KEY_DIR to keep them somewhere else.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from functools import lru_cache
from pathlib import Path

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from api.data_sources import DATA_DIR

SIGNATURE_ALGORITHM = "ML-DSA-65 (FIPS 204)"
ROOT_ALGORITHM = "ML-DSA-87 (FIPS 204)"
WINDOW_SECONDS = 15 * 60
ROTATE_AFTER_WINDOWS = 1024  # about 10.7 days of 15-minute windows; the Freshet note renews keys at this limit
KEM_ALGORITHM = "ML-KEM-768 (FIPS 203) + X25519, AES-256-GCM"
SIGN_CONTEXT = b"signal-warriors/audit/v1"
ENVELOPE_MAGIC = b"SWQ1"
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 60


def key_dir() -> Path:
    path = Path(os.environ.get("SW_KEY_DIR") or DATA_DIR / "keys")
    path.mkdir(parents=True, exist_ok=True)
    return path


def fingerprint(public_bytes: bytes) -> str:
    digest = hashlib.sha3_256(public_bytes).hexdigest()[:16]
    return ":".join(digest[i:i + 4] for i in range(0, 16, 4))


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _secret_file(path: Path, size: int) -> bytes:
    """Read a raw private-key seed, creating it the first time."""
    if path.exists():
        data = path.read_bytes()
        if len(data) != size:
            raise ValueError(f"{path.name} is damaged (expected {size} bytes).")
        return data
    data = secrets.token_bytes(size)
    path.write_bytes(data)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return data


# ---- signing identities (ML-DSA-65, roots ML-DSA-87) -----------------------
_LEVELS = {
    65: (mldsa.MLDSA65PrivateKey, mldsa.MLDSA65PublicKey),
    87: (mldsa.MLDSA87PrivateKey, mldsa.MLDSA87PublicKey),
}


class Signer:
    def __init__(self, identity: str, level: int = 65):
        self.identity = identity
        self.level = level
        path = key_dir() / f"{identity}.mldsa{level}.key"
        seed = _secret_file(path, 32)
        self._private = _LEVELS[level][0].from_seed_bytes(seed)
        self.public_bytes = self._private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.fingerprint = fingerprint(self.public_bytes)
        self.algorithm = ROOT_ALGORITHM if level == 87 else SIGNATURE_ALGORITHM
        try:
            self.created = path.stat().st_mtime
        except OSError:
            self.created = time.time()
        self.uses = 0  # signatures made since the API started

    def sign(self, message: bytes, context: bytes = SIGN_CONTEXT) -> bytes:
        self.uses += 1
        return self._private.sign(message, context)

    def age(self) -> dict:
        """How old the key is, counted in 15-minute windows, and whether it is due to be renewed."""
        windows = int(max(0.0, time.time() - self.created) // WINDOW_SECONDS)
        return {"windows": windows, "limit": ROTATE_AFTER_WINDOWS, "days": round(windows * WINDOW_SECONDS / 86400, 1),
                "used_pct": min(100, round(100 * windows / ROTATE_AFTER_WINDOWS)),
                "rotate_due": windows >= ROTATE_AFTER_WINDOWS, "signatures_this_run": self.uses}


_signers: dict[tuple[str, int], Signer] = {}
_signer_lock = threading.Lock()


def signer(identity: str, level: int = 65) -> Signer:
    with _signer_lock:
        if (identity, level) not in _signers:
            _signers[(identity, level)] = Signer(identity, level)
        return _signers[(identity, level)]


def verify_signature(public_bytes: bytes, message: bytes, signature: bytes, context: bytes = SIGN_CONTEXT,
                     level: int = 65) -> bool:
    try:
        _LEVELS[level][1].from_public_bytes(public_bytes).verify(signature, message, context)
        return True
    except (InvalidSignature, ValueError):
        return False


def canonical(record: dict) -> bytes:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def reset_key_cache() -> None:
    """Forget loaded keys (used by tests that switch SW_KEY_DIR)."""
    with _signer_lock:
        _signers.clear()
    noc_keys.cache_clear()
    _approver_store.cache_clear()


# ---- approver codes ------------------------------------------------------
def _hash_code(code: str, salt: bytes) -> bytes:
    normalised = code.strip().upper().replace("-", "").replace(" ", "")
    return hashlib.scrypt(normalised.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def _new_code() -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


class ApproverStore:
    """One secret code per team role. Only scrypt hashes are kept for checking.

    The first start also writes the plain codes to approver_codes.txt so the
    demo operator can hand them out; delete that file afterwards.
    """

    def __init__(self, roles: dict[str, dict]):
        self.roles = roles
        self.path = key_dir() / "approvers.json"
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()
        stored = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        missing = [role for role in roles if role not in stored]
        if missing:
            codes = {}
            for role in missing:
                code, salt = _new_code(), secrets.token_bytes(16)
                stored[role] = {"salt": salt.hex(), "hash": _hash_code(code, salt).hex()}
                codes[role] = code
            self.path.write_text(json.dumps(stored, indent=2), encoding="utf-8")
            with (key_dir() / "approver_codes.txt").open("a", encoding="utf-8") as handle:
                handle.write("HybridQuantumAI_5g6g_KPI_Prediction_routing approver codes (demo). Hand each person their code, then delete this file.\n")
                for role, code in codes.items():
                    person = roles[role]
                    handle.write(f"{role:20} {person['name']:16} {person['title']:32} {code}\n")
        self.stored = stored

    def check(self, role: str, code: str) -> None:
        """Raise PermissionError unless `code` belongs to `role`."""
        if role not in self.roles or role not in self.stored:
            raise PermissionError("Unknown team member.")
        with self._lock:
            now = time.monotonic()
            recent = [at for at in self._failures.get(role, []) if now - at < LOCKOUT_SECONDS]
            self._failures[role] = recent
            if len(recent) >= MAX_FAILED_LOGINS:
                raise PermissionError(f"Too many wrong codes. Try again in {LOCKOUT_SECONDS} seconds.")
        entry = self.stored[role]
        if not hmac.compare_digest(_hash_code(code or "", bytes.fromhex(entry["salt"])), bytes.fromhex(entry["hash"])):
            with self._lock:
                self._failures.setdefault(role, []).append(time.monotonic())
            raise PermissionError("Wrong approver code.")
        with self._lock:
            self._failures.pop(role, None)


@lru_cache(maxsize=1)
def _approver_store(roles_json: str) -> ApproverStore:
    return ApproverStore(json.loads(roles_json))


def approver_store(roles: dict[str, dict]) -> ApproverStore:
    return _approver_store(json.dumps(roles, sort_keys=True))


# ---- hybrid key encapsulation (ML-KEM-768 + X25519) -----------------------
class NocKeys:
    def __init__(self):
        folder = key_dir()
        self.mlkem = mlkem.MLKEM768PrivateKey.from_seed_bytes(_secret_file(folder / "noc.mlkem768.key", 64))
        self.x25519 = x25519.X25519PrivateKey.from_private_bytes(_secret_file(folder / "noc.x25519.key", 32))
        self.mlkem_public = self.mlkem.public_key()
        self.x25519_public = self.x25519.public_key()
        public = self.mlkem_public.public_bytes(Encoding.Raw, PublicFormat.Raw) + self.x25519_public.public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.public_size = len(public)
        self.fingerprint = fingerprint(public)


@lru_cache(maxsize=1)
def noc_keys() -> NocKeys:
    return NocKeys()


def _derive_key(mlkem_secret: bytes, x25519_secret: bytes, ephemeral: bytes, kem_ciphertext: bytes, label: bytes) -> bytes:
    # Both shared secrets feed one KDF, bound to the exact ciphertexts sent.
    return HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None,
        info=b"signal-warriors/kpi-link/v1|" + label + b"|" + ephemeral + kem_ciphertext,
    ).derive(mlkem_secret + x25519_secret)


def seal(data: bytes, label: str, keys: NocKeys | None = None) -> bytes:
    """Encrypt `data` for the NOC, as a tower would before sending it."""
    keys = keys or noc_keys()
    mlkem_secret, kem_ciphertext = keys.mlkem_public.encapsulate()
    ephemeral_key = x25519.X25519PrivateKey.generate()
    ephemeral = ephemeral_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    x25519_secret = ephemeral_key.exchange(keys.x25519_public)
    key = _derive_key(mlkem_secret, x25519_secret, ephemeral, kem_ciphertext, label.encode())
    nonce = secrets.token_bytes(12)
    return ENVELOPE_MAGIC + ephemeral + kem_ciphertext + nonce + AESGCM(key).encrypt(nonce, data, label.encode())


def open_envelope(envelope: bytes, label: str, keys: NocKeys | None = None) -> bytes:
    """Decrypt at the NOC. Raises ValueError if anything was changed on the way."""
    keys = keys or noc_keys()
    header = len(ENVELOPE_MAGIC)
    if envelope[:header] != ENVELOPE_MAGIC or len(envelope) < header + 32 + 1088 + 12 + 16:
        raise ValueError("Not a HybridQuantumAI_5g6g_KPI_Prediction_routing KPI envelope.")
    ephemeral = envelope[header:header + 32]
    kem_ciphertext = envelope[header + 32:header + 32 + 1088]
    nonce = envelope[header + 1120:header + 1132]
    body = envelope[header + 1132:]
    try:
        mlkem_secret = keys.mlkem.decapsulate(kem_ciphertext)
        x25519_secret = keys.x25519.exchange(x25519.X25519PublicKey.from_public_bytes(ephemeral))
        key = _derive_key(mlkem_secret, x25519_secret, ephemeral, kem_ciphertext, label.encode())
        return AESGCM(key).decrypt(nonce, body, label.encode())
    except (InvalidTag, ValueError) as exc:
        raise ValueError("The KPI file failed its integrity check: it was changed or sent to the wrong receiver.") from exc


# ---- benchmark for the security page -------------------------------------
def _time_ms(fn, repeat: int) -> float:
    started = time.perf_counter()
    for _ in range(repeat):
        fn()
    return round((time.perf_counter() - started) * 1000 / repeat, 3)


@lru_cache(maxsize=1)
def benchmark(repeat: int = 50) -> list[dict]:
    """Measure today's methods next to their post-quantum replacements on this computer."""
    from cryptography.hazmat.primitives.asymmetric import ed25519

    message = b"x" * 256
    x_key, x_peer = x25519.X25519PrivateKey.generate(), x25519.X25519PrivateKey.generate().public_key()
    k_key = mlkem.MLKEM768PrivateKey.generate()
    _, k_ct = k_key.public_key().encapsulate()
    e_key = ed25519.Ed25519PrivateKey.generate()
    e_sig = e_key.sign(message)
    d_key = mldsa.MLDSA65PrivateKey.generate()
    d_sig = d_key.sign(message)
    raw = lambda key: len(key.public_bytes(Encoding.Raw, PublicFormat.Raw))  # noqa: E731
    def row(job, algorithm, safe, public, sent, first, first_ms, second, second_ms):
        return {"job": job, "algorithm": algorithm, "quantum_safe": safe, "public_key_bytes": public,
                "sent_bytes": sent, "first_step": first, "first_ms": first_ms, "second_step": second, "second_ms": second_ms}

    return [
        row("Key exchange", "X25519 (elliptic curve, used today)", False, raw(x_key.public_key()), 32,
            "make key pair", _time_ms(x25519.X25519PrivateKey.generate, repeat),
            "agree on a key", _time_ms(lambda: x_key.exchange(x_peer), repeat)),
        row("Key exchange", "ML-KEM-768 (FIPS 203)", True, raw(k_key.public_key()), len(k_ct),
            "make key pair", _time_ms(mlkem.MLKEM768PrivateKey.generate, repeat),
            "agree on a key", _time_ms(lambda: k_key.decapsulate(k_ct), repeat)),
        row("Signature", "Ed25519 (elliptic curve, used today)", False, raw(e_key.public_key()), len(e_sig),
            "sign", _time_ms(lambda: e_key.sign(message), repeat),
            "verify", _time_ms(lambda: e_key.public_key().verify(e_sig, message), repeat)),
        row("Signature", "ML-DSA-65 (FIPS 204)", True, raw(d_key.public_key()), len(d_sig),
            "sign", _time_ms(lambda: d_key.sign(message), repeat),
            "verify", _time_ms(lambda: d_key.public_key().verify(d_sig, message), repeat)),
    ]
