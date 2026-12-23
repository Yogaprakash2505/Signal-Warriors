# Complete Project Guide

**HybridQuantumAI_5g6g_KPI_Prediction_routing** (earlier name: Signal Warriors)

This guide explains the whole project from top to bottom: the use case, the full flow, every feature, every concept and every library. It is written from the current code. Numbers marked "measured" came from running the code on this computer on 21 December 2026.

For each main concept you will find: what it is, how the algorithm works, an example, what is used today, what this project does, the advantage, and the limits.

**Contents**

1. The use case
2. The end-to-end flow, with one real incident
3. The data and the 8 KPIs
4. Detection and forecasting
5. The AI agents
6. The scoring formula (QUBO)
7. Quantum computing
8. Qiskit and IBM quantum computers
9. Post-quantum cryptography (PQC)
10. Approval, sign-in and audit trail
11. Network planning: routing, placement, spectrum
12. The project assistant (chatbot)
13. Backend and frontend concepts
14. Every Python library: why and where
15. Every frontend package: why and where
16. File map
17. Honest limits and issues found
18. Questions a judge may ask
19. Glossary

---

# 1. The use case

## The problem

A mobile operator has a control room called the **NOC** (Network Operations Centre). Towers send measurements all day. When something goes wrong, a person must:

1. notice the problem,
2. find the likely cause,
3. choose a fix from many options,
4. get approval,
5. give the work to the right engineer,
6. write a report.

Doing this by hand is slow, and two people may choose different fixes for the same problem.

## The solution

This project does steps 1, 2, 3 and 6 with software agents. It keeps **a person in charge** of step 4 and step 5. For every problem it asks two different "brains" for a fix:

- an **AI** (a large language model), and
- a **quantum algorithm** (running on a simulated quantum computer).

Both answers are scored with the same formula. The better one is recommended, risky plans need a person's approval, and every plan and decision is signed with quantum-safe signatures.

## The four use cases

| # | Use case | Where in the app |
|---|---|---|
| 1 | Handle incidents: detect, explain, fix, approve, report | Operations dashboard, Human approval |
| 2 | Route traffic around congested links | Network planning, Routing |
| 3 | Place new towers or emergency cells | Network planning, Placement |
| 4 | Share radio spectrum with less interference | Network planning, Spectrum |

Two things support all four: **post-quantum security** and the **project assistant chatbot**.

## Today compared with this project

| Step | Commonly done today | In this project |
|---|---|---|
| Find problems | Fixed alarms, after the problem starts | Fixed rules plus a one-hour forecast |
| Find the cause | An engineer reads charts | AI writes a likely cause with evidence |
| Choose a fix | Experience and run-books | AI and quantum both propose; both are scored |
| Check the choice | A second person's opinion | Exact best answer is known, so each plan gets a "% of best" |
| Approve | Ticket or email | Sign-in, role check, ML-DSA-65 signature |
| Protect data | Elliptic-curve cryptography | Elliptic curve **plus** ML-KEM-768 |

> **Important:** everything is advisory. The project never changes a real network. The data is demo data.

---

# 2. The end-to-end flow, with one real incident

![End-to-end flow](guide-images/flow.svg)

Here is what happened when I processed the first file, `kpi_20261203_0000.csv`. This run was made without an AI key, so the AI steps used the built-in rule-based backup.

**Step 1. The file arrives, signed and encrypted.** Each tower signs its own samples, then the file is encrypted. The file was 5,985 bytes. After this it was 20,410 bytes (14,425 bytes more, mostly the four signatures). Signing and encrypting takes about 13 ms, and opening and checking about 5 ms. The file was accepted.

**Step 2. Averages.** Each tower has 15 samples, one per minute. `IngestAgent` calculates the average for each tower.

**Step 3. Detection.** All four towers had a problem. Tower 02 became `INC-0002`:

| KPI | Value | Rule | Result |
|---|---|---|---|
| RSRQ | -18 | bad below -15 | breached |
| CQI | 4 | bad below 5 | breached |

Two breaches means **medium** severity. The risk score was 32 out of 100.

**Step 4. Cause.** `AnalyzerAgent` explains the likely cause. Low RSRQ and low CQI together point to radio interference or poor coverage.

**Step 5. Two solutions at the same time.** `OptimizerAgent` (AI) and `QuantumAgent` run in parallel. Both chose *Adjust antenna tilt* and *Reduce neighbour transmit power*, with a score of 5.34.

**Step 6. Comparison.** Both reached 100% of the best possible score, so it was a tie. On a tie the AI plan is recommended because it is cheaper and runs on normal servers.

**Step 7. Review.** `ReviewerAgent` checks the evidence, conflicts, coverage and score. Verdict: ready for approval.

**Step 8. Signing.** Both plans are signed and added to the audit trail.

**Step 9. A person decides.** Medium severity goes to the Duty Network Engineer, Arjun Nair. The choices are approve, reject, or request changes. "Request changes" sends the comment back to the AI, which makes a new plan.

**Step 10. An engineer does the work.** Tilt and power belong to the RF engineer, Kavya Rao, who presses *Start work* and then *Mark resolved*. Both clicks are signed.

**Step 11. The report.** `BriefAgent` writes a plain-language summary.

If the same tower is still bad in the next file, the project does not open a second incident. It adds a **recurrence** to the open one.

### Incident status values

`analyzing` → `awaiting_approval` → `approved` → `in_progress` → `resolved`. An incident can also become `rejected` or `error`.

### Three ways to run it

| Mode | What it does |
|---|---|
| Manual | One file each time you press the button |
| Fast demo | One file every 20 seconds |
| Real time | One file every 15 minutes |

---

# 3. The data and the 8 KPIs

A **KPI** (Key Performance Indicator) is one measurement of network health.

| KPI | Simple meaning | Unit | Problem when | Everyday comparison |
|---|---|---|---|---|
| RSRP | Signal strength | dBm | no rule here | How loud the speaker is |
| RSRQ | Signal quality | dB | below -15 | How clear the voice is |
| SINR | Signal compared with interference and noise | dB | below 5 | Hearing a friend at a noisy party |
| Latency | Delay | ms | above 100 | Time for a letter to arrive |
| PacketLoss | Data that never arrives | % | above 5 | Letters lost in the post |
| Throughput | Data speed | Mbps | below 20 | Water flow in a pipe |
| CQI | Channel quality reported by the phone, 0 to 15 | none | below 5 | A phone's rating of its own signal |
| Congestion | How busy the cell is | index | above 1 | Traffic on a road |

**What are dB and dBm?** They are logarithmic scales. +10 dB means 10 times more power, and +3 dB means about 2 times more. dBm is power compared with 1 milliwatt. Radio signals are tiny, so values are negative: -80 dBm is stronger than -110 dBm.

### The files

| File | What it holds |
|---|---|
| `data/telecom_kpi*.csv` | History for each tower; one row is 15 minutes |
| `data/batches/` | 100 capture files; each has 15 samples for each of 4 towers (60 rows) |
| `data/scenarios/` | Five situations: normal, flood, stadium, fibre cut, interference |
| `data/network_topology.json` | A made-up map: tower positions, links, population, small cells |
| `data/team.json` | A made-up team |
| `data/keys/` | Private keys and approver codes (kept out of git) |

