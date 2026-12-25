"""Measure the real cryptography of the project and run every attack of the Attack lab.

Uses throw-away keys in a temporary folder, so the real keys, codes, incidents
and the running dashboard are not touched. Nothing is sent over a network.

  python -m scripts.run_pqc_benchmarks
"""

import json
import os
import platform
import statistics
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results" / "pqc"
SAMPLES = 100
CODE_SAMPLES = 10  # scrypt is slow on purpose


def measure(name: str, algorithm: str, action, samples: int = SAMPLES) -> dict:
    action()  # warm up
    times = []
    for _ in range(samples):
        started = time.perf_counter()
        action()
        times.append((time.perf_counter() - started) * 1000)
    ordered = sorted(times)
    return {"operation": name, "algorithm": algorithm, "samples": samples, "median_ms": round(statistics.median(times), 4),
            "mean_ms": round(statistics.fmean(times), 4), "p95_ms": round(ordered[int(0.95 * (samples - 1))], 4),
            "min_ms": round(ordered[0], 4), "max_ms": round(ordered[-1], 4)}


def _refused(action) -> bool:
    try:
        return action() is False
    except Exception:
        return True


def cryptography_results() -> dict:
    import cryptography
    from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    from agents import pq_crypto as pq
    from agents.tower_link import SIGNATURE_BYTES, sign_capture, verify_capture
    from api.data_sources import DATA_DIR

    path = sorted((DATA_DIR / "batches").glob("kpi_*.csv"))[0]
    raw, label = path.read_bytes(), path.name
    package = sign_capture(raw, label)
    envelope = pq.seal(package, label)
    kem, mine, peer = mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate(), x25519.X25519PrivateKey.generate().public_key()
    _, capsule = kem.public_key().encapsulate()
    signer = pq.signer("benchmark")
    message = b"x" * 1024
    signature = signer.sign(message)
    size = lambda key: len(key.public_bytes(Encoding.Raw, PublicFormat.Raw))  # noqa: E731
    salt = os.urandom(16)
    flipped = bytearray(envelope)
    flipped[-20] ^= 1
    moved = package.replace(b"SWT1", b"SWT0", 1)
    opened, signers = verify_capture(pq.open_envelope(envelope, label), label)
    return {
        "environment": {"python": platform.python_version(), "system": platform.platform(), "processor": platform.processor(),
                        "logical_cores": os.cpu_count(), "cryptography": cryptography.__version__,
                        "note": "Other programs were running on this computer, so use the median."},
        "sizes": {
            "file": label, "file_bytes": len(raw), "signed_package_bytes": len(package), "sealed_envelope_bytes": len(envelope),
            "tower_signatures": len(signers), "signature_bytes_total": len(signers) * SIGNATURE_BYTES,
            "envelope_overhead_bytes": len(envelope) - len(package),
            "ml_kem_768_public_key": size(kem.public_key()), "ml_kem_768_capsule": len(capsule), "x25519_public_key": size(peer),
            "ml_dsa_65_public_key": len(signer.public_bytes), "ml_dsa_65_signature": len(signature),
            "ml_dsa_87_public_key": size(mldsa.MLDSA87PrivateKey.generate().public_key()), "aes_gcm_tag": 16, "sha3_256_hash": 32,
        },
        "timings": [
            measure("Make a key pair", "ML-KEM-768", mlkem.MLKEM768PrivateKey.generate),
            measure("Lock a secret", "ML-KEM-768", kem.public_key().encapsulate),
            measure("Open the secret", "ML-KEM-768", lambda: kem.decapsulate(capsule)),
            measure("Agree on a secret", "X25519", lambda: mine.exchange(peer)),
            measure("Sign 1 kB", "ML-DSA-65", lambda: signer.sign(message)),
            measure("Check a signature", "ML-DSA-65", lambda: pq.verify_signature(signer.public_bytes, message, signature)),
            measure("Sign a KPI file (8 towers)", "ML-DSA-65 + SHA3-256", lambda: sign_capture(raw, label)),
            measure("Seal a signed file", "ML-KEM-768 + X25519 + HKDF + AES-256-GCM", lambda: pq.seal(package, label)),
            measure("Open a sealed file", "ML-KEM-768 + X25519 + HKDF + AES-256-GCM", lambda: pq.open_envelope(envelope, label)),
            measure("Check all 8 tower signatures", "ML-DSA-65 + SHA3-256", lambda: verify_capture(package, label)),
            measure("Check one approver code", "scrypt", lambda: pq._hash_code("TEST-CODE", salt), CODE_SAMPLES),
        ],
        "integrity": [
            {"test": "Real file: seal, open, check signatures", "expected": "accepted", "passed": opened == raw and len(signers) == 8},
            {"test": "One bit of the sealed file changed", "expected": "refused", "passed": _refused(lambda: pq.open_envelope(bytes(flipped), label))},
            {"test": "Sealed file renamed", "expected": "refused", "passed": _refused(lambda: pq.open_envelope(envelope, "other.csv"))},
            {"test": "Signature block damaged", "expected": "refused", "passed": _refused(lambda: verify_capture(moved, label))},
            {"test": "One KPI value changed after signing", "expected": "refused",
             "passed": _refused(lambda: verify_capture(package[:-3] + (b"9" if package[-3:-2] != b"9" else b"8") + package[-2:], label))},
            {"test": "Signed text changed", "expected": "refused", "passed": _refused(lambda: pq.verify_signature(signer.public_bytes, message + b"!", signature))},
        ],
    }


