# HybridQuantumAI_5g6g_KPI_Prediction_routing — Technical Guide

## 1. What this project does

HybridQuantumAI_5g6g_KPI_Prediction_routing is a telecom network-operations demo for 5G/6G KPI
optimisation. Every 15 minutes it processes one KPI capture file for four
towers, detects and predicts incidents, and for each incident produces two
answers, an **AI solution** and a **quantum solution**, compares them, and
routes the result to a **human for approval**. The approved plan is assigned
to the responsible engineer and a fully explained brief is written.

It is a prototype, not a carrier-grade control system: no live radio
telemetry, no changes to network equipment, and every change needs a person.

## 2. The flow

```text
data/batches/kpi_YYYYMMDD_HHMM.csv   (one file per 15-minute window)
        |
IngestAgent ── averages each tower's 15 per-minute samples
        |
DetectionAgent ── 7 threshold rules + 1-hour forecast (no AI)
        |  incident / predicted -> open an incident (one open incident per tower;
        |  later breaches of the same tower are counted as repeats)
        v
AnalyzerAgent (AI) ── likely cause + evidence
        |
        +── OptimizerAgent (AI) ── AI solution, issue summary, human approval needed?
        +── QuantumAgent ──────── quantum solution (BF-DCQO, simulated; QAOA baseline)
        |
ComparisonAgent ── same scoring model, exact best plan as yardstick, winner + why
        |
ReviewerAgent (rules + AI) ── checks, verdict, send for approval
        |
Human approval ── approve (choose AI or quantum) / request changes / reject
        |            request changes -> re-run OptimizerAgent with the comment
Assigned engineer ── in progress -> resolved
        |
BriefAgent (AI) ── what happened, why, both solutions, review, decision, owner
```

The incident graph (analyzer to reviewer) is a LangGraph `StateGraph`
(`agents/graph_agent.py`). `OperationsCoordinator` (`agents/operations.py`)
runs batches, the schedule, incidents, approvals, assignment and the audit
log. State is in memory and resets when the API restarts.

**Schedule.** Manual (button), Demo (one file every 20 seconds) or Real time
(one file every 15 minutes). The 100 demo files are generated from the tower
CSVs by `python -m scripts.make_batches`: each CSV row (one 15-minute window)
becomes 15 per-minute samples whose average equals the original row exactly.
Real capture files with the same columns can be dropped into `data/batches`.

**Approval routing.** High severity (4+ breached rules) goes to the NOC Shift
Manager, medium and low to the Duty Network Engineer (`data/team.json`, names
are placeholders). Approval is required for high severity, any radio,
transport or hardware change, when the AI asks for it, or when the reviewer
flags a problem. Only a low-risk plan (QoS shaping, load balancing) on a
non-critical incident is auto-approved by policy, and that is logged.

**Assignment.** The owner role that appears most among the approved plan's
actions: RF Optimisation, Transport / Backhaul, Capacity Planning, NOC or Field
Operations engineer.

### The decision both solutions solve

For one incident: which of 8 remediation actions to apply in the next
maintenance window (`agents/action_plan.py`).

| Action | Helps | Owner | Risk |
|---|---|---|---|
| Adjust antenna tilt | RSRQ, SINR, CQI | RF | medium |
| Reduce neighbour transmit power | SINR, RSRQ, CQI | RF | medium |
| Move to a cleaner sub-band | SINR, CQI, throughput | RF | medium |
| Load-balance to neighbours | congestion, throughput, latency | capacity | low |
| Reroute backhaul traffic | latency, packet loss | transport | medium |
| Apply QoS traffic shaping | congestion, latency, packet loss | NOC | low |
| Activate an extra carrier | throughput, congestion | capacity | medium |
| Activate standby small cell / COW | throughput, congestion, RSRQ | field | high |

The score is a QUBO (binary choice per action, linear and pair terms):

```text
score(x) = sum_i (benefit_i - cost_i) x_i
         - sum_{i<j} (overlap_ij + conflict_ij + 0.6) x_i x_j
benefit_i = 10 * sum_k effect_ik * weight_k   (weight_k: 0.4 at the threshold, 1.0 far past it;
                                               0.3 * probability for forecast-only risks)
overlap_ij = 5 * sum_k min(effect_ik, effect_jk) * weight_k
conflicts: sub-band + carrier (6), tilt + small cell (2)
```

* **AI solution** – the language model picks action IDs from the catalog
  (validated). Without AI: greedy choice, labelled rule-based.