**How the capture files were made.** `scripts/make_batches.py` takes one CSV row and creates 15 one-minute samples with small random changes. It then removes the average of the random part, so the 15 samples still average to the original row. Example: if the original latency is 124 ms, the samples might be 136, 123, 129, and so on, but the average is still 124.

---

# 4. Detection and forecasting

No AI is used here. The same input always gives the same output (this is called **deterministic**).

## 4.1 Threshold rules

**What it is:** a value is compared with a fixed limit. **Where:** `agents/monitor_agent.py`.

The comparison is strict. RSRQ of exactly -15 is fine; -15.1 is a breach.

**Severity:** 4 or more breaches is high; 1 to 3 is medium; only a forecast warning is low; nothing is healthy.

## 4.2 How serious is a breach?

Each breach gets a weight from 0.4 (just over the limit) to 1.0 (far over it):

```
weight = 0.4 + 0.6 x min(1, distance past the limit / scale)
```

**Example (Tower 02):**

- RSRQ is -18. It is 3 past the limit and the scale is 5. Weight = 0.4 + 0.6 x 3/5 = **0.76**
- CQI is 4. It is 1 past the limit and the scale is 5. Weight = 0.4 + 0.6 x 1/5 = **0.52**
- Risk score = 100 x (0.76 + 0.52) / 4 = **32**

These weights are used again in the scoring formula in section 6.

## 4.3 Forecasting the next hour

**What it is:** predicting future values from past values (time-series forecasting). **Where:** `agents/forecast_agent.py`.

It needs at least 12 past readings (3 hours). For each KPI it tries three small models and keeps the one with the lowest recent error.

**Model 1: Persistence.** "The next value will be the same as now." If latency is 90, the forecast is 90, 90, 90, 90. It is simple, but often hard to beat.

**Model 2: AR(1), mean-reverting.** "The value will move back towards its average." AR means *autoregressive*: the next value depends on the last value.

```
next = average + rho x (current - average)
```

Example: average 100, current 140, rho 0.5. The forecast is 120, then 110, then 105.

**Model 3: Holt smoothing with a damped trend.** It follows a *level* and a *trend*. "Damped" means the trend slowly fades (multiplied by 0.9 each step), so the forecast does not run away. Example: level 80 with trend +10 gives 89, 97.1, 104.4 and so on, with smaller steps each time.

**From forecast to probability.** A forecast is never exact, so the code uses a normal (bell-shaped) curve around it:

- Forecast latency 95 ms, uncertainty 10 ms, limit 100 ms → about **31%** chance of a breach → no warning
- Forecast 98 ms with the same uncertainty → about **42%** → **warning**, because the limit is 40%

It also draws an **80% prediction interval**: the forecast plus or minus 1.28 times the uncertainty. The uncertainty grows for later steps.

**Used today:** many operators use only fixed alarms; larger ones use machine-learning forecasts. **What this project adds:** an early warning before the limit is crossed. **Advantage:** fast, explainable, no training and no cost. **Limit:** it cannot predict sudden events such as a fibre cut.

**Measured on all 400 tower windows:** 386 incidents, 9 predicted, 5 healthy. The demo data is almost always bad, so the forecast rarely has a chance to help. A real network would be mostly healthy.

---

# 5. The AI agents

## 5.1 What is a large language model (LLM)?

An LLM is a program trained on a very large amount of text. It predicts the next small piece of text (a **token**), again and again. It can read numbers and rules in a prompt and write a useful answer. It can also be wrong while sounding confident. That is called **hallucination**.

**In this project:** the key in `.env` picks the provider. **Groq** (free tier, model `openai/gpt-oss-120b`, called with the `openai` SDK) or **Anthropic Claude** (paid, model `claude-opus-5-5`, called with the official `anthropic` SDK).

## 5.2 What is an agent here?

An **agent** is a small worker with one job, a fixed input format and a fixed output format. Every agent is built on `BaseAgent` in `agents/base.py`, which:

1. checks the input,
2. reports "running",
3. does the work,
4. checks the output,
5. reports "done" or "error", with the time taken.

| Agent | Uses AI? | Job |
|---|---|---|
| IngestAgent | No | Decrypt the file and calculate averages |
| DetectionAgent | No | Rules and forecast |
| AnalyzerAgent | **Yes** | Likely cause |
| OptimizerAgent | **Yes** | AI plan |
| QuantumAgent | No | Quantum plan |
| ComparisonAgent | No | Compare both plans |
| ReviewerAgent | **Yes**, plus rules | Final checks |
| BriefAgent | **Yes** | Report |
| RoutingAgent, PlacementAgent, SpectrumAgent | No | Network planning |

**Why several agents and not one big prompt?** Each one is easier to test, replace and explain. If one AI step fails, only that step uses its backup.

## 5.3 LangGraph: connecting the agents

**What it is:** a library for building a workflow as a graph. Boxes are **nodes** (agents) and arrows are **edges** (what runs next). All nodes share one **state**, which is like a shared notebook. **Where:** `agents/graph_agent.py`.

```
analyzer --> optimizer (AI) --+
         --> quantum ---------+--> comparison --> reviewer --> END
```

- **Fan-out:** after the analyzer, two agents start together, so the total time is the slower one, not the sum.
- **Fan-in:** the comparison waits for both.
- **Re-entry:** when a person requests changes, the graph starts at the optimizer. The cause and the quantum answer are kept.

**Without LangGraph** you would write this ordering and waiting code by hand.

## 5.4 Concepts used to make AI output safe

| Concept | What it means | Example here |
|---|---|---|
| **Prompt** | Instructions plus data | "You are a telecom network analyst. Using only the supplied KPI data..." |
| **System and user message** | Rules go in one, data in the other | `config/settings.py` |
| **Structured output** | Ask for JSON, not free text | `{"selected_actions": ["tilt","power"], ...}` |
| **Schema validation** | Check the JSON has the right fields | A missing or extra field is refused |
| **Closed list of actions** | AI can only choose from 8 fixes | `"reboot"` is refused as an unknown ID |
| **Grounding check** | Compare quoted numbers with real data | If AI says SINR = 9 but it is 1, the answer is refused |
| **Fallback** | A rule-based answer if AI fails | Labelled "Rule-based (AI unavailable)" |
| **Human in the loop** | A person approves | Section 10 |

## 5.5 Concepts used to call the AI reliably

- **Timeout:** stop waiting after 90 seconds.
- **Retry:** try up to 4 more times if the API is busy (HTTP 429 or 529) or has a server error.
- **Semaphore:** a gate that lets only 2 calls through at a time. Like a shop with 2 billing counters: the third customer waits. This helps with free-plan limits.
- **Stop-reason check:** if the answer was cut off (`max_tokens`) or declined (`refusal`), it is not used.
- **Effort:** both models think first. The project sets effort to "low", so answers are quicker and cheaper.
- **Fallback model (Claude only):** if Claude declines a request, the API tries a fallback model inside the same call.
- **Key safety:** the key is in `.env`, which git ignores. Old `AI_*` settings from earlier providers are ignored, so an old key is never sent to a different provider.