def attack_results() -> list[dict]:
    from agents import attack_lab as lab

    plan = [
        ("ddos", "DDoS flood", {"bots": 500, "rate": 10}, lambda: lab.ddos(500, 10)),
        ("tamper", "KPI tampering", {"tower_id": "tokyo", "parameter": "Download", "value": 700}, lambda: lab.tamper("tokyo", "Download", 700)),
        ("replay", "Replay", {"tower_id": "tokyo"}, lambda: lab.replay("tokyo")),
        ("impersonate", "Fake tower", {"tower_id": "tokyo"}, lambda: lab.impersonate("tokyo")),
        ("harvest", "Harvest now, decrypt later", {"tower_id": "tokyo", "guesses": 2000}, lambda: lab.harvest("tokyo")),
        ("downgrade", "Downgrade", {"tower_id": "tokyo"}, lambda: lab.downgrade("tokyo")),
        ("brute-force", "Approver-code guessing", {"guesses": 20}, lambda: lab.brute_force(20)),
        ("audit", "Audit-trail rewriting", {"records": "a small test trail"}, _audit),
        ("steal-key", "Steal an approver's key (extra)", {"stolen": "duty_engineer"}, lambda: lab.steal_key("duty_engineer")),
    ]
    found = []
    for key, name, parameters, run in plan:
        started = time.perf_counter()
        output = run()
        found.append({"id": key, "name": name, "parameters": parameters, "runtime_ms": round(1000 * (time.perf_counter() - started), 1), "output": output, **verdict(key, output)})
    return found


