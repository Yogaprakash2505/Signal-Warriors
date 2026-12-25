# HybridQuantumAI_5g6g_KPI_Prediction_routing

HybridQuantumAI_5g6g_KPI_Prediction_routing is a telecom network-operations demo (React + Tailwind
dashboard, FastAPI backend, LangGraph agents) that compares an **AI solution**
with a **quantum solution** for every network incident and routes the result
to a **human for approval**.

## The flow

KPIs change second by second, but this demo has no live radio feed. Instead
one CSV file per 15-minute window is processed (`data/batches/`, 15 workbook
measurements for each of the eight locations: Chennai, Delhi, Kolkata, Mumbai,
Berlin, New York, San Francisco and Tokyo). Every file runs through:

1. **IngestAgent** – reads the file and averages each location's samples.
2. **DetectionAgent** (AI) – judges all locations in one call: severity, bad KPIs
   and the reason. No fixed limits: an anomaly model (`agents/kpi_model.py`) learned
   what is normal and supplies the evidence. It decides alone, clearly labelled, when
   the AI is unavailable, and the AI cannot lower a window the model rates high.
3. **AnalyzerAgent** (AI) – likely cause, with the KPI values as evidence.
4. **OptimizerAgent** (AI) – the **AI solution**: describes the issue, picks
   remediation actions, says whether a human must approve.
   **QuantumAgent** – the **quantum solution**: the same choice solved with
   BF-DCQO (bias-field digitized counterdiabatic quantum optimisation, 2024) on a
   simulated 8-qubit quantum computer, with QAOA (2014) as a baseline. Runs in parallel.
5. **ComparisonAgent** – scores both on the same model, against the exact best
   plan, and says which is best and why.
6. **ReviewerAgent** (rules + AI) – checks the package and sends it for approval.
7. **Human approval** – choose AI or quantum, comment, approve / request changes /
   reject. High severity needs signed votes from any 2 of 3 people: NOC Shift Manager,
   Duty Network Engineer, RF Optimisation Engineer. Other incidents need one signature,
   from the Duty Network Engineer or the NOC Shift Manager. A plan is approved by policy
   only if the incident is not high severity, all its actions are low risk, the review
   passed and the AI did not ask for a human.
8. **Assigned engineer** – the owner of the approved actions starts the work
   and marks it resolved.
9. **BriefAgent** (AI) – fully explained brief after the decision.

The dashboard has nine pages:

| Page | What it shows |
|---|---|
| Live home | Every location at a glance, with 3D towers |
| Operations | Live telemetry, location health, incidents, file schedule, agent activity |
| Human approval | Sign-in, approval queue, work tracker, decision history |
| Location data | Location CSV files, 15-minute capture files, scenario files |
| Network planning | Routing, tower placement and spectrum tools (use cases 2-4) |
| Quantum experiments | 216 Aer and 216 IBM hardware runs, live runs, comparison with AI and exact answers |
| Quantum security | Signed audit trail, approval group, encrypted link, 5G risk check, keys |
| Attack lab | Nine attacks and how each is stopped |
| Key concepts | Five help topics |

**?** icons give a short explanation and a link to the full help topic. **Ask about
this project** opens the project assistant on every page.

There are 11 agents. The eight above handle files and incidents, and five of them use AI.
RoutingAgent, PlacementAgent and SpectrumAgent run only in Network planning, without AI.

Operations also has a **live telemetry** panel for all locations. It is
simulated (`agents/live_stream.py`), not radio telemetry. Network planning uses the
current KPI values of the 8 locations and real city distances; the links, districts and
neighbour sites are assumed (`data/network_topology.json`), because the workbooks have none.

Limits: demo data, not live radio telemetry; AI text can be wrong (labelled
rule-based fallbacks run when the AI is unavailable); the quantum result is
simulated, not quantum hardware; nothing changes on a real network; state is
in memory and resets when the API restarts. Team names in `data/team.json` are
fictional placeholders.

See [the use-case manual](./docs/Signal_Warriors_End_to_End_Use_Case_Manual_v1.1.md) for details.
The older [technical guide](./SIGNAL_WARRIORS_TECHNICAL_GUIDE.md) describes an earlier version
in places; the manual's Appendix J lists the differences.

## Requirements

- Python 3.10 or newer
- Node.js with npm, for the dashboard
- An AI key for AI analysis: Groq (free tier) or Anthropic Claude (paid). Optional: everything else
  works without it, with labelled rule-based results in place of AI

## Setup on Windows

Run these commands from the project root in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For the AI workflow, copy `.env.example` to `.env` and set ONE key:

- `GROQ_API_KEY` — Groq, free tier, model `openai/gpt-oss-120b` (called with
  the `openai` SDK on Groq's OpenAI-compatible endpoint), or
- `ANTHROPIC_API_KEY` — Anthropic Claude, paid, model `claude-opus-5-5`
  (called with the official `anthropic` SDK).

If both are set, Groq is used unless `SW_AI_PROVIDER=claude`. Optional:
`SW_GROQ_MODEL`, `SW_CLAUDE_MODEL`, `SW_CLAUDE_EFFORT` (default `low`):

```powershell
Copy-Item .env.example .env
notepad .env
```

Keep `.env` private and do not commit it. Everything runs without a key: the
anomaly model then decides alone, the Analyzer, Optimizer, Reviewer and Brief agents
use labelled rule-based fallbacks, and the quantum and comparison steps never need AI. Each capture
file makes one detection call, and each incident up to four more (analysis, AI solution,
review, brief).

With the key set, list the models your key can use:

```powershell
python -m config.list_models
```

To use a different one, copy its ID into `SW_GROQ_MODEL` or `SW_CLAUDE_MODEL` in `.env`.

## Run the dashboard

Open two PowerShell terminals from the project root.

Terminal 1 — start the API:

```powershell
.\.venv\Scripts\Activate.ps1
python run.py
```

Terminal 2 — install and start the React app:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. On **Operations** press **Process next
file**, or pick **Fast demo** (one file every 30 seconds) or **Real time** (one file every
15 minutes). Fast demo starts by itself the first time you open Operations in a browser
tab; press **Pause** to stop it. Then open **Human approval** to decide.

For AI answers set `GROQ_API_KEY` (free) or `ANTHROPIC_API_KEY` in the
project-root `.env` (see `.env.example`).
Without a working key every AI agent uses a labelled rule-based fallback.

To rebuild the CSV files and retrain the anomaly model from the Excel workbooks in
`Updated_KPI_Parameters/`:

```powershell
python -m scripts.import_kpi_workbooks
```

## API

Interactive docs: `http://127.0.0.1:8000/docs`.

- `GET /api/live` – simulated live readings for all locations (Server-Sent Events).
- `GET /api/kpis` – KPI names, units and learned limits.
- `GET /api/ops/status` – files processed, schedule, tower status, counts.
- `POST /api/ops/batches/next` – process the next 15-minute file.
- `POST /api/ops/schedule` `{"mode": "off" | "demo" | "real"}`.
- `POST /api/ops/reset` – start again from the first file (needs sign-in; the audit trail is kept).
- `GET /api/ops/incidents`, `GET /api/ops/incidents/{id}` – incidents and
  every agent output.
- `POST /api/ops/incidents/{id}/decision` `{"decision": "approve" | "reject" |
  "request_changes", "solution": "ai" | "quantum", "comment"}`. Needs the
  `X-Approver-Role` and `X-Approver-Code` headers (see Quantum-safe security).
- `POST /api/ops/incidents/{id}/work` `{"status": "in_progress" | "resolved", "note"}`,
  same headers.
- `POST /api/security/login`, `GET /api/security/audit`, `POST /api/security/audit/verify`,
  `POST /api/security/audit/tamper-test`, `GET /api/security/link | keys | quorum | benchmark`.
- `GET /api/ops/batches`, `/api/ops/batches/{file}` – the capture files.
- `GET /api/ops/team`, `/api/ops/events`, `/api/ops/agents`, `/api/ops/actions`.
- `GET /api/network/routing | placement | spectrum | topology | scenarios` – planners.
- `GET /api/towers`, `/api/towers/{id}/snapshot`, `/api/towers/{id}/forecast`.
- `POST /api/chat` – project assistant.
- `/api/lab/...` – attack lab; `/api/qiskit/...` – Qiskit runs; `/api/experiments/...` – benchmark results and live runs.

## Validate

```powershell
python -m unittest agents.test_qiskit agents.test_security agents.test_quantum_planning agents.test_operations agents.test_ai_agents agents.test_network_agents agents.test_forecast_agent agents.test_detection agents.test_attack_lab api.test_main api.test_project_assistant experiments.test_experiments
```

Check that the live goal demo in the browser calculates the same as Python:

```powershell
node frontend/src/experiments/goalModels.test.mjs
```

In another terminal, validate the frontend bundle from `frontend`:

```powershell
npm run build
```


## Quantum solver and planning scenarios

`agents/quantum_engine.py` solves every quantum question in the project:

* **BF-DCQO** (Cadavid et al., arXiv:2405.13898, 2024) gives the answer: a short
  digitized circuit with a counterdiabatic term, repeated with bias fields learned
  from the best measurements. No angle tuning.
* **QAOA** (2014) runs on the same question as a baseline (up to 16 qubits).
* **Exact check**: every possible answer is scored, so each quantum answer is graded
  against the true best.

It is used for the incident fixes (8 qubits) and, on request (`?quantum=true`), in
Network planning: routing (traffic split levels per tower), tower placement (best
k sites, exact coverage) and spectrum (full band or own sub-band per cell). Planning
problems are given to the solver as their exact cost (including many-qubit terms),
not an approximation. All of this runs on an exact state-vector simulator (up to
18 qubits), not on quantum hardware. The optional IBM run is described under Qiskit below.

Planning scenarios live in `data/scenarios` (`scenarios.json` plus one KPI CSV each,
generated by `python -m scripts.make_scenarios`): current network, flood (Chennai
and Mumbai down), stadium event in Mumbai, sea cable cut at Chennai and interference in New York. Pick one in the
Network planning tab; the files are shown in Location data → Scenario files.

## Quantum experiments

The **Quantum experiments** page and the `experiments/` package test four telecom goals (KPI repair,
routing, tower placement, spectrum) on every sheet in `Updated_KPI_Parameters/`, with 9 and 12 decisions
(one qubit each) and 256, 512 and 1,024 shots. Qiskit Aer, the AI plan, a simple rule and the exact best
answer are graded by the same code. Results are in `results/`.

```powershell
python -m scripts.run_quantum_benchmarks aer      # finished runs are skipped
python -m scripts.run_quantum_benchmarks summary
python -m scripts.run_pqc_benchmarks              # cryptography times and every attack
```

These problems are small enough for an ordinary computer to check every answer, so the results show that
the method works, not that quantum is faster. The same 216 circuits also ran on
a real IBM quantum computer (`ibm_fez`, 52 seconds of quantum time): it found 136 best plans, where random
guessing with the same shots would find about 96, and Aer finds 214. To repeat this, set `IBM_QUANTUM_TOKEN`
and run the steps `ibm-plan`, `ibm-submit --confirm`, `ibm-collect` and `summary`.
Each goal card opens a live demo that recalculates when you edit it; the
[four-card guide](./docs/Signal_Warriors_Four_Goals_Guide.md) explains the cards in simple words. Chapter 13 of [the manual](./docs/Signal_Warriors_End_to_End_Use_Case_Manual_v1.1.md) explains everything.

## Quantum-safe security

The **Quantum security** tab uses the 2024 NIST post-quantum standards through the
`cryptography` package (OpenSSL):

* **Signed approvals** – `agents/audit_trail.py`. Every agent plan and every human
  action is signed with **ML-DSA-65** (FIPS 204) and chained to the previous record
  by SHA3-256. A plan can only be approved if it still matches the version the
  agents signed, including its written steps. A signed record count shows if the newest
  records were deleted. *Verify* checks every record; *Tamper test* changes one record
  and deletes another, on copies, to show the check catches both.
* **Approver sign-in** – decisions and work updates need the person's approver code
  (`X-Approver-Role` / `X-Approver-Code` headers). High severity: any 2 of
  NOC Shift Manager, Duty Network Engineer and RF Optimisation Engineer; others: Duty
  Network Engineer or NOC Shift Manager; work: the assigned engineer or the NOC Shift
  Manager. Five wrong codes lock a role for a minute.
* **No single key is enough** – `agents/quorum.py`. High-severity votes are ML-DSA-65
  signatures on the same plan, and the list of group members is signed by an ML-DSA-87
  root key. Three witness keys (ML-DSA-87) sign checkpoints of the audit trail, and 2 of 3
  must agree, so a stolen system key cannot quietly delete older records.
* **Signed and encrypted tower link** – `agents/tower_link.py`, `agents/pq_crypto.py`.
  Each tower signs its own samples with ML-DSA-65, then the 15-minute KPI file is
  encrypted with hybrid **ML-KEM-768** (FIPS 203) **+ X25519** and AES-256-GCM, then
  decrypted and every signature checked before the IngestAgent reads it. Both ends run on
  this computer, so the link is simulated; the encryption is real.
* **5G quantum-risk check** – which parts of 5G (SUCI, core TLS, IPsec backhaul,
  signatures, AKA, radio ciphers) a quantum computer threatens, and their
  replacements, with live timings of today's methods vs the post-quantum ones.

### Attack lab (try to break it)

The **Attack lab** tab (`frontend/src/security/AttackLab.jsx`, `agents/attack_lab.py`,
`api/lab_routes.py`) runs nine attacks against a copy of the tower-to-NOC link. Every
check uses the project's real ML-KEM-768 + X25519, AES-256-GCM, ML-DSA-65, SHA3-256 and
scrypt code; live incidents, keys and approver codes are never touched.

A lab KPI report carries the tower, a sequence number, the time and the 15 KPI values. The
tower signs it (ML-DSA-65) and locks it for the NOC (hybrid ML-KEM-768 + X25519 → AES-256-GCM).
The NOC gateway checks, cheapest first: rate limit → quick format check → open the lock →
check the signature against the tower's registered key → check the report is new.

At the top of the tab, **How a report is locked, step by step** locks one real report in 8 steps (values → report → SHA3-256 fingerprint → ML-DSA-65 signature → ML-KEM-768 + X25519 secrets mixed by HKDF → AES-256-GCM bytes per KPI value → the envelope byte map → the NOC opens it), with the real bytes and timings (`POST /api/lab/encrypt`; secrets are shown only partly). Each attack also has a **How strong is each shield?** card: security bits, whether it is quantum-safe, the odds in plain words and an honest weak point.

| Attack | What the attacker does | What stops it |
|---|---|---|
| DDoS flood | Up to 2,000 bots × 20 requests/s of junk and look-alike envelopes | Per-address and global rate limits, quick check, a reserved lane for registered towers; PQC refuses every fake that gets through |
| Change a value | Change any KPI (you pick tower, KPI and value) by flipping bytes, keeping the tower's signature, or signing with their own key | AES-GCM tag (any changed byte), ML-DSA-65 signature |
| Replay | Re-send an old, genuine, healthy report | Signed sequence number and 5-minute time window |
| Fake tower | Lock a report with the public NOC key and sign it with their own key | Signature checked only against the registered tower key |
| Harvest now, decrypt later | Gets the X25519 secret (what Shor's algorithm would give) | The hybrid lock also needs the ML-KEM-768 secret; the X25519-only lock opens |
| Downgrade | Sends a classical-only envelope or cuts out the ML-KEM part | Policy accepts only hybrid envelopes; a missing part breaks the AES-GCM tag |
| Guess the code | Tries many approver codes | scrypt hashes, 5 wrong codes lock the role for 60 s (the real `ApproverStore.check`) |
| Steal an approver's key | Uses one stolen key in five ways to approve a high-severity plan | 2 of 3 different people must sign; one key gives only one vote. Two stolen keys would be enough |
| Rewrite history | Changes and deletes audit records (on a copy) | ML-DSA-65 signatures, SHA3-256 chain, signed record count, 2-of-3 witness checkpoints |

**Honest points.** PQC does not stop a flood by itself: rate limits and the quick check do,
and PQC makes sure no fake is ever believed. The DDoS run uses a virtual 10-second clock and a
gateway that serves 250 requests per second, so it finishes in about a second; the crypto
checks inside it are real. Typical result with 500 bots × 10 requests/s: shields off, about 10%
of tower reports arrive; shields on, 100% arrive and ~49,600 of 50,000 requests are dropped
at the edge without any crypto work. The batch pipeline (Process next file) reads files from
disk and does not pass through this lab gateway.

Keys and approver codes are created on the first start in `data/keys/` (ignored by
git). The plain codes are written once to `data/keys/approver_codes.txt`: hand them
out, then delete that file; the server keeps only scrypt hashes. Set `SW_KEY_DIR`
to keep the keys elsewhere.

## Qiskit and IBM quantum computers

Each incident page has a **Check the quantum answer with Qiskit** card. It rebuilds
the QuantumAgent's BF-DCQO circuit in Qiskit, gate by gate (RY, RZ, RZZ, RX and the
counterdiabatic Y/YZ terms), and:

* checks it against the numpy engine (fidelity 1.0 = the same quantum state);
* learns the bias fields on Qiskit's `StatevectorSampler`, then measures the final
  circuit with the chosen number of **shots** (100 to 4,000);
* on request, compiles it for a real IBM quantum computer and sends it there
  (`qiskit-ibm-runtime`, `SamplerV2`), then compares the share of shots on the best
  plan with the noise-free value.

For real hardware, create an API key on IBM Quantum Platform and add
`IBM_QUANTUM_TOKEN=...` to `.env` (see `.env.example`), then restart the API. Only a
signed-in approver can send hardware jobs, because they use the team's IBM minutes
(the free plan gives 10 minutes a month; one run uses a few seconds).

Endpoints: `GET /api/qiskit/status`, `GET|POST /api/qiskit/incidents/{id}/runs`
(body `{"target": "simulator"|"ibm", "shots": 1000}`).

Qiskit is pinned to 2.3.1 because Windows Smart App Control blocks Qiskit 2.4 and
newer on this machine.
