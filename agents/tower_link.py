"""Proves which tower sent each KPI sample.

Encryption alone cannot do this: anyone who knows the NOC's public key could
seal a file. So every tower also signs its own rows with its own ML-DSA-65
key (FIPS 204) before the file is encrypted, and the NOC checks each
signature against the key registered for that tower. The signature covers the
file name, the tower and the column names, so rows cannot be moved to another
file, tower or column.

Package = "SWT1" | number of towers | (id length, id, signature) per tower | CSV

In this demo both ends run on one computer, so the tower keys sit in the same
key folder. In a real network each private key would stay inside its tower.
A capture file may hold fewer towers than usual, so the list of towers that
signed is reported with every transfer.
"""

import hashlib

from agents.pq_crypto import canonical, signer, verify_signature
from api.data_sources import TOWERS

PACKAGE_MAGIC = b"SWT1"
TOWER_CONTEXT = b"signal-warriors/tower-data/v1"
SIGNATURE_BYTES = 3309  # ML-DSA-65


def _tower_rows(raw: bytes, label: str) -> tuple[bytes, dict[str, list[bytes]]]:
    """The header line, and each tower's own lines in file order."""
    if b'"' in raw:  # quoting could make this split differ from the CSV reader's
        raise ValueError(f"{label} contains quoted values, which capture files must not use.")
    lines = [line for line in raw.splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"{label} has no rows.")
    header = lines[0]
    columns = header.split(b",")
    if columns.count(b"tower_id") != 1:
        raise ValueError(f"{label} is missing columns: tower_id")
    position = columns.index(b"tower_id")
    rows: dict[str, list[bytes]] = {}
    for line in lines[1:]:
        cells = line.split(b",")
        if len(cells) != len(columns):
            raise ValueError(f"{label} has a row with the wrong number of values.")
        rows.setdefault(cells[position].decode("utf-8", "replace"), []).append(line)
    unknown = set(rows) - set(TOWERS)
    if unknown:
        raise ValueError(f"{label} has unknown tower IDs: {', '.join(sorted(unknown))}")
    return header, rows


def _message(label: str, tower_id: str, header: bytes, lines: list[bytes]) -> bytes:
    return canonical({
        "file": label, "tower_id": tower_id,
        "rows_sha3_256": hashlib.sha3_256(b"\n".join([header, *lines])).hexdigest(),
    })


def sign_capture(raw: bytes, label: str) -> bytes:
    """Tower side: every tower in the file signs its own rows."""
    header, rows = _tower_rows(raw, label)
    package = PACKAGE_MAGIC + bytes([len(rows)])
    for tower_id, lines in rows.items():
        name = tower_id.encode()
        package += bytes([len(name)]) + name + signer(tower_id).sign(_message(label, tower_id, header, lines), TOWER_CONTEXT)
    return package + raw


def verify_capture(package: bytes, label: str) -> tuple[bytes, list[str]]:
    """NOC side: return the CSV and the towers that signed it, or raise ValueError."""
    if package[:4] != PACKAGE_MAGIC or len(package) < 5:
        raise ValueError(f"{label} is not signed by the towers.")
    signatures, position = {}, 5
    for _ in range(package[4]):
        size = package[position] if position < len(package) else 0
        name = package[position + 1:position + 1 + size]
        position += 1 + size
        signatures[name.decode("utf-8", "replace")] = package[position:position + SIGNATURE_BYTES]
        position += SIGNATURE_BYTES
    raw = package[position:]
    header, rows = _tower_rows(raw, label)
    if set(signatures) != set(rows):
        raise ValueError(f"{label} is refused: its signatures do not match the towers in the file.")
    for tower_id, lines in rows.items():
        public = signer(tower_id).public_bytes  # the key registered for this tower
        if not verify_signature(public, _message(label, tower_id, header, lines), signatures[tower_id], TOWER_CONTEXT):
            raise ValueError(f"{label} is refused: the data for {TOWERS[tower_id]['name']} was not signed by that tower.")
    return raw, sorted(rows)