* **Quantum solution** – BF-DCQO (bias-field digitized counterdiabatic quantum
  optimisation, Cadavid et al. 2024): 8 qubits (one per action), 4 Trotter steps
  of H(λ) = (1−λ)H_i + λH_f + λ̇·A(λ), where A is the first-order nested-commutator
  adiabatic gauge potential with α(λ) = −‖[H_i,H_f]‖² / ‖[H,[H_i,H_f]]‖². After each
  run the best 10% of 200 shots set the next bias fields; runs stop after 3
  iterations without a better answer (at most 12). QAOA (3 layers, COBYLA) runs on
  the same QUBO as a baseline. Simulated exactly with numpy; no quantum hardware.
  The simulator is checked against dense-matrix maths in the tests.
* **Exact best** – all 256 combinations checked; used to grade both.
* **Comparison** – higher score wins; within 0.05 it is a tie and the AI
  solution is recommended (faster, cheaper, ordinary servers, explainable).
  On random test problems one BF-DCQO run returns the exact best answer 39-72%
  of the time against 1-7% for QAOA (random guessing: 0.4% at 8 qubits). At 8 variables quantum gives no advantage;
  it could matter only for much larger network-wide problems, which is
  unproven on today's noisy hardware.

### Help in the UI

Every section has a **?** icon (`frontend/src/help/`). Hover: short
explanation and a link to `#/help/<topic>`, which explains why the section
exists, how to read it, what each row and column means, and defines every
term. `#/help` lists all topics and an A to Z glossary.

### KPI forecasting (used by DetectionAgent)

`agents/forecast_agent.py` predicts the next readings for all eight KPIs and
warns when a threshold rule is likely to be breached soon. It makes no model
calls, so it costs nothing and is not affected by API rate limits.

- **Models.** For each KPI it fits three small models on up to the last 96
  readings: damped-trend Holt exponential smoothing (gradual trends),
  mean-reverting AR(1) (values that drift back to normal), and persistence
  (level shifts that stay). It keeps whichever made the smallest one-step
  errors on the most recent 48 readings, where each prediction uses only
  earlier data.
- **Uncertainty.** Each forecast has an 80% range. Forecasts are clipped to
  physical bounds (for example packet loss 0–100%, CQI 0–15).
- **Breach risk.** For each of the seven rules it estimates the probability of
  a breach at each forecast step. A rule that is not breached now but reaches
  at least 40% probability becomes an *elevated risk* early warning.
- **Where it appears.** The live pipeline runs it on every tick (it needs 12
  readings first and resets when the stream mode changes); the sparklines
  show a dashed forecast with its range. `GET /api/towers/{tower_id}/forecast`
  forecasts the readings after the end of each CSV, shown in the dashboard's
  KPI forecast panel.

**Backtest results and limits.** On the supplied CSVs, the rows behave like
independent samples, so the best possible forecast is close to the average;
the agent matches it (about 25–30% lower error than "same as last reading").
On the simulated stream it is within about 5% of "same as last reading",
because incidents start at random moments. For new breaches within three
readings, warnings at the 40% level were right about 17% of the time against
a 7% base rate (roughly 2.4× better than chance) and caught about 12% of
them. Sudden, random incidents cannot be forecast; forecasting is most useful
on real telemetry where degradations build up gradually.

### Network planning

The dashboard's **Network planning** section has three tools behind
`/api/network/*`. They make no AI calls. The KPI CSVs contain no coordinates,
links, sectors or population data, so they read a **synthetic layout** in
`data/network_topology.json` and combine it with each tower's last two hours
(8 rows) of CSV KPIs. Replace that file with real inventory and demand data
before relying on the results. All output is advisory.

**Routing and congestion control** (`agents/routing_agent.py`). Each tower's
recent throughput is routed to the core over fiber and microwave backhaul.
The baseline uses the lowest base-latency path. The optimised plan assigns
traffic in 20 chunks per tower, each on the path with the lowest queue-like
delay, `delay = base / (1 − utilisation)` (incremental traffic assignment).
With current CSV traffic Tower 01's direct link falls from about 112% to 78%
utilisation and average backhaul delay from about 35 ms to 4.5 ms. Advice
covers rerouting, mobility load balancing for towers whose congestion index
exceeds 1, and capacity upgrades or traffic shaping for links above 90%.

**Tower placement and disaster mode** (`agents/placement_agent.py`). Demand
is modelled on a 1 km grid from population centres; candidate sites sit on a
3 km grid. A maximal covering location problem is solved as a MILP with
scipy's HiGHS solver (greedy fallback), adding one site at a time until the
target is met. The four towers cover about 76% of demand; three new sites
reach about 96%. In disaster mode, failed towers are removed and emergency
cells on wheels (3 km radius) restore coverage, by default to the
pre-failure level.

