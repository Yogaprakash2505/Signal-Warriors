"""Where results live. Existing files are never overwritten.

results/quantum_benchmarks/
  protocol.json, inventory.json, summary.json, summary.csv
  shots_256|512|1024/run_manifest.json
  shots_NNN/<goal>/<sheet>/<backend>/qNN/<run>.json   everything about the run, with raw counts
  shots_NNN/<goal>/<sheet>/<backend>/qNN/<run>.csv    one row per measured answer
  references/<goal>/<sheet>/qNN.json                  problem, exact answer, greedy rule, AI plan
  scenes/<goal>/<sheet>/qNN.json                      the network data behind a problem, for the live goal demo
  ibm_jobs/                                           submitted IBM jobs and what is pending
"""

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results" / "quantum_benchmarks"
VOLATILE = {"started_at", "timing", "learning", "counts", "result", "status", "versions", "circuit", "bias_fields", "ibm"}


def run_dir(record: dict, root: Path = ROOT) -> Path:
    return root / f"shots_{record['shots']}" / record["goal"] / record["dataset"] / record["backend"] / f"q{record['qubits']:02d}"


def run_name(record: dict) -> str:
    return f"{record['goal']}_{record['dataset']}_q{record['qubits']:02d}_s{record['shots']}_{record['backend']}"


def config_hash(record: dict) -> str:
    stable = {k: v for k, v in record.items() if k not in VOLATILE}
    return hashlib.sha256(json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def save_run(record: dict, root: Path = ROOT) -> Path:
    """Write <run>.json and <run>.csv. A second run gets the suffix _r2, _r3, ..."""
    folder, name, number = run_dir(record, root), run_name(record), 1
    while (path := folder / f"{name}{'' if number == 1 else f'_r{number}'}.json").exists():
        number += 1
    record = {"run_id": path.stem, "config_hash": config_hash(record), **record}
    write_json(path, record)
    total, bits = sum(record["counts"].values()), record["qubits"]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["answer (qubit 0 first)", "shots", "share", *[f"x{q}" for q in range(bits)]])
    for answer, count in record["counts"].items():
        writer.writerow([f"'{answer}", count, round(count / total, 6), *answer])
    path.with_suffix(".csv").write_text(table.getvalue(), encoding="utf-8", newline="\n")
    return path


def runs(root: Path = ROOT, backend: str | None = None) -> list[tuple[Path, dict]]:
    pattern = f"shots_*/*/*/{backend or '*'}/q*/*.json"
    return [(path, json.loads(path.read_text(encoding="utf-8"))) for path in sorted(root.glob(pattern))]


def scene_path(goal: str, dataset: str, qubits: int, root: Path = ROOT) -> Path:
    return root / "scenes" / goal / dataset / f"q{qubits:02d}.json"


def reference_path(goal: str, dataset: str, qubits: int, root: Path = ROOT) -> Path:
    return root / "references" / goal / dataset / f"q{qubits:02d}.json"