## 5.6 The greedy backup plan

**Greedy algorithm:** always take the best next step. Add the fix with the biggest score gain, then the next, and stop when nothing helps.

**Example:** you have ₹100 and buy the best-value item first, then the next. It is quick and usually good, but not always the best.

**Measured:** in 395 incident windows, greedy found the exact best plan in **389** and missed it in **6**. So this small problem is already easy for a simple classical method. Say this honestly if a judge asks.

---

# 6. The scoring formula (QUBO)

This is the heart of the AI and quantum comparison. **Where:** `agents/action_plan.py`.

## 6.1 The question

There are 8 possible fixes. Each one is either used (1) or not used (0). That gives 2 x 2 x 2 x 2 x 2 x 2 x 2 x 2 = **256 possible plans**. Which plan is best?

| Fix | Mainly helps | Owner | Cost | Risk |
|---|---|---|---|---|
| Adjust antenna tilt | RSRQ, SINR, CQI | RF | 1.5 | medium |
| Reduce neighbour power | SINR, RSRQ, CQI | RF | 1.5 | medium |
| Move to a cleaner sub-band | SINR, CQI, Throughput | RF | 2.5 | medium |
| Load-balance to neighbours | Congestion, Throughput, Latency | Capacity | 1.5 | low |
| Reroute backhaul traffic | Latency, PacketLoss | Transport | 1.5 | medium |
| QoS traffic shaping | Congestion, Latency, PacketLoss | NOC | 0.8 | low |
| Activate an extra carrier | Throughput, Congestion | Capacity | 3.0 | medium |
| Activate a standby small cell | Throughput, Congestion, RSRQ | Field | 4.0 | high |

**QoS** (Quality of Service) means giving important traffic, such as voice, priority over less important traffic.

## 6.2 What is QUBO?

**QUBO** means *Quadratic Unconstrained Binary Optimisation*.

- **Binary:** each choice is 0 or 1.
- **Quadratic:** pairs of choices can affect each other.
- **Unconstrained:** rules are written as penalties, not as hard limits.
- **Optimisation:** find the best total.

```
score = sum of (benefit - cost) for each chosen fix
        - sum of (overlap + conflict + 0.6) for each chosen pair
```

- **Benefit** = 10 x effect x weight of the broken KPI.
- **Overlap:** two fixes for the same KPI do not count twice.
- **Conflict:** sub-band with extra carrier costs 6.0. Tilt with small cell costs 2.0.
- **0.6:** every extra pair of changes in the same window adds work.

## 6.3 Worked example: INC-0002

The weights are RSRQ 0.76 and CQI 0.52 (from section 4.2).

- **Tilt alone:** 10 x (0.6 x 0.76 + 0.3 x 0.52) - 1.5 = **4.62**
- **Power alone:** 10 x (0.4 x 0.76 + 0.4 x 0.52) - 1.5 = **3.62**
- **Overlap of the pair:** 5 x (0.4 x 0.76 + 0.3 x 0.52) = 2.30. Add 0.6, so the penalty is **2.90**
- **Both together:** 4.62 + 3.62 - 2.90 = **5.34**

5.34 is higher than either fix alone, so the best plan is both. The program gives the same number.

**Used today:** rules, run-books, or classical solvers. **Advantage of QUBO:** the same formula can be given to AI, to a classical computer and to a quantum computer, so the comparison is fair. **Limit:** the effects and costs are chosen by the project author. They are not learned from real repairs.

---

# 7. Quantum computing

**Where:** `agents/quantum_engine.py` (the engine) and `agents/quantum_agent.py` (the incident problem).

## 7.1 Basic ideas

| Concept | Simple meaning | Example here |
|---|---|---|
| **Bit** | 0 or 1 | A light switch |
| **Qubit** | Can be in a mix of 0 and 1 until measured | One fix = one qubit |
| **Superposition** | Many possibilities held together | 8 qubits hold all 256 plans |
| **Amplitude** | A number for each possibility; its size squared is the probability | 256 numbers |
| **Interference** | Amplitudes can add up or cancel | Good plans grow, bad plans shrink |
| **Entanglement** | Qubits are linked and must be described together | Two fixes that affect each other |
| **Gate** | One operation on qubits | RX, RY, RZ, RZZ |
| **Measurement** | You see one definite answer | One plan, for example `11000000` |
| **Shot** | Run and measure once | 200 shots per round |
| **Circuit depth** | How many layers of gates | More depth means more noise on real chips |

**A common mistake:** a quantum computer does not simply "try all answers and give you the best". When you measure, you get only one random answer. The algorithm must first make the good answers more likely.

## 7.2 Turning the problem into physics: the Ising model

Physics uses spins of +1 and -1, not 0 and 1. The change is `x = (1 - z) / 2`, so x = 0 becomes z = +1 and x = 1 becomes z = -1.

Physical systems prefer **low energy**, so the code uses `energy = -score`. The best plan is then the lowest energy (the **ground state**). The energy formula is called the **Hamiltonian**.

**Example with tilt (x1) and power (x2):**

| x1 | x2 | Energy |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 0 | -4.62 |
| 0 | 1 | -3.62 |
| 1 | 1 | **-5.34** (lowest, so best) |

## 7.3 BF-DCQO: the main algorithm

**Full name:** Bias-Field Digitized Counterdiabatic Quantum Optimisation (published in 2024, arXiv:2405.13898).

![BF-DCQO loop](guide-images/bfdcqo.svg)

Take the name one part at a time.

**Adiabatic evolution.** Start with an easy problem whose best answer is known. Slowly change it into the hard problem. If the change is slow enough, the system stays in the best state. *Like carrying a full glass of water: walk slowly and nothing spills.*

**Counterdiabatic.** Going slowly needs a very long circuit. A counterdiabatic term is an extra push that cancels the "spill", so you can go fast. *Like tilting the glass to balance it while you run.*

**Digitized.** The smooth change is cut into small gate steps. This is called **Trotterization**. The project uses 4 steps.

**Bias field.** After each round, look at the best 10% of answers. If qubit 3 is mostly 1 in those answers, push qubit 3 towards 1 in the next round. Taking only the best part is called **CVaR** (Conditional Value at Risk).

**The steps in the code:**

1. Start with no bias, so all plans are equally likely.
2. Run the circuit with 4 Trotter steps.
3. Measure 200 times.
4. Keep the best 20 results and calculate the new bias.
5. Repeat for up to 12 rounds. Stop after 3 rounds with no better answer.
6. Return the best plan that was measured.

**Measured for INC-0001:** the chance that one shot gives the best plan grew like this:

```
round 1:  2.1%
round 2: 28.9%
round 3: 53.1%
round 4: 53.1%     (random guessing: 0.39%)
```

## 7.4 QAOA: the older method, used for comparison

**QAOA** (Quantum Approximate Optimisation Algorithm, 2014) repeats two layers:

- the **cost layer** marks good and bad plans,
- the **mixer layer** moves probability between plans.