**Spectrum allocation** (`agents/spectrum_agent.py`). 12 macro sectors and 6
city-centre small cells share 100 MHz of n78. Signal and interference use a
3GPP-style sector pattern and log-distance path loss. Each cell takes the full
band or one of N sub-bands; interference scales with channel overlap. A greedy
start plus local search maximises demand-weighted log-capacity (proportional
fairness) for N = 1–4. Compared with reuse-1 the plan lifts the worst cell
from about 46 to 199 Mbps with about 6.5% more total capacity, by separating
Tower 01's city-facing sectors from the small cells. These are model
estimates, not measurements.

## 3. Where AI is used

The AI provider chosen by the key in `.env` — Groq (`GROQ_API_KEY`, free,
`openai/gpt-oss-120b`, via the `openai` SDK) or Anthropic Claude
(`ANTHROPIC_API_KEY`, paid, `claude-opus-5-5`, via the `anthropic` SDK) — is called by AnalyzerAgent, OptimizerAgent, ReviewerAgent,
BriefAgent and the project chatbot. Up to four model calls per incident, at
most two at a time, 20-second timeout. If the key is missing or rejected (for
example HTTP 403 when credit runs out), or the answer is invalid (unknown
action IDs, KPI values that do not match the data), the agent returns a
labelled rule-based result and the flow continues.

Detection, forecasting, the quantum solution, the comparison and the
network planners use no AI.

## 4. Where quantum computing is used

`agents/quantum_engine.py` (BF-DCQO answer, QAOA baseline, exact grading) is used by:

* `QuantumAgent` – which incident fixes to apply (QUBO, 8 qubits);
* routing – how much of each tower's traffic moves to its alternative backhaul path
  (binary split levels, up to 16 qubits, exact queue-delay cost);
* tower placement – the best k candidate sites for k = 1, 2, … until the coverage
  target is met (14 screened candidates, exact coverage);
* spectrum – full band or own reuse-3 sub-band per cell (up to 18 qubits, exact
  proportional-fair capacity model including an external interferer).

Planning problems are passed as the exact cost of every answer (a diagonal cost
Hamiltonian with many-qubit Z-terms); the counterdiabatic term uses its 1- and
2-body part. It never controls anything; its plans are advisory.

## 5. KPI fields and rules

The CSV files have a `timestamp` column plus these eight KPI columns:

| KPI | General meaning | AI monitor's configured rule | Used in route score? |
|---|---|---:|:---:|
| `RSRP` | Received signal power | No threshold | No |
| `RSRQ` | Received signal quality | Flag when `< -15` | No |
| `SINR` | Signal compared with interference and noise | Flag when `< 5` | Yes |
| `Latency` | Network delay | Flag when `> 100` | Yes |
| `PacketLoss` | Lost-packet measure | Flag when `> 5` | Yes |
| `Throughput` | Data transfer rate | Flag when `< 20` | No |
| `CQI` | Channel Quality Indicator | Flag when `< 5` | Yes |
| `Congestion` | Congestion/load measure | Flag when `> 1` | No |

The AI MonitorAgent is prompted with these exact strict comparisons; the
historical CSV snapshot and unavailable-AI fallback apply them directly in
code. A value exactly equal to a threshold is not flagged in those
deterministic paths. The CSVs do not consistently declare units. The dashboard formats
latency as ms, packet loss as %, throughput as Mbps, and SINR as dB; treat
these as demo presentation units unless the source data is independently
verified. The code does not define a threshold for RSRP.

## 6. Data included

The tower names and districts are demo labels, not verified coordinates.
Each file is a static KPI sample with generated timestamps:

| UI site | CSV file | Rows |
|---|---|---:|
| Tower 01 — Central district | `data/telecom_kpi.csv` | 100 |
| Tower 02 — North district | `data/telecom_kpi - Tower2.csv` | 1,000 |
| Tower 03 — East district | `data/telecom_kpi - Tower3.csv` | 1,000 |
| Tower 04 — West district | `data/telecom_kpi - Tower4.csv` | 1,000 |

The timestamp column is synthetic: existing KPI rows were assigned timestamps
starting at `2026-12-03T00:00:00+05:30`, advancing by 15 minutes per row. The
96th interval completes one day; the 100-row file extends 1 hour beyond that,
and each 1,000-row file spans 10 days and 10 hours. KPI values were not newly
collected at those times. The data does not include subscriber counts,
customer impact, SLA status, verified geographic coordinates, or actual
time-series measurements. There is no background job that gathers fresh
readings every 15 minutes; that requires a real telemetry source and a
scheduled collector.

## 7. Main code map