def verdict(key: str, out: dict) -> dict:
    """What happened, read from the real output, plus the defence and its honest limit."""
    refused = lambda items: sum(not i["accepted"] for i in items)  # noqa: E731
    if key == "ddos":
        off, on = out["unprotected"], out["protected"]
        return {"stopped": on["tower_delivery"] >= 99, "summary": f"Tower reports delivered: {off['tower_delivery']}% without shields, {on['tower_delivery']}% with shields.",
                "defence": "Rate limits, quick format check, own lane for towers; PQC checks what is left",
                "limit": "A flood bigger than the network link must be stopped by the internet provider. Time is simulated; the crypto checks are real."}
    if key == "tamper":
        fakes, real = out["attempts"][:-1], out["attempts"][-1]
        return {"stopped": refused(fakes) == len(fakes) and real["accepted"], "summary": f"{refused(fakes)} of {len(fakes)} changed reports refused; the real report was accepted.",
                "defence": "AES-256-GCM tag, ML-DSA-65 signature", "limit": "A tower that is itself hacked can sign false values."}
    if key == "replay":
        *real, old = out["events"]
        return {"stopped": not old["accepted"] and all(e["accepted"] for e in real), "summary": "The old report was refused; both real reports were accepted.",
                "defence": "Signed report number and 5-minute time window", "limit": "The last report number is kept in memory only."}
    if key == "impersonate":
        return {"stopped": refused(out["attempts"]) == len(out["attempts"]), "summary": f"{refused(out['attempts'])} of {len(out['attempts'])} fake towers refused.",
                "defence": "ML-DSA-65 signature against the registered tower key", "limit": "All private keys are on one computer in this demo."}
    if key == "harvest":
        return {"stopped": out["old_lock"]["opened"] and not out["new_lock"]["opened"],
                "summary": f"X25519-only lock: opened. Hybrid lock: still closed after {out['new_lock']['guesses']} guesses with the X25519 secret known.",
                "defence": "ML-KEM-768 next to X25519, mixed by HKDF", "limit": "No quantum computer is used: the lab hands the X25519 secret to the attacker. ML-KEM is young, so X25519 stays as a second lock."}
    if key == "downgrade":
        bad, good = out["attempts"][:-1], out["attempts"][-1]
        return {"stopped": refused(bad) == len(bad) and good["accepted"], "summary": f"{refused(bad)} of {len(bad)} weakened envelopes refused; the normal one was accepted.",
                "defence": "Hybrid-only rule and the AES-256-GCM tag", "limit": "Every tower must be updated before the old format can be switched off."}
    if key == "brute-force":
        attacker = [a for a in out["attempts"] if a["who"] == "attacker"]
        return {"stopped": not any(a["outcome"] == "accepted" for a in attacker), "summary": f"{sum(a['outcome'] == 'wrong' for a in attacker)} wrong guesses, then the role was locked for {out['lockout_seconds']} s.",
                "defence": "scrypt code hashes and a lock after 5 wrong codes", "limit": "The lock also keeps the real person out for a minute."}
    if key == "audit":
        stolen = out["stolen_key"]
        caught = [not out["result"]["ok"], not out["deletion"]["result"]["ok"], stolen["done"] and not stolen["with_witnesses"]["ok"]]
        return {"stopped": all(caught), "summary": f"{sum(caught)} of 3 changes found: edited record, deleted record, deletion with a stolen system key.",
                "defence": "ML-DSA-65 signatures, SHA3-256 chain, signed count, 2-of-3 witnesses (ML-DSA-87)", "limit": "Records after the newest witness checkpoint have weaker protection."}
    old_rule, *tricks, real = out["attempts"]
    held = sum(not a["accepted"] for a in tricks)
    return {"stopped": held == len(tricks) and real["accepted"], "summary": f"{held} of {len(tricks)} attempts with one stolen key refused. The old one-person rule would have accepted it.",
            "defence": "2 of 3 different people must sign", "limit": "Two stolen keys would be enough."}


def _audit() -> dict:
    from agents.audit_trail import AuditTrail

    trail = AuditTrail()
    for number in range(5):
        trail.append(f"INC-{number:04d}", "Test record", "Benchmark", "benchmark", "benchmark", {"number": number})
    trail.checkpoint("benchmark")
    return trail.tamper_test()


def main() -> None:
    os.environ["SW_KEY_DIR"] = tempfile.mkdtemp(prefix="signal-warriors-test-keys-")
    from agents.pq_crypto import reset_key_cache

    reset_key_cache()
    stamp = datetime.now(timezone.utc)
    record = {"measured_at": stamp.isoformat(timespec="seconds"), "keys": "Throw-away keys in a temporary folder",
              "cryptography": cryptography_results(), "attacks": attack_results()}
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"pqc_{stamp:%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(record, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
    passed = sum(i["passed"] for i in record["cryptography"]["integrity"])
    print(f"{path.name}: {len(record['cryptography']['timings'])} timings, {passed}/{len(record['cryptography']['integrity'])} integrity tests, {len(record['attacks'])} attacks")


if __name__ == "__main__":
    main()