Each layer has an angle. A classical optimiser called **COBYLA** changes the angles many times to find good ones. *Like tuning an old radio: turn the knob, listen, turn again.*

| | BF-DCQO | QAOA |
|---|---|---|
| Needs angle tuning | No | Yes |
| Learns from | Best measured answers | Average energy |
| Best plan per shot, INC-0001 (measured) | **53.1%** | 4.4% |
| Average over 49 sampled incidents (measured) | **55%** | 9% |
| Found the best plan in those 49 | 49 of 49 | 49 of 49 |
| Time for INC-0001, simulated (measured) | 65 ms | 3,863 ms |

## 7.5 Checking every answer

For small problems the project also calculates all possible answers on the CPU. This is **exact enumeration** (brute force). It gives the true best, so "best" is checked, not assumed.

## 7.6 The simulator

A **state-vector simulator** stores every amplitude and applies each gate as arithmetic, using numpy. There is no noise. Memory doubles with each extra qubit:

- 8 qubits: 256 numbers
- 18 qubits: 262,144 numbers (the project's limit)
- 50 qubits: about 1,000,000,000,000,000 numbers, too many for this method on a normal computer

## 7.7 Two advanced details

- **Walsh–Hadamard transform.** Some planning costs involve three or more choices at once, so they are not a QUBO. This transform rewrites any cost table into quantum-friendly terms without approximation.
- **Commutators and Pauli algebra.** In quantum maths the order of operations matters (A then B can differ from B then A). The code measures this difference to calculate how strong the counterdiabatic push should be.

## 7.8 What is used today, and is quantum better?

**Used today:** classical solvers, rules and engineers.

**What this project adds:** a recent quantum algorithm, an older one, and an exact check, all on the same real task.

**Honest answer:** quantum is **not** better here. With 256 plans, a normal computer checks everything instantly. A possible advantage is for far larger problems, and that is not proven yet. The real value of this project is the fair comparison and a workflow that is ready if hardware improves.

---

# 8. Qiskit and IBM quantum computers

**What is Qiskit?** IBM's free Python toolkit for quantum circuits. **Where:** `agents/qiskit_backend.py`.

**Why use it when there is already a simulator?**

1. To check the project's own simulator with a trusted tool.
2. To run on real IBM quantum computers.

**What happens when you press Run:**

1. The same circuit is built gate by gate in Qiskit.
2. The two results are compared using **fidelity** (1.0 means identical). **Measured: 1.0**
3. The circuit is **transpiled**: translated into the few gates a real chip understands (`rz`, `sx`, `x`, `cz`). *Like translating a recipe for a kitchen that has only four tools.*
4. It runs on the simulator or in IBM's queue.
5. The page shows how often the best plan appeared.

**Measured on the simulator (INC-0001, 1,000 shots):** the best plan appeared in 53.3% of shots; the expected value was 53.1%. The circuit has 336 two-qubit operations before translation and 672 `cz` gates after it, with depth 1,641.

**How many shots are enough?** To be 99% sure of seeing the best plan at least once:

```
shots = ln(0.01) / ln(1 - p)       p = 0.531 gives 7 shots
```

**Real hardware results** (from the project's knowledge base; I did not run these again):

| Machine | Shots on the best plan |
|---|---|
| Ideal simulator | about 53% |
| IBM ibm_fez | 0.4% |
| IBM ibm_marrakesh | 0.3% |
| Random guessing | 0.39% |

**What this means:** on real hardware the result was no better than guessing. The circuit is too long, and each gate adds a small error (**noise**). This is a true and useful finding. Do not present it as a success on hardware.

**Other terms:**

- **OpenQASM:** a text format for circuits. The app shows it, and you can paste it into IBM's tools.
- **Sampler:** the Qiskit part that runs a circuit and returns measured results.
- **QPU:** Quantum Processing Unit, the quantum chip.
- **Backend:** the machine or simulator that runs the circuit.

Only a signed-in approver can send a job to IBM, because it uses the team's limited minutes.

---

# 9. Post-quantum cryptography (PQC)

**Where:** `agents/pq_crypto.py`, `agents/audit_trail.py`, and the *Quantum security* tab.

## 9.1 What is PQC?

**PQC** means new cryptography that should stay safe even against a large quantum computer. It runs on **normal computers**. It does not need a quantum computer.

> **Do not mix these up.** Section 7 uses quantum computing to *solve* a problem. Section 9 *protects* data from future quantum computers. They are separate features.

## 9.2 Why do we need it?

| Quantum algorithm | What it breaks | Effect |
|---|---|---|
| **Shor's algorithm** (1994) | RSA, Diffie-Hellman, elliptic curves | Fully broken by a large enough quantum computer |
| **Grover's algorithm** (1996) | Searching for secret keys | AES-256 becomes roughly as strong as 128 bits, which is still safe |

No quantum computer today is large enough. But there is a risk now: **harvest now, decrypt later**. An attacker can record encrypted data today and open it years later.

NIST, the US standards body, published the first PQC standards in **August 2024**: FIPS 203 (ML-KEM), FIPS 204 (ML-DSA) and FIPS 205 (SLH-DSA).

## 9.3 Basic cryptography ideas

| Concept | Meaning | Comparison |
|---|---|---|
| **Symmetric encryption** | The same key locks and unlocks | One house key |
| **Public-key cryptography** | A public key anyone can use, and a private key only you hold | A letterbox: anyone can post, only you can open |
| **Key exchange / KEM** | Two sides get the same secret key | Agreeing on a house key safely |
| **Digital signature** | Proves who approved something and that it was not changed | A seal that cannot be copied |
| **Hash** | A short fingerprint of data | Any small change gives a new fingerprint |
| **Nonce** | A number used only once | A ticket number |

**Example of today's key exchange (Diffie-Hellman) with tiny numbers.** Public: p = 23, g = 5.

- Tower's secret is 6. It sends 5^6 mod 23 = **8**
- NOC's secret is 15. It sends 5^15 mod 23 = **19**
- Tower calculates 19^6 mod 23 = **2**. NOC calculates 8^15 mod 23 = **2**

Both now have the secret 2, and it was never sent. With real sizes, normal computers cannot work backwards. Shor's algorithm could.

## 9.4 ML-KEM-768: sharing a key safely (FIPS 203)

**What it is:** *Module-Lattice Key Encapsulation Mechanism*. It was called **Kyber** before it became a standard.

**The hard problem: Learning With Errors.** Solving normal equations is easy. If someone adds a small random error to each equation, it becomes extremely hard at large sizes, even for known quantum algorithms.

**Toy example (mod 17).** This shows the idea only; it is not secure.

1. The NOC's private key is s = (1, 2).
2. Public matrix A = [[2, 7], [4, 1]]. Then A x s = (16, 6).
3. Add small errors (1, -1). The public key is t = (0, 5).
4. The tower wants to send bit **1**. A 1 is written as 8, about half of 17. A 0 is written as 0.
5. Using its own random values r = (1, 1) and a small error (0, 1), it sends u = (6, 9) and v = 0 + 5 + 8 = **13**.
6. The NOC calculates v - s·u = 13 - (6 + 18) = -11, which is **6** mod 17.
7. 6 is closer to 8 than to 0, so the bit is **1**. Correct.

The errors do not stop the NOC because it has s. An attacker without s cannot separate the errors from the message.

**The real version** uses polynomials with 256 coefficients, modulus 3329, and a 3 x 3 matrix (3 x 256 = 768, which gives the name).

**The three operations:**

- **KeyGen:** make a public key (1,184 bytes) and a private key.
- **Encapsulate:** use the public key to make a random 32-byte secret and a ciphertext (1,088 bytes).
- **Decapsulate:** use the private key to get the same secret.

## 9.5 ML-DSA-65: signing (FIPS 204)

**What it is:** *Module-Lattice Digital Signature Algorithm*. It was called **Dilithium**.

**How it works, in simple steps:**

1. The signer picks a secret random mask **y** and calculates a commitment from it.
2. The message and the commitment are hashed. This gives a **challenge c** that the signer cannot choose.
3. The signer calculates **z = y + c x secret**.
4. If z could leak something about the secret, throw it away and start again. This is called **rejection sampling**, or "Fiat-Shamir with aborts".
5. Anyone with the public key can check that z matches the challenge and is small enough.

*Like proving you know a password by answering a question that only the password holder could answer, without saying the password.*

**The name 65:** the internal matrix is 6 x 5. Its security target is NIST level 3, comparable to AES-192.

**Example here:** when the manager approves INC-0001, the text "INC-0001, Approved, ai, plan fingerprint..." is signed. If someone changes "ai" to "quantum", the check fails.

## 9.6 The other algorithms

| Algorithm | What it does | How it works, simply | Where used |
|---|---|---|---|
| **X25519** | Key exchange used today | Diffie-Hellman on an elliptic curve | Second half of the hybrid key |
| **HKDF-SHA256** | Turns secrets into one clean key | Extracts, then expands using a hash | Mixes both secrets |
| **AES-256-GCM** | Encrypts the file and detects changes | Scrambles blocks with a 256-bit key and adds a 16-byte tag | KPI file |
| **SHA3-256** | Fingerprint of data | Absorbs data into a large state and squeezes out 32 bytes | Audit chain, key fingerprints |
| **scrypt** | Stores codes safely | Slow and uses much memory on purpose, so guessing is expensive | Approver codes |
| **Ed25519** | Signature used today | Elliptic curve | Speed comparison only |

**Associated data (AAD).** AES-GCM can also protect text that is not encrypted. The project puts the file name there. I tested opening a file under a different name: it was **refused**.

## 9.7 Hybrid encryption: the full recipe

![Hybrid encryption](guide-images/hybrid.svg)

1. Each tower signs its own rows with its own ML-DSA-65 key.
2. ML-KEM-768 makes secret 1.
3. X25519 makes secret 2.
4. HKDF mixes both into one AES key.
5. AES-256-GCM encrypts the signed file.
6. It sends: label (4) + X25519 key (32) + ML-KEM ciphertext (1,088) + nonce (12) + encrypted content + tag (16). The encryption adds **1,152 bytes**, and the four signatures add **13,273 bytes**.
7. The NOC opens the file and checks every tower's signature.

**Why sign as well as encrypt?** The NOC's public key is not secret, so anyone could encrypt a false file for the NOC. Only the real tower has its signing key. *Encryption is the sealed envelope; the signature is the sender's own handwriting.* The signature also covers the file name and tower, so rows cannot be moved to another file or tower.

**Why both?** ML-KEM is new, so a weakness might still be found. X25519 is old and trusted, but quantum computers could break it. An attacker must break **both**. *Like two different locks on one door.*

**Tested:** I changed one bit of an encrypted file, and it was **refused**. An unsigned file, a moved row, and data signed by the wrong tower were also **refused**.

## 9.8 Today, this project, and the advantage

| Job | Commonly used today | In this project | Advantage | Cost |
|---|---|---|---|---|
| Share a key | X25519 or P-256 | ML-KEM-768 **+** X25519 | Protects against "harvest now, decrypt later" | 1,088 more bytes |
| Sign | RSA, ECDSA, Ed25519 | ML-DSA-65 | A future quantum computer cannot forge approvals | Signature 3,309 bytes instead of 64 |
| Encrypt | AES-128 or AES-256 | AES-256-GCM | Already strong enough | None |

PQC is not only in this project. Major browsers and cloud services already use the hybrid X25519 + ML-KEM-768 for many web connections. In mobile networks the change is still at an earlier stage.

**Measured on this computer (average of 50 runs):**

| Method | Quantum-safe | Public key | Data sent | Times |
|---|---|---|---|---|
| X25519 | No | 32 B | 32 B | make keys 0.037 ms, agree 0.033 ms |
| ML-KEM-768 | Yes | 1,184 B | 1,088 B | make keys 0.158 ms, open 0.062 ms |
| Ed25519 | No | 32 B | 64 B | sign 0.040 ms, verify 0.112 ms |
| ML-DSA-65 | Yes | 1,952 B | 3,309 B | sign 0.322 ms, verify 0.093 ms |

**Conclusion:** all are under 1 ms. The main cost of PQC is **size**, not speed.

## 9.8b Attack lab: eight attacks and what stops them

The **Attack lab** tab (`frontend/src/security/AttackLab.jsx`, `agents/attack_lab.py`,
`api/lab_routes.py`) runs eight attacks against a copy of the tower-to-NOC link. Every
check uses the project's real ML-KEM-768 + X25519, AES-256-GCM, ML-DSA-65, SHA3-256 and
scrypt code; live incidents, keys and approver codes are never touched.

A lab KPI report carries the tower, a sequence number, the time and the 8 KPI values. The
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
| Rewrite history | Changes and deletes audit records (on a copy) | ML-DSA-65 signatures, SHA3-256 chain, signed record count |

**Honest points.** PQC does not stop a flood by itself: rate limits and the quick check do,
and PQC makes sure no fake is ever believed. The DDoS run uses a virtual 10-second clock and a
gateway that serves 250 requests per second, so it finishes in about a second; the crypto
checks inside it are real. Typical result with 500 bots × 10 requests/s: shields off, about 10%
of tower reports arrive; shields on, 100% arrive and ~49,600 of 50,000 requests are dropped
at the edge without any crypto work. The batch pipeline (Process next file) reads files from
disk and does not pass through this lab gateway.

## 9.9 Where 5G is at risk

| Part of 5G | Today | Risk | Replacement |
|---|---|---|---|
| Hidden subscriber identity (SUCI) | Elliptic curve | High | ML-KEM, being studied |
| Core network links | TLS 1.3 with elliptic curve | High | Hybrid TLS |
| Backhaul (IPsec) | Diffie-Hellman | High | Extra ML-KEM exchange |
| Software signatures | RSA, ECDSA | Medium | ML-DSA or SLH-DSA |
| SIM authentication | 128-bit shared key | Low | 256-bit key |
| Radio encryption | 128-bit ciphers | Low | 256-bit ciphers |

This table is information in the app. Only the file link and the signatures are actually built.

---

# 10. Approval, sign-in and audit trail

## 10.1 Who approves?

| Situation | Decision |
|---|---|
| High severity | NOC Shift Manager must approve |
| Plan has a medium-risk or high-risk fix | A person must approve |
| AI asks for approval, or the reviewer finds a problem | A person must approve |
| Only low-risk fixes on a non-high incident | Approved automatically, and still signed |

This is called **human in the loop**. Python rules decide it, so the AI can ask for more approval but can never remove it.

**Role-based access control (RBAC):** what you can do depends on your role. An RF engineer cannot approve a high-severity incident. The server checks this, not only the screen.

**Who gets the work?** The role that owns the most fixes in the plan.

## 10.2 Sign-in

- Each person has a code such as `K7QM-2PXD`.
- The server stores only a **salted scrypt hash**. A **salt** is random data added before hashing, so two equal codes get different hashes.
- The comparison is **constant-time**: it takes the same time whether the first or last character is wrong, so timing gives no clue.
- Five wrong codes **lock** the role for up to 60 seconds, which stops fast guessing.

## 10.3 The hash-chained audit trail

![Audit chain](guide-images/chain.svg)

Each record holds the hash of the record before it, and is signed with ML-DSA-65. *Like numbered pages where each page also has a photo of the previous page.*

**Is this a blockchain?** No. It uses the same chain idea, but there is one server, no mining and no network of copies.

**Canonical JSON:** `{"a":1,"b":2}` and `{"b":2,"a":1}` mean the same but have different hashes. The code always sorts the fields first, so the hash is stable.

**Plan digest:** a fingerprint of the whole plan: actions, score, written steps and reasons. If anything changes after signing, the plan cannot be approved.

**Signed record count:** a chain alone cannot show that its last records are gone. So the system also signs how many records exist and which one is newest.

**Start over** needs sign-in. It clears the incidents but keeps the audit trail, and adds a record of who did it.

**What I tested:**

| Test | Result |
|---|---|
| Change the chosen solution in a record | Detected |
| Remove a record from the middle | Detected |
| Change the actions of a signed plan | Approval refused |
| Remove the **last** record | Detected |
| Change only the written steps of a plan | Approval refused |
| Press *Start over* without sign-in | Refused |

**Used today:** normal database logs that an administrator can edit. **Advantage here:** changes leave proof. **Limit:** the trail and its count are on the same server. A real system should also send the count to a separate machine.

---

# 11. Network planning

These tools use no AI. Each has a classical answer and an optional quantum answer. All use the made-up map in `data/network_topology.json`.

**What-if scenarios:** normal, flood (2 towers fail), stadium (crowd), fibre cut, and interference.

## 11.1 Routing and congestion

**Where:** `agents/routing_agent.py`

**Backhaul** is the link from a tower to the core network, by fibre or microwave radio.

**Concept 1: graph.** Towers are points and links are lines. Each line has a delay and a capacity.

**Concept 2: Dijkstra's algorithm.** It finds the shortest path. Always continue from the closest point reached so far. A **priority queue** (`heapq`) gives the closest point quickly. *This is the basic idea behind map navigation.*

**Concept 3: queueing delay.** A busy link becomes slow:

```
delay = base delay / (1 - utilisation)
```

Example with a 1 ms link: 50% full gives 2 ms, 78% gives 4.5 ms, 90% gives 10 ms.

**The method:** traffic from each tower is split into 20 parts. Each part takes the fastest path at that moment. As a link fills, its delay rises, and the next parts go elsewhere. *Like cars leaving a jammed highway.*

**Used today:** often the shortest path with fixed weights, plus traffic-engineering tools. **Measured results:**

| Scenario | Busiest link | Average delay |
|---|---|---|
| Normal | 112% → 78% | 34.7 → 4.5 ms |
| Flood | 162% → 89% | 178.6 → 16.2 ms |
| Stadium | 129% → 84% | 53.1 → 7.1 ms |
| Fibre cut | 112% → 60% | 76.0 → 6.7 ms |

It also gives advice: reroute, move users to neighbours, add capacity, or shape traffic.

## 11.2 Tower placement

**Where:** `agents/placement_agent.py`

**Question:** what is the smallest number of new sites that covers enough people?

- **Demand map:** each population centre is a smooth hill (a **Gaussian**, or bell shape) on a 1 km grid.
- **Maximal covering location problem:** choose k circles that cover the most demand.
- **MILP** (Mixed-Integer Linear Programming): some variables must be whole numbers, because you cannot build half a tower. The **HiGHS** solver in scipy finds the best answer. It uses **branch and bound**: split the problem into parts and drop parts that cannot win.
- **Loop:** try 1 site, then 2, then 3, until the target is reached.
- **Disaster mode:** remove failed towers and place **COWs** (Cells On Wheels, which are mobile towers).

**Measured:** normal network 76% → 96% with 3 new sites. Flood: coverage falls to 46%, and 4 COWs restore it to 78%.

## 11.3 Spectrum allocation

**Where:** `agents/spectrum_agent.py`

**Spectrum** is the range of radio frequencies. Here it is 100 MHz in band **n78** (3.5 GHz). If two nearby cells use the same frequency, they disturb each other.

| Concept | Meaning | Example |
|---|---|---|
| **Sector** | A tower has 3 antennas facing different ways | 4 towers x 3 = 12 sectors |
| **Small cell** | A small, low-power cell for busy places | 6 in the city centre |
| **Path loss** | Signal gets weaker with distance | At 1.5 km: 128 + 35 x log10(1.5) = 134 dB |
| **Antenna pattern** | Strong in front, weak at the side | 60° off centre loses about 10 dB |
| **Thermal noise** | Natural radio noise | -174 dBm per Hz |
| **Reuse-1** | All cells use the whole band | Most spectrum, most interference |
| **Reuse-3** | Each sector uses one third | Less interference, less spectrum |

**Shannon capacity** gives the maximum possible speed:

```
capacity = bandwidth x log2(1 + SINR)
```

Example with 100 MHz: at SINR 0 dB, log2(2) = 1, so 100 Mbps. At 15 dB, log2(32.6) = 5.03, so 503 Mbps. The project uses 75% of this, because real equipment does not reach the limit.

**Local search:** change one cell's channel; keep the change if the total improves; stop when nothing helps. It starts 6 times from different points, because one start can get stuck at a "good but not best" answer.

**Proportional fairness:** the code adds up the *logarithm* of the speeds. Going from 10 to 20 Mbps then counts as much as from 100 to 200, so weak cells are not ignored.

**Measured, normal network:** worst cell **46 → 199 Mbps**, and total capacity 5,430 → 5,785 Mbps compared with reuse-1. Reuse-3 gives only 2,847 Mbps.

## 11.4 The quantum answers for planning

| Planner | One qubit means | Qubits |
|---|---|---|
| Routing | One step of traffic split between two paths | up to 16 |
| Placement | Use this candidate site or not | 14 |
| Spectrum | Full band or own sub-band | up to 18 |

**Measured in all 15 cases** (3 planners x 5 scenarios): BF-DCQO found the best answer to its own question in **14 of 15**. The exception was normal routing, where it was 0.01% short.

**But the classical method was equal or better in practice**, because it can choose from more options. In the stadium routing case, quantum gave 35.1 ms and classical gave 7.1 ms.

---

# 12. The project assistant (chatbot)

**Where:** `api/project_assistant.py` and `knowledge_base/project_knowledge.json`

**RAG** (Retrieval-Augmented Generation) means: first *find* relevant facts, then ask the AI to answer *using only those facts*. *Like an open-book exam.*

1. Remove common words such as "the" and "is" (**stop words**).
2. Cut words to their root (**stemming**): "routing" becomes "rout".
3. Score each fact: a keyword match is 4 points, a title match 2, a text match 1.
4. Send the best facts to the AI, labelled S1, S2 and so on.
5. The AI answers with those labels, and the page lists the sources.
6. If the AI is not available, the best matching sentences are shown.
7. If nothing matches, it says it does not know.

**Used today:** most RAG systems use **embeddings** and a vector database to match by meaning. This project uses simple keyword matching. **Advantage:** no extra service, easy to understand. **Limit:** a question with completely different words may find nothing.

---

# 13. Backend and frontend concepts

## Backend

| Concept | Meaning | Where |
|---|---|---|
| **REST API** | The screen asks the server through web addresses | `api/` |
| **GET and POST** | Read data / do something | `GET /api/ops/status`, `POST /api/ops/batches/next` |
| **HTTP status codes** | 401 not signed in, 403 not allowed, 404 not found, 409 wrong state, 422 bad input | All routes |
| **Async** | Do other work while waiting | Agents, scheduler |
| **Thread** | Run slow work beside the main program | AI calls, IBM jobs |
| **Lock** | Only one task changes data at a time | Two clicks cannot process one file twice |
| **Dependency injection** | FastAPI runs the sign-in check before the function | `Depends(require_approver)` |
| **Event sink** | Agents report progress to one place | Activity log |
| **Caching** | Keep a result and reuse it | Map file, keys, benchmark |
| **Path check** | A file name cannot point outside its folder | IngestAgent |
| **In-memory state** | Data is lost on restart | Incidents, audit trail |
| **Fixed random seed** | The same "random" result each time | Repeatable quantum results |
| **Unit tests and mocks** | Automatic checks with fake AI replies | `agents/test_*.py`, `api/test_*.py` |

**Main API groups:** `/api/ops` (incidents), `/api/security` (login, audit, link, benchmark), `/api/network` (planning), `/api/qiskit` (quantum runs), `/api/towers` (data, forecast), `/api/chat` (assistant).

## Frontend

| Concept | Meaning | Where |
|---|---|---|
| **Component** | A reusable piece of screen | `TowerCards`, `DecisionForm` |
| **State and hooks** | Memory of a component | `useState`, `useEffect` |
| **Polling** | Ask the server again every few seconds | `usePolling`, every 2 to 4 seconds |
| **Hash routing** | Pages chosen by the part after `#` | `#/approvals/INC-0001` |
| **Dev proxy** | Vite passes `/api` calls to Python | `vite.config.js` |
| **sessionStorage** | Data kept until the tab closes | Signed-in approver |
| **SVG** | Drawing with code | Maps of links, towers and cells |

---

# 14. Every Python library: why and where

## 14.1 Installed libraries

| Library | Installed version | Why it is used | Where |
|---|---|---|---|
| **fastapi** | 0.165.1 | Builds the web API; checks input; creates API docs | All of `api/` |
| **uvicorn** | 0.55.0 | The web server that runs FastAPI | `run.py` |
| **pydantic** | 2.14.4 | Defines and checks data shapes | Every agent and API input |
| **langgraph** | 1.2.25 | Runs agents as a graph, with parallel steps | `agents/graph_agent.py` |
| **anthropic** | 2.25.0 | Official Claude API SDK: Messages API calls, retries and error types |
| **openai** | 3.63.0 | Calls Groq's OpenAI-compatible API (free tier); retries and error types | `config/`, `agents/base.py`, `api/` |
| **python-dotenv** | 1.2.4 | Loads keys and settings from `.env` | `config/settings.py` |
| **pandas** | 2.3.3 | Reads and averages CSV tables | Ingest, network model, API, scripts |
| **numpy** | 2.5.5 | Fast number arrays | Quantum engine, forecast, all planners |
| **scipy** | 1.18.1 | `minimize` (COBYLA) for QAOA; `milp` (HiGHS) for placement | `quantum_engine.py`, `placement_agent.py` |
| **qiskit** | 2.3.1 | Builds, translates and simulates circuits | `agents/qiskit_backend.py` |
| **qiskit-ibm-runtime** | 0.52.1 | Sends jobs to real IBM machines | `agents/qiskit_backend.py` |
| **cryptography** | 51.0.1 | ML-KEM, ML-DSA, X25519, AES-GCM, HKDF | `agents/pq_crypto.py` |
| **uuid-utils** | 0.14.0 | Not used directly; LangChain needs it. Version fixed because Windows blocks newer builds | `requirements.txt` only |
| **ormsgpack** | 1.12.1 | Not used directly; LangGraph needs it to store state. Fixed for the same reason | `requirements.txt` only |
| **httpx** | 0.29.0 | Makes a fake HTTP error in a test | `api/test_project_assistant.py` |
| **streamlit**, **plotly** | not installed | Only in the old dashboard, which is not used now | `dashboard/old/` |

**Why these and not others?**

- **FastAPI, not Flask:** it supports async and checks input automatically. Agents spend much time waiting, so async helps.
- **Qiskit is loaded only when needed** (a **lazy import**), so the app still starts if Windows blocks it.
- **numpy for the quantum engine:** a quantum state is a list of numbers, and numpy works on the whole list at once. This is called **vectorisation** and is much faster than a Python loop.

## 14.2 Built-in Python modules

These come with Python. No installation is needed.

| Module | Why and where |
|---|---|
| `asyncio` | Run agents together, scheduler, locks (`operations.py`, `base.py`) |
| `threading` | Locks and the 2-call gate (`settings.py`, `pq_crypto.py`, `audit_trail.py`, `qiskit_backend.py`) |
| `hashlib` | SHA3-256 and scrypt (`pq_crypto.py`, `audit_trail.py`, `tower_link.py`) |
| `hmac` | Constant-time comparison of codes (`pq_crypto.py`) |
| `secrets` | Secure random keys, codes and nonces (`pq_crypto.py`) |
| `random` | Normal random numbers for spectrum restarts and tests; never for security |
| `base64` | Turn signature bytes into text (`audit_trail.py`) |
| `json` | Prompts, AI replies, data files, records to sign |
| `re` | Find patterns in text: AI replies, chatbot questions |
| `math` | Logarithms, angles, normal curve |
| `heapq` | Priority queue for Dijkstra (`routing_agent.py`) |
| `itertools` | All pairs and combinations (scoring, forecast) |
| `collections` | `Counter` (choose the owner), `deque` (last 300 events), `defaultdict` (tests) |
| `functools` | `lru_cache`, to remember results |
| `statistics` | `median` time gap between readings (`forecast_agent.py`) |
| `dataclasses` | Small fixed records: rules and actions |
| `typing` | Type hints such as `Literal["ai", "quantum"]` |
| `__future__` | Modern type-hint behaviour |
| `datetime` | Times, and Indian time in reports |
| `time` | Measure how long things take |
| `pathlib`, `os` | File paths and environment settings |
| `io` | Read a decrypted CSV from memory without writing it to disk |
| `copy` | Copy the audit trail for the tamper test |
| `inspect` | Check whether an event function is async (`base.py`) |
| `uuid` | Short ID for each Qiskit run |
| `contextlib` | Start-up step of the API (`api/main.py`) |
| `argparse` | Command options in `make_batches.py` |
| `unittest`, `tempfile`, `types` | Tests, temporary folders, fake objects |

---

# 15. Every frontend package: why and where

| Package | Why |
|---|---|
| **react** 18 | Builds the screen from components |
| **react-dom** 18 | Puts React components into the web page |
| **lucide-react** | Icons |
| **vite** 6 | Fast development server and build tool |
| **@vitejs/plugin-react** | Lets Vite understand React's JSX |
| **tailwindcss** 3 | Ready-made style classes and base styles |
| **postcss** | Processes the CSS; Tailwind runs inside it |
| **autoprefixer** | Adds prefixes so CSS works in more browsers |

There is no chart library. Maps are drawn with SVG and bars with CSS.

---

# 16. File map

| Folder or file | What it holds |
|---|---|
| `run.py` | Starts the API on port 8000 |
| `config/settings.py` | AI provider settings and the one function that calls AI |
| `agents/operations.py` | The coordinator: files, incidents, approvals, work |
| `agents/batch_source.py` | Encrypted transfer and averages |
| `agents/monitor_agent.py`, `detection_agent.py`, `forecast_agent.py` | Rules, detection, forecast |
| `agents/analyzer_agent.py`, `optimizer_agent.py`, `reviewer_agent.py`, `brief_agent.py` | The four AI agents |
| `agents/action_plan.py` | The 8 fixes and the scoring formula |
| `agents/quantum_engine.py`, `quantum_agent.py`, `quantum_planning.py` | Quantum solver |
| `agents/qiskit_backend.py` | Qiskit and IBM |
| `agents/comparison_agent.py` | AI compared with quantum |
| `agents/graph_agent.py` | LangGraph workflow |
| `agents/pq_crypto.py`, `audit_trail.py`, `tower_link.py` | PQC, the signed trail and tower signatures |
| `agents/routing_agent.py`, `placement_agent.py`, `spectrum_agent.py`, `network_model.py` | Planning |
| `api/` | Web addresses, sign-in check, chatbot |
| `scripts/` | Create the demo files |
| `frontend/src/` | The six pages and the chat panel |

---

# 17. Honest limits and issues found

## Limits to say openly

1. The data is demo data, not live radio data.
2. The quantum answer comes from a simulator. Quantum gives no speed or quality advantage at this size.
3. The tower link is simulated on one computer. The encryption itself is real.
4. **"6G" is only in the project name.** I found no 6G-specific feature. The radio model is 5G (n78).
5. Effects, costs, the map and the team are made up.
6. Incidents and the audit trail are lost when the server restarts.

## Security issues that were fixed

| Issue | Fix |
|---|---|
| *Start over* needed no sign-in and erased the audit trail | It needs sign-in, keeps the trail, and records who did it |
| Deleting the last audit records was not detected | The number of records and the newest hash are signed |
| A plan's written steps could change after signing | The fingerprint covers the whole plan |
| Nothing proved which tower sent the data | Each tower signs its own samples with ML-DSA-65 |

## Issues still open

| # | Issue | Why it matters | Simple fix |
|---|---|---|---|
| 1 | *Process next file* and *Schedule* need no sign-in | Anyone who can reach the API can run the demo forward | Ask for sign-in |
| 2 | Private keys are stored unencrypted, and `approver_codes.txt` is still on this computer. In this demo the tower keys are in the same folder | Anyone with access to the folder can sign as others | Delete the codes file after sharing; encrypt the keys; keep each tower's key in that tower |
| 3 | `scipy` and `pydantic` are used but not listed in `requirements.txt`. `numpy>=1.24` is too low, because `np.bitwise_count` needs 2.0 | A new installation could break | Add both; use `numpy>=2.0` |
| 4 | The chatbot's instructions still describe an old "weighted KPI heuristic" for routing | It can give an old answer about routing | Update the text |

---

# 18. Questions a judge may ask

**Why use both AI and quantum?**
To compare them fairly on the same task. AI explains well in words. Quantum searches combinations. Both are checked against the exact best answer.

**Is quantum better than AI here?**
No. Both often find the same best plan, and a normal computer can check all 256 plans instantly. The value is a fair test and readiness for larger problems.

**Did you use a real quantum computer?**
The project has recorded runs on two IBM machines. The results were about the same as random guessing, because the circuit is too long for today's noisy chips. Decisions use the simulator.

**Why PQC now, if quantum computers cannot break encryption yet?**
Because data recorded today can be opened later. Changing a telecom network also takes many years.

**Does PQC need a quantum computer?**
No. It runs on normal computers. Here every operation took less than 1 ms.

**What if the AI gives a wrong answer?**
It can only choose from 8 fixes, its numbers are checked, the plan is scored, a reviewer checks it, and risky changes need a person.

**What if the AI is down?**
Every AI step has a rule-based backup, and the screen shows clearly that it was used.

**Why LangGraph?**
It runs AI and quantum in parallel, waits for both, and can restart from the middle when a person asks for changes.

**What would you need for a real network?**
Live KPI feeds, a database, company sign-in, protected key storage, real network maps, fix effects learned from past repairs, and a link to the ticket system.

---

# 19. Glossary

| Term | Meaning |
|---|---|
| AAD | Extra text that AES-GCM protects but does not hide |
| AR(1) | A forecast that uses the last value and the average |
| Backhaul | The link from a tower to the core network |
| BF-DCQO | The main quantum algorithm in this project |
| Carrier | A block of radio spectrum used by a cell |
| CQI | Channel Quality Indicator |
| COW | Cell On Wheels, a mobile tower |
| CVaR | Using only the best part of the results |
| FIPS | US government standards |
| Hamiltonian | The energy formula of a quantum system |
| HiGHS | The solver used for placement |
| KEM | A way to share a secret key |
| KPI | A measurement of network health |
| LLM | Large language model |
| ML-DSA | Quantum-safe signature (Dilithium). ML here means *module lattice*, not machine learning |
| ML-KEM | Quantum-safe key sharing (Kyber) |
| NIST | The US standards body |
| NOC | Network Operations Centre |
| PQC | Post-quantum cryptography |
| QAOA | An older quantum optimisation algorithm |
| QUBO | A yes/no optimisation problem with pair effects |
| RAG | Find facts first, then answer from them |
| RF | Radio frequency |
| Shot | One run and measurement of a quantum circuit |
| SINR | Signal compared with interference and noise |
| Transpile | Translate a circuit for a real chip |
| Trotter step | One small slice of a smooth quantum change |