| File | Responsibility |
|---|---|
| `scripts/make_batches.py` | Generates the 15-minute capture files in `data/batches` |
| `agents/batch_source.py` | Reads a capture file; IngestAgent |
| `agents/detection_agent.py` | Threshold breaches, forecast risk, severity, risk score |
| `agents/forecast_agent.py` | Per-KPI forecasting and breach probabilities |
| `agents/monitor_agent.py` | The seven KPI threshold rules and the CSV row scan |
| `agents/action_plan.py` | Action catalog, QUBO, scoring, greedy and exact plans |
| `agents/analyzer_agent.py` | AI likely cause with rule-based fallback |
| `agents/optimizer_agent.py` | AI solution, approval policy, owner role |
| `agents/quantum_engine.py` | BF-DCQO and QAOA state-vector simulator, exact grading |
| `agents/quantum_agent.py` | QuantumAgent (incident fixes) |
| `agents/quantum_planning.py` | Shared quantum answer model for the planners |
| `data/scenarios/` | Planning scenarios and their KPI files |
| `agents/comparison_agent.py` | AI vs quantum comparison and recommendation |
| `agents/reviewer_agent.py` | Checks and AI consistency review |
| `agents/brief_agent.py` | Brief after the human decision |
| `agents/graph_agent.py` | LangGraph incident graph |
| `agents/operations.py` | Coordinator: batches, schedule, incidents, approvals, work, audit log |
| `agents/routing_agent.py`, `placement_agent.py`, `spectrum_agent.py`, `network_model.py` | Network planners (use cases 2-4) |
| `api/operations_routes.py` | `/api/ops/*` endpoints |
| `api/network_routes.py` | `/api/network/*` endpoints |
| `api/main.py` | App setup, towers, snapshot, forecast, chat |
| `api/project_assistant.py`, `knowledge_base/project_knowledge.json` | Project chatbot |
| `config/settings.py` | AI provider settings (Groq or Claude) and the model call |
| `data/team.json` | Approvers and engineers (placeholder names) |
| `frontend/src/App.jsx` | Shell, tabs, hash routes |
| `frontend/src/ops/` | Operations dashboard and incident step cards |
| `frontend/src/approvals/ApprovalsPage.jsx` | Approval queue, decision form, work tracker, decision history |
| `frontend/src/help/` | "?" tooltips, help pages and glossary |
| `frontend/src/network/NetworkPlanning.jsx` | Network planning tab |

## 8. API endpoints

| Method and path | Purpose |
|---|---|
| `GET /api/ops/status` | Files processed, next file, schedule, latest window per tower, counts |
| `POST /api/ops/batches/next` | Process the next capture file |
| `POST /api/ops/schedule` | `{"mode": "off" \| "demo" \| "real"}` |
| `POST /api/ops/reset` | Clear incidents, start from the first file (needs sign-in; the audit trail is kept) |
| `GET /api/ops/incidents` | Incident summaries, newest first (`?status=` filter) |
| `GET /api/ops/incidents/{id}` | Full incident: every stage and agent output, decision, brief, log |
| `POST /api/ops/incidents/{id}/decision` | `approve` (with `solution`), `reject`, or `request_changes` (comment required) |
| `POST /api/ops/incidents/{id}/work` | `in_progress` then `resolved`, with a note |
| `GET /api/ops/team`, `/events`, `/agents`, `/actions` | Team, agent activity, agent catalog, action catalog |
| `GET /api/network/topology`, `/routing`, `/placement`, `/spectrum` | Network planners |
| `GET /api/towers`, `/api/towers/{id}/snapshot`, `/api/towers/{id}/forecast` | Tower CSV views |
| `POST /api/chat` | Project chatbot |
| `GET /docs` | Interactive API docs |

## 9. Run locally on Windows

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

In a second terminal: `cd frontend`, `npm install`, `npm run dev`, then open
`http://127.0.0.1:5173`. Set `GROQ_API_KEY` (free) or `ANTHROPIC_API_KEY` in
`.env` for AI answers (see `.env.example`); everything else works without them.

Tests:

```powershell
python -m unittest agents.test_operations agents.test_ai_agents agents.test_network_agents agents.test_forecast_agent agents.test_monitor_agent api.test_main api.test_project_assistant
```

## 10. Accurate description

> **HybridQuantumAI_5g6g_KPI_Prediction_routing processes 15-minute KPI capture files for four demo towers,
> detects and forecasts incidents with rules, and for each incident compares a
> language-model (AI) remediation plan with a BF-DCQO plan from a simulated
> quantum computer on the same scoring model. A reviewer checks the result and
> a human approves, rejects or requests changes before an assigned engineer
> acts. Data is demo data, the quantum computer is simulated, and no live
> network is controlled.**
