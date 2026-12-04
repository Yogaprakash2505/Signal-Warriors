# AI Network Monitoring System

Signal Warriors is a telecom network-operations demo (React + Tailwind
dashboard, FastAPI backend, LangGraph agents) that compares an **AI solution**
with a **quantum solution** for every network incident and routes the result
to a **human for approval**.

## The flow

KPIs change second by second, but this demo has no live radio feed. Instead
one CSV file per 15-minute window is processed (`data/batches/`, per-minute
samples for all four towers). Every file runs through:

1. **IngestAgent** – reads the file and averages each tower's samples.
2. **DetectionAgent** (calculation, no AI) – 7 KPI threshold rules plus a
   one-hour forecast: incident, predicted incident, or healthy.
3. **AnalyzerAgent** (AI) – likely cause, with the KPI values as evidence.
4. **OptimizerAgent** (AI) – the **AI solution**: describes the issue, picks
   remediation actions, says whether a human must approve.
   **QuantumAgent** – the **quantum solution**: the same choice solved with
   BF-DCQO (bias-field digitized counterdiabatic quantum optimisation, 2024) on a
   simulated 8-qubit quantum computer, with QAOA (2014) as a baseline. Runs in parallel.
5. **ComparisonAgent** – scores both on the same model, against the exact best
   plan, and says which is best and why.
6. **ReviewerAgent** (rules + AI) – checks the package and sends it for approval.
7. **Human approval** – NOC Shift Manager (high severity) or Duty Network
   Engineer: choose AI or quantum, comment, approve / request changes / reject.
8. **Assigned engineer** – the owner of the approved actions starts the work
   and marks it resolved.
9. **BriefAgent** (AI) – fully explained brief after the decision.

The **Human approval** tab holds the approval queue, work tracker and decision
history. Every section has a **?** icon: hover for a short explanation, click
through to a page explaining why the section exists, how to read it, its rows,
columns and every term. **Network planning** keeps the routing, placement and
spectrum tools (use cases 2-4).

Limits: demo data, not live telemetry; AI text can be wrong (labelled
rule-based fallbacks run when the AI is unavailable); the quantum result is
simulated, not quantum hardware; nothing changes on a real network; state is
in memory and resets when the API restarts. Team names in `data/team.json` are
fictional placeholders.

See [the technical guide](./SIGNAL_WARRIORS_TECHNICAL_GUIDE.md) for details.

## Requirements

- Python 3.10 or newer
- An API key from any OpenAI-compatible provider for AI analysis — Groq and
  Google Gemini have free tiers (optional for the dashboard's CSV and
  signal-animation features)

## Setup on Windows

Run these commands from the project root in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

For the AI workflow, copy `.env.example` to `.env`, keep one provider block
(Anthropic Claude by default with claude-opus-5-5, or Groq, Gemini, OpenAI, Capgemini) and set `AI_BASE_URL`, `AI_API_KEY` and
`AI_MODEL`. The older `AIPG_API_KEY` / `AIPG_MODEL` names still work for
Capgemini:

```powershell
Copy-Item .env.example .env
notepad .env
```

Keep `.env` private and do not commit it. Everything runs without a key: the
Analyzer, Optimizer, Reviewer and Brief agents then use labelled rule-based
fallbacks, and the quantum and comparison steps never need AI. Each incident
makes up to four model calls (analysis, AI solution, review, brief).

With the key set, list models enabled for your account:

```powershell
python -m config.list_models
```

Copy a model ID from the output into `AI_MODEL` in `.env`. The model name
is account-specific; do not assume the example model in provider documentation
is enabled for your account.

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

Open `http://127.0.0.1:5173`. On **Operations dashboard** press **Process
next file**, or pick the schedule **Demo · every 20 s** or **Real time · every
15 min**. Then open **Human approval** to decide.

For AI answers set `AI_BASE_URL`, `AI_API_KEY` and `AI_MODEL` in the
project-root `.env` (see `.env.example`; Groq and Gemini have free tiers).
Without a working key every AI agent uses a labelled rule-based fallback.

To regenerate the 15-minute files from the tower CSVs:

```powershell
python -m scripts.make_batches
```

## API

Interactive docs: `http://127.0.0.1:8000/docs`.

- `GET /api/ops/status` – files processed, schedule, tower status, counts.
- `POST /api/ops/batches/next` – process the next 15-minute file.
- `POST /api/ops/schedule` `{"mode": "off" | "demo" | "real"}`.
- `POST /api/ops/reset` – start again from the first file.
- `GET /api/ops/incidents`, `GET /api/ops/incidents/{id}` – incidents and
  every agent output.
- `POST /api/ops/incidents/{id}/decision` `{"decision": "approve" | "reject" |
  "request_changes", "solution": "ai" | "quantum", "comment", "approver"}`.
- `POST /api/ops/incidents/{id}/work` `{"status": "in_progress" | "resolved", "note"}`.
- `GET /api/ops/team`, `/api/ops/events`, `/api/ops/agents`, `/api/ops/actions`.
- `GET /api/network/routing | placement | spectrum | topology` – planners.
- `GET /api/towers`, `/api/towers/{id}/snapshot`, `/api/towers/{id}/forecast`.
- `POST /api/chat` – project assistant.

## Validate

```powershell
python -m unittest agents.test_operations agents.test_ai_agents agents.test_network_agents agents.test_forecast_agent agents.test_monitor_agent api.test_main api.test_project_assistant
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
not an approximation. Everything runs on an exact state-vector simulator (up to
18 qubits); there is no quantum hardware.

Planning scenarios live in `data/scenarios` (`scenarios.json` plus one KPI CSV each,
generated by `python -m scripts.make_scenarios`): current network, flood (Tower 02
and 04 down), stadium event, fibre cut and city-centre interference. Pick one in the
Network planning tab; the files are shown in Tower data → Scenario files.
