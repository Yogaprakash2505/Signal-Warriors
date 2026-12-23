# Signal Warriors — complete knowledge base (paste this whole text into a new chat)

## 0. Instructions for the assistant reading this

You are my personal expert on my project **Signal Warriors**. Everything you need is in this document. I will ask you questions from my phone, often at the office, to prepare for demos, reviews, manager questions and interviews.

How to answer:
- Answer **only from this document**. If something is not covered, say "That isn't in the project notes" and then, separately and clearly labelled, give general knowledge if it helps.
- Use **simple, plain English** first, then add technical detail if I ask for it. Short paragraphs and bullet points; I read on a small screen.
- When I ask "explain X", give: what it is → why it's in the project → where it appears in the app → the real numbers from this document.
- Be **honest about limits**: the data is demo data, the quantum part gives no speed-up at this size, real IBM hardware results are noisy, nothing changes a real network. Never overclaim.
- If I ask for an answer "for a manager" or "for an interview", give a crisp 3–5 sentence version.
- Numbers in this document are real measurements from the project; quote them exactly. Where a value changes between runs (for example AI answers), say so.

---

## 1. One-paragraph summary (elevator pitch)

**Signal Warriors** is a 5G network-operations demo for a mobile operator's Network Operations Centre (NOC). Every 15 minutes it reads network measurements (KPIs) from four cell towers, detects and predicts problems, and runs a team of software agents. For every problem, **an AI (large language model) and a quantum optimisation algorithm both propose a fix plan**; the system scores both against the mathematically best plan, recommends one, and sends it to the **right human for approval**. The approved work is assigned to the right engineer and a plain-language report is written. It also has **network planning tools** (traffic routing, emergency tower placement, spectrum allocation), each solved classically and with the same quantum engine. The quantum circuit is rebuilt in **IBM's Qiskit** and has been run on **real IBM quantum computers**. All approvals and tower data are protected with **post-quantum cryptography** (the 2024 NIST standards ML-DSA and ML-KEM). Everything is advisory: nothing is ever changed on a real network.

---

## 2. The problem and the use case

- A mobile operator watches **thousands of KPIs every 15 minutes**: signal strength, interference, delay, packet loss, throughput, congestion.
- When something breaks, engineers must (1) notice it, (2) find the cause, (3) choose the right fix among several options, (4) get approval, (5) assign it to the right specialist, (6) document it. This is slow and error-prone.
- Signal Warriors **automates steps 1–3 and 6** with agents, and keeps **a person in charge** of every change (step 4), with full traceability.
- It also answers **planning questions**: where to send traffic when links are congested, where to put emergency cells after a disaster, which radio channel each cell should use.
- It compares **AI vs quantum** on the same problems, honestly, to show where each helps today.
- It shows how to make the operations pipeline **safe against future quantum computers** (post-quantum cryptography).

**Use cases (numbered as in the project):**
1. **Incident handling** (Operations dashboard + Human approval): detect → analyse → AI plan vs quantum plan → compare → review → human approval → engineer fixes → report.
2. **Traffic routing & congestion control** (Network planning).
3. **Tower / emergency site placement**, including disaster mode (Network planning).
4. **5G spectrum allocation & interference management** (Network planning).
Plus cross-cutting: **Qiskit / IBM quantum hardware**, **post-quantum cryptography**, **project assistant chatbot**.

---

## 3. Architecture and technology

- **Frontend:** React 18 + Vite, styled with Tailwind CSS (plus custom CSS), icons from lucide-react. Runs at `http://127.0.0.1:5173`.
- **Backend:** Python **FastAPI** at `http://127.0.0.1:8000` (`python run.py`). pandas reads the CSV data.
- **Agents:** Python classes; the incident workflow is built with **LangGraph** (analyzer → optimizer and quantum **in parallel** → comparison → reviewer). An `OperationsCoordinator` runs the batches, keeps incidents, approvals, assignments and audit log **in memory** (state resets when the API restarts).
- **AI:** one key in `.env` picks the provider. **Groq** (`GROQ_API_KEY`, free tier, model `openai/gpt-oss-120b`, via the `openai` SDK) or **Anthropic Claude** (`ANTHROPIC_API_KEY`, paid, model `claude-opus-5-5`, via the `anthropic` SDK). Groq wins if both are set, unless `SW_AI_PROVIDER=claude`. Without a key, every AI agent uses a **labelled rule-based fallback**, so the flow never stops.
- **Quantum:** own engine `agents/quantum_engine.py` (numpy exact state-vector simulator, up to 18 qubits) + **Qiskit 2.3.1** and **qiskit-ibm-runtime 0.52.1** for IBM simulators and real hardware.
- **Post-quantum cryptography:** Python `cryptography` 51.0.1 (OpenSSL) — ML-DSA-65, ML-KEM-768, X25519, AES-256-GCM, HKDF, SHA3-256, scrypt.
- **Other:** scipy (HiGHS MILP solver, COBYLA optimiser), numpy.
- **Platform note:** on my Windows PC, Smart App Control blocks Qiskit 2.4+; 2.3.1 is the newest that loads, so it is pinned.
- **Repository:** GitHub `Yogaprakash2505/Signal-Warriors`. The security and Qiskit work is in pull request #1 "Quantum security and qiskit" (branch `quantum-security-and-qiskit` into `main`, 2 commits, 26 files, no conflicts).
- **Tests:** 93 automated tests (unit + API), all passing.

---

## 4. The data

**Towers (demo labels):** Tower 01 Central district, Tower 02 North district, Tower 03 East district, Tower 04 West district. Team names are fictional placeholders.

**KPIs (8 columns) and the 7 incident rules:**

| KPI | Meaning | Unit shown | Incident if |
|---|---|---|---|
| RSRP | Reference signal received power (signal strength) | dBm | (no rule) |
| RSRQ | Reference signal received quality | dB | < −15 |
| SINR | Signal to interference + noise ratio | dB | < 5 |
| Latency | Delay | ms | > 100 |
| PacketLoss | Lost packets | % | > 5 |
| Throughput | Data speed | Mbps | < 20 |
| CQI | Channel quality indicator (0–15) | — | < 5 |
| Congestion | Congestion index | — | > 1 |

**Data files:**
- `data/telecom_kpi*.csv` — one history CSV per tower (the source).
- `data/batches/` — **100 capture files**, one per **15-minute window** (`kpi_YYYYMMDD_HHMM.csv`, e.g. `kpi_20261203_0000.csv`), with **15 per-minute samples per tower** for all four towers. Generated from the tower CSVs by `scripts/make_batches.py`; each window's average equals the original CSV row exactly. There is **no live radio feed**; this replays realistic data. Real capture files with the same columns could be dropped in.
- `data/scenarios/` — what-if scenarios (KPI file per scenario + `scenarios.json`):
  - **Current network** — last 2 hours of each tower's CSV, nothing broken.
  - **Flood: two towers down** — monsoon flooding cuts power to Tower 02 and Tower 04; users move to Tower 01 and 03, which overload; emergency **cells on wheels (COW)** must restore coverage.
  - **Stadium event near Tower 03** — a cricket match brings 40,000 people; Tower 03 traffic more than doubles, backhaul fills.
  - **Fibre cut on Tower 01 backhaul** — road works cut Tower 01's fibre to the core; traffic must go over microwave through neighbours.
  - **Interference in the city centre** — faulty equipment transmits on the lowest third of the band (3400–3433 MHz); channels must be re-planned.
- `data/network_topology.json` — a **synthetic** map (tower coordinates, backhaul links, population centres, sector directions, small cells), because the KPI CSVs have no coordinates or links.
- `data/team.json` — the team (see §6).
- `data/keys/` — post-quantum keys and approver codes (created on first start, **never uploaded to git**).

---

## 5. The incident flow: 9 steps and the agents

Each 15-minute file goes through these steps. "AI" = large language model; "calculation" = deterministic code; "quantum" = quantum algorithm (simulated).

1. **IngestAgent (calculation)** — receives the capture file. **Post-quantum:** the file arrives **encrypted** (ML-KEM-768 + X25519, AES-256-GCM); it is decrypted and integrity-checked first, then each tower's 15 samples are averaged.
2. **DetectionAgent (calculation, no AI)** — applies the 7 threshold rules + a **one-hour forecast** (ForecastAgent: picks the best of damped-trend Holt smoothing, AR(1) and persistence per KPI, with 80% ranges). Result per tower:
   - **Incident** if any rule is breached; **predicted incident** if a breach has ≥ 40% chance within the hour; otherwise healthy.
   - **Severity:** high = 4+ breaches, medium = 1–3, low = predicted only. Risk score 0–100.
   - A tower with an already-open incident gets a **repeat** added instead of a new incident.
3. **AnalyzerAgent (AI)** — explains the **likely cause**, using only the listed evidence (KPI values).
4. Two solutions **in parallel**:
   - **OptimizerAgent (AI) = the "AI solution"** — describes the issue, picks fixes from the 8-fix catalogue, says whether a human must approve.
   - **QuantumAgent = the "quantum solution"** — solves the same choice with **BF-DCQO** on a simulated 8-qubit quantum computer (QAOA as baseline). No AI.
5. **ComparisonAgent (calculation)** — scores both plans with the same formula, against the **exact best plan** (all 256 combinations checked), and recommends one. **On a tie, the AI plan is recommended** (faster, cheaper, runs on normal servers). The full table compares score, % of best, KPIs covered, risk, cost and time taken.
6. **ReviewerAgent (rules + AI)** — checks evidence, conflicts, coverage and closeness to the best; if it flags problems, a human must look.
7. **Human approval** — routed by severity (see §6). The approver picks **AI or quantum solution**, adds a comment, and **approves / requests changes / rejects**. "Request changes" re-runs the optimizer with the comment. **Every decision is signed with ML-DSA-65.**
8. **Assigned engineer** — the approved plan goes to the owner role of its actions; the engineer presses **Start work** then **Mark resolved** (also signed).
9. **BriefAgent (AI)** — writes a plain-language **summary report** after the decision, with disclaimers.

Each incident makes up to 4 AI calls (analysis, AI solution, review, brief). Schedule modes: **Manual** (press "Process next file"), **Fast demo** (one file every 20 seconds — an hour of data in about a minute), **Real time** (one file every 15 minutes).

---

## 6. The 8 fixes, the team, scoring and approval rules

**The 8 candidate fixes (= 8 qubits):**

| # | Fix (id) | What it does | Owner | Cost | Risk | Mainly helps |
|---|---|---|---|---|---|---|
| 1 | Adjust antenna tilt (`tilt`) | Change electrical down-tilt to reduce overshoot | RF engineer | 1.5 | medium | RSRQ, SINR, CQI |
| 2 | Reduce neighbour transmit power (`power`) | Lower power of interfering neighbours | RF engineer | 1.5 | medium | SINR, RSRQ, CQI |
| 3 | Move to a cleaner sub-band (`subband`) | Re-plan onto less interfered spectrum | RF engineer | 2.5 | medium | SINR, CQI, Throughput |
| 4 | Load-balance to neighbours (`loadbalance`) | Hand some users to neighbour cells | Capacity engineer | 1.5 | **low** | Congestion, Throughput, Latency |
| 5 | Reroute backhaul traffic (`reroute`) | Move traffic to spare backhaul links | Transport engineer | 1.5 | medium | Latency, PacketLoss |
| 6 | Apply QoS traffic shaping (`qos`) | Rate-limit low-priority traffic | NOC engineer | 0.8 | **low** | Congestion, Latency, PacketLoss |
| 7 | Activate an extra carrier (`carrier`) | Add capacity / carrier aggregation | Capacity engineer | 3.0 | medium | Throughput, Congestion |
| 8 | Activate standby small cell (`smallcell`) | Bring a small cell or COW online | Field engineer | 4.0 | high | Throughput, Congestion, RSRQ |

**Team (fictional names):**

| Role key | Name | Title | Does |
|---|---|---|---|
| noc_shift_manager | Meera Iyer | NOC Shift Manager | Approves **high-severity** incidents; may act on anything |
| duty_engineer | Arjun Nair | Duty Network Engineer | Approves medium and low severity |
| rf_engineer | Kavya Rao | RF Optimisation Engineer | Tilt, power, spectrum |
| transport_engineer | Rahul Menon | Transport / Backhaul Engineer | Backhaul rerouting |
| capacity_engineer | Sneha Pillai | Capacity Planning Engineer | Load balancing, extra carriers |
| noc_engineer | Vikram Das | NOC Engineer | QoS shaping, monitoring |
| field_engineer | Imran Khan | Field Operations Engineer | Small cells, cells on wheels (COW) |

**The plan score (a QUBO — "quadratic unconstrained binary optimisation"):**
- Each broken KPI gets a **weight**: 0.4 at the threshold up to 1.0 when far past it (predicted breaches count 0.3 × probability).
- Each fix earns **benefit = 10 × Σ(effect on KPI × KPI weight) − its cost**.
- Each **pair** of chosen fixes pays a penalty: **overlap** (two fixes helping the same KPI; 50% of the shared benefit) + **conflicts** (sub-band + extra carrier = 6.0; tilt + small cell = 2.0) + **coordination cost 0.6** per pair.
- Score = sum of benefits − pair penalties. Higher is better. A KPI counts as "addressed" when the chosen fixes' combined effect on it is ≥ 0.5.
- With 8 fixes there are 2⁸ = **256 possible plans**; the project checks all 256 to find the **exact best**, which grades both AI and quantum.

**Approval rules:**
- High severity → **NOC Shift Manager** must approve ("a manager must approve any change").
- If the plan contains any medium/high-risk fix → human approval required ("changes radio, transport or hardware configuration").
- If the AI asked for approval, or the reviewer flagged issues → human approval required.
- Otherwise (only low-risk fixes — load-balance, QoS — on a non-high incident) → **auto-approved by policy**, still signed and logged.
- Other incidents go to the **Duty Network Engineer**. Work updates: the **assigned engineer**. The shift manager may act on anything.

---

## 7. The AI part

- AI is used by: **Analyzer** (cause), **Optimizer** (AI solution), **Reviewer** (consistency review), **Brief** (report) and the **project assistant** chatbot.
- Provider: Groq (free, `openai/gpt-oss-120b`, reasoning effort "low") or Anthropic Claude (paid, `claude-opus-5-5`, effort "low", with a server-side fallback model if Claude declines).
- AI answers vary run to run and can be wrong; they are labelled. If the AI is unavailable (no key, no credit, rate limit), rule-based fallbacks (e.g., a greedy plan) are used and labelled.
- **AI vs quantum time (example from the demo incident INC-0001):** AI answer ~2,470 ms (measured with Groq; includes the network round trip) vs quantum simulation ~553 ms (includes BF-DCQO, the QAOA baseline and the exact check). The AI time is mostly network and model latency; the quantum time is local CPU simulation.
- Example result (INC-0001, Tower 01, high severity — low SINR, high latency, high packet loss, low CQI, congestion): **AI plan score 21.2 (92.9% of best)** vs **quantum plan score 22.84 (100% of best)** → quantum recommended. The quantum plan: reduce neighbour power, move to a cleaner sub-band, load-balance, reroute backhaul, QoS shaping (bits `01111100`). Often both reach the same best plan; that is expected at this size.

---

## 8. The quantum part (explained simply, then technically)

**Simply:** a qubit can be 0 and 1 at the same time. Eight qubits together represent all 256 fix plans at once, each with a probability. A quantum algorithm adjusts those probabilities so that **good plans become likely**. When you **measure**, you get one plan. You repeat (shots) and keep the best. A computer program can simulate 8 qubits exactly (256 numbers), so we can check the answer.

**Algorithms:**
- **BF-DCQO — bias-field digitized counterdiabatic quantum optimisation** (Cadavid, Dalal, Simen, Solano, Hegade, arXiv:2405.13898, **2024**; used by Kipu Quantum on IBM hardware in 2025). **Used for the answer.**
  - Non-variational: **no classical optimiser tunes circuit angles**.
  - A short Trotterized circuit (4 Trotter steps) evolves from an easy start state towards the problem's best answer, plus a **counterdiabatic term** that suppresses jumping to wrong answers, so a short circuit works.
  - After each run, the best 10% of samples set **bias fields** (a tilt on each qubit toward 0 or 1) for the next run. Up to 12 iterations, 200 shots each, stops after 3 iterations with no improvement.
  - Example: share of shots on the best plan grew **1.5% → 24.5% → 48.5% → 48.5%**; final circuit gives the best plan **53.1%** of the time (random guessing: 1/256 = **0.39%**).
- **QAOA** (Farhi, Goldstone, Gutmann, **2014**) — the older, standard **baseline**: alternating cost and mixer layers with angles tuned by COBYLA (3 layers, 3 restarts for ≤ 10 qubits; 2 layers otherwise), 1,000 shots. Run for comparison up to 16 qubits.
- **Exact enumeration** — checks all 2ⁿ answers; grades both quantum answers. "Optimal" is always checked, never assumed.

**Circuit facts (incident problem):** 8 qubits; 336 two-qubit rotations as written; logical depth 317. Compiled for IBM-style native gates (rz, sx, x, cz): **672 two-qubit (CZ) gates, depth 1,641** on an ideal all-to-all layout; on real IBM chips (heavy-hex wiring needs extra swaps) about **1,630 two-qubit gates, depth ~3,400**.

**Simulation:** exact state-vector simulator in numpy (2ⁿ complex amplitudes, up to 18 qubits) = an **ideal, noise-free quantum computer**. No quantum hardware is used for the decision.

**Honest conclusion:** at 8 qubits (256 plans) a normal computer checks everything instantly, so **quantum gives no advantage here**. It could matter only for much larger network-wide problems (millions of combinations), which is **not proven on today's noisy hardware**. The project's value is a fair, fully graded, end-to-end comparison and a pipeline ready for better hardware.

**Shots (very common question):**
- One **shot** = run the circuit once and measure all qubits → you get **one plan**, picked at random with the odds the circuit sets.
- Quantum results are probabilistic, so you repeat many times and count. More shots = more precise estimate, but more time (and more IBM minutes on hardware).
- **Shots needed for a 99% chance of seeing the best plan at least once = ln(0.01) / ln(1 − p)**, where p = chance per shot. p = 50% → **7 shots**; p = 10% → 44; p = 1.9% → ~240.
- Measured vs expected: with 1,000 shots the measured share is usually within about ±1.6 percentage points of the exact value (e.g., measured 53.3% vs exact 53.1%). With 4,000 shots: measured 54.1% vs 53.1%.
- Defaults: BF-DCQO 200 shots per iteration; QAOA 1,000; the Qiskit card lets you choose **100, 250, 500, 1,000, 2,000 or 4,000**.

**"Ideal / noise-free" vs "noise":** ideal = perfect gates, qubits never lose their state, measurement never wrong (what a simulator computes). **Noise** = real-chip errors: each two-qubit gate ~0.1–1% error, qubits lose their state over time (decoherence), readout errors. Errors pile up with circuit depth.

---

## 9. Qiskit and IBM quantum computers — where and how Qiskit is used

**What Qiskit is:** IBM's free, open-source toolkit for building and running quantum circuits — the industry standard.

**Why it's in the project:** our own simulator is custom Python. Rebuilding the circuit in Qiskit (1) **proves our simulator is correct**, and (2) is the **only way to run the circuit on real quantum hardware** (IBM).

**Where it appears in the app:** a card **"Check the quantum answer with Qiskit"** on **every incident page** (Operations dashboard, between "What should we do? Two answers" and "Which answer is better") and on the **Human approval** page.

**What it does, step by step:**
1. **Rebuilds the QuantumAgent's BF-DCQO circuit gate by gate** in Qiskit: RY (start state), RZ (bias + single-KPI terms), RZZ (pair terms), RX (transverse field), and the counterdiabatic Y and YZ terms (via S†–H–RZZ–H–S).
2. **Same-circuit check:** compares Qiskit's quantum state with our numpy engine's — **fidelity 1.000000** (identical).
3. **Learns the bias fields** with Qiskit's **StatevectorSampler**, then **measures the final circuit** with the shots you choose.
4. Shows: found the best plan?, **share of shots on the best plan vs noise-free value**, shots needed for 99% sure, compiled circuit (two-qubit gates, depth, native gate counts), time, the most common measured plans, the bias-field learning progression, and the circuit as **OpenQASM 2** code (can be pasted into IBM Quantum Composer).
5. **Real IBM quantum computer:** choose "IBM quantum computer". Qiskit compiles (transpiles) the circuit to the chip's native gates, picks the least-busy IBM device (or one set in `.env`), sends it via **qiskit-ibm-runtime SamplerV2**, and the page checks the job every few seconds. Shows **QPU seconds used**.
   - Needs `IBM_QUANTUM_TOKEN` in `.env` (an **IBM Quantum Platform** API key from quantum.cloud.ibm.com, free **Open plan: 10 minutes of QPU time per month**). Optional `IBM_QUANTUM_INSTANCE` (CRN), `IBM_QUANTUM_BACKEND` (device name).
   - **Only a signed-in approver can send hardware jobs** (they use the team's IBM minutes). Errors never show the key.

**Real results (INC-0001, 1,000 shots each):**

| Where | Two-qubit gates | Shots on best plan | Notes |
|---|---|---|---|
| Our numpy simulator / Qiskit simulator (ideal) | 672 | **~53%** | ~0.2–0.7 s; fidelity 1.0 |
| **IBM ibm_fez** (156-qubit Heron chip) | 1,626 | **0.4%** | ~33 s incl. queue; 3 s QPU time |
| **IBM ibm_marrakesh** (156 qubits) | 1,630 | **0.3%** | ~19 s incl. queue; 3 s QPU time |
| Random guessing | — | 0.39% | 1 in 256 |

**Interpretation:** the hardware still **"found" the best plan** (it appeared a few times among 1,000 shots), but the circuit is **too deep for today's noisy chips**, so the output is close to random. The **simulator result is the one used for decisions**. This is an honest, useful finding: it shows the gap between ideal and real quantum hardware today. Each hardware run uses only ~3 seconds of the 10 free minutes.

---

## 10. Post-quantum cryptography (PQC) — where and how it is used

**Why:** a large future quantum computer running **Shor's algorithm** would break today's public-key cryptography (RSA, elliptic curves like X25519/P-256, ECDSA). Attackers can **"harvest now, decrypt later"**: record encrypted traffic today and decrypt it once such a computer exists. **Grover's algorithm** only halves symmetric key strength (128-bit → ~64-bit effective), so AES-256 / 256-bit keys stay safe. NIST published the post-quantum standards in **August 2024** (FIPS 203 ML-KEM, FIPS 204 ML-DSA, FIPS 205 SLH-DSA) and plans to retire RSA and elliptic-curve methods by **2035**. These new algorithms **run on normal computers**.

**Where PQC is used in Signal Warriors — three places:**

### 10.1 Encrypted tower link — ML-KEM-768 + X25519 (FIPS 203)
- **Where:** every 15-minute KPI file, when you press "Process next file" on the Operations dashboard; listed on the **Quantum security** tab ("Encrypted tower link").
- **How:** the tower makes a fresh secret with **ML-KEM-768** (post-quantum) and with **X25519** (classical) for the NOC's public keys. Both secrets go into **HKDF-SHA256** → an **AES-256-GCM** key. The file name is bound in as extra authenticated data. Envelope = magic "SWQ1" | 32-byte X25519 key | 1,088-byte ML-KEM ciphertext | 12-byte nonce | ciphertext.
- **Hybrid** = safe if *either* method holds (protects against a flaw in the new algorithm and against quantum attacks).
- The NOC decrypts and **checks integrity before the IngestAgent reads it**; a changed file, or a file opened under the wrong name, is **refused**.
- **Tower signatures:** before encryption, each tower signs its own rows with its own **ML-DSA-65** key. The NOC refuses a file if any signature is missing or wrong, so nobody can send data in a tower's name.
- **Cost:** about **+14,400 bytes per file** (e.g., 5,985 → 20,410 bytes), mostly the four signatures. Two encryptions of the same file look different (fresh keys).
- Both ends run on one computer, so the *link* is simulated, but the **encryption is real**.

### 10.2 Signed approvals and audit trail — ML-DSA-65 (FIPS 204)
- **Where:** **Human approval** tab (sign-in box, decisions, work tracker) and **Quantum security** tab ("Signed audit trail").
- **Sign-in:** each person signs in with their own **approver code** (format like `K7QM-2PXD`). The server keeps only **scrypt hashes** (`data/keys/approvers.json`); plain codes are written once to `data/keys/approver_codes.txt` to hand out, then that file should be deleted. **Five wrong codes lock that person for 60 seconds.** Headers `X-Approver-Role` / `X-Approver-Code`.
- **Permissions enforced by the server** (401 not signed in / wrong code; 403 wrong person): high severity → shift manager; others → duty engineer; Start work / Mark resolved → the assigned engineer; the shift manager may do anything. The UI also locks buttons and says who may act.
- **Signing:** one **ML-DSA-65 key pair per person** plus one for the agents ("system"). Every agent plan ("Plan signed", two per incident: AI and quantum), every human action (Approved, Rejected, Requested changes, Started work, Resolved) and auto-approvals become **records signed with ML-DSA-65** and **chained by SHA3-256 hashes** (each record contains the hash of the one before).
- **Plan integrity:** a plan can only be approved if it **still matches the version the agents signed** (a "plan digest" of the whole plan, including its written steps); a changed plan is refused.
- **Verify all signatures:** checks every signature and the chain ("All N records…"). **Tamper test:** changes one record **in a copy** (e.g., flips the chosen solution or the actor) and shows the check catching it; the real trail is untouched. It also deletes the newest record in a copy. Changing, deleting or reordering any record breaks verification; a **signed record count** catches deletions at the end. **Start over** needs sign-in and keeps the trail.
- **Sizes:** ML-DSA-65 public key **1,952 bytes**, signature **3,309 bytes** (vs Ed25519: 32-byte key, 64-byte signature).

### 10.3 5G quantum-risk check
- **Where:** **Quantum security** tab ("Quantum-risk check").
- A table of 6 parts of a 5G network:

| Part of 5G | Protected today by | Quantum threat | Risk | Post-quantum replacement | In Signal Warriors |
|---|---|---|---|---|---|
| Subscriber identity (SUCI) | ECIES with X25519 / P-256 hides the permanent ID (SUPI) | Shor; recorded SUCIs could later reveal who was where | **High** | ML-KEM concealment (hybrid), under study in 3GPP | Same hybrid method as the tower link |
| Core network interfaces (SBA, N32) | TLS 1.3 with EC key exchange; RSA/ECDSA certs | Shor; harvest now, decrypt later | **High** | Hybrid TLS X25519MLKEM768 now; ML-DSA certificates later | — |
| Backhaul / transport (IPsec, IKEv2) | DH / EC key exchange | Shor; recorded backhaul (like KPI files) decrypted later | **High** | IKEv2 with extra ML-KEM exchange (RFC 9370) | KPI files use ML-KEM-768 + X25519 |
| Software, configuration, O&M signatures | RSA / ECDSA | Shor would allow forged updates or approvals (needs a quantum computer at attack time) | **Medium** | ML-DSA (FIPS 204) or SLH-DSA (FIPS 205) | Every plan and approval signed with ML-DSA-65 |
| Subscriber authentication (5G-AKA) | 128-bit shared key K in the SIM; MILENAGE / TUAK | Grover only halves effective key length | **Low** | 256-bit K (TUAK supports it) | — |
| Radio encryption / integrity (NEA/NIA) | 128-bit SNOW 3G, AES, ZUC | Grover, as above | **Low** | 256-bit (AES-256, ZUC-256), being added by 3GPP | — |

- Plus a **live benchmark** (average of 50 runs on this computer): X25519 vs **ML-KEM-768** (key exchange) and Ed25519 vs **ML-DSA-65** (signatures). Finding: **post-quantum methods are about as fast; the cost is size** — keys/signatures tens of times bigger (ML-KEM public key 1,184 B and ciphertext 1,088 B vs 32 B for X25519), which matters for radio messages and small IoT devices.
- **Signing keys panel:** fingerprints and sizes of every person's key, the agents' key and the NOC receiver key. **Private keys never leave the server and are git-ignored.**

---

## 10b. Attack lab — attacks, defences and what PQC does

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

## 11. Network planning (use cases 2–4)

All three use the synthetic map + each tower's last 2 hours of KPIs, make **no AI calls**, and are **advisory**. Each has a classical answer and an optional **"Run quantum solver"** answer (same BF-DCQO engine, QAOA baseline, exact check). Planning problems are given to the quantum solver as their **exact cost including many-qubit terms**, not an approximation.

**Routing & congestion (use case 2):**
- Routes each tower's traffic to the core over fibre/microwave backhaul. Baseline = shortest (lowest-delay) path. Optimised = congestion-aware assignment in 20 chunks per tower using delay = base / (1 − utilisation).
- Current traffic: Tower 01's direct fibre drops from ~112% to ~78% utilisation by sending ~30% via Towers 02/03; **average backhaul delay ~35 ms → ~4.5 ms**.
- Traffic level selector: Current, Busy hour ×1.3, Peak ×1.6, Event surge ×2. Toggle "Optimised" vs "Shortest path only". Congestion advice: reroute, mobility load balancing, capacity upgrades / shaping for links above 90%.
- **Quantum:** "How much of each tower's traffic should move to its alternative path?" — current network **16 qubits** (exact cost with 120 two-body and 65,369 higher-order terms): quantum 4.6 ms vs classical 4.5 ms; BF-DCQO missed the exact best here (P(best) 0.04%), QAOA found it. **Flood scenario: 10 qubits**, BF-DCQO found the exact best (P(best) 23%), 16.3 ms vs classical 16.2 ms. **Classical is better or equal** (it can use any path and finer steps).

**Tower placement (use case 3), incl. disaster mode:**
- Demand on a 1 km grid from population centres; candidate sites on a 3 km grid; **maximal covering location problem** solved as a mixed-integer programme (scipy HiGHS), adding sites until the coverage target (default 95%) is met — fewest sites.
- Planning: the 4 towers (4.5 km radius) cover ~76%; 3 new macro sites raise it to ~96%.
- **Disaster mode:** failed towers removed; emergency **cells on wheels (COW, 3 km radius)** placed to restore coverage (default: pre-failure level). E.g., Tower 01 down: 76% → 47%, three COWs restore ~79%. Lists still-uncovered places.
- **Quantum (flood):** "Which candidate spots should get an emergency cell?" — **14 qubits** (16,384 subsets checked): uses **4 emergency cells covering 78.1%**, the exact best from its candidates; BF-DCQO optimal (QAOA was not). The classical MILP (all 64 candidates) also needs 4.

**Spectrum allocation (use case 4):**
- Plans 100 MHz of **n78 (3.5 GHz)** for 12 macro sectors (3 per tower) and 6 city-centre small cells; 3GPP-style antenna pattern, log-distance path loss; capacity = 0.75 × Shannon, capped at 5.5 bit/s/Hz; maximises proportional fairness (sum of log capacities); tries 1–4 equal sub-bands.
- Result vs reuse-1: Tower 01's city-facing sectors and four small cells move to two 50 MHz sub-bands; **worst cell ~46 → ~199 Mbps**, Tower 01 north sector SINR −2.8 → 15.9 dB, demand served 98% → 100%, total capacity +6.5%; a fixed reuse-3 plan has about half the capacity.
- **Quantum (interference scenario):** "Which cells should move from the full band to their own sub-band?" — **18 qubits** (262,144 options checked): quantum 5.643 = exact best for full/own-sub-band choices; classical search 5.715 (it can pick any channel, a wider choice). BF-DCQO P(best) 51%.

**Summary for planning:** quantum answers are always graded against the exact best; they reach it in most cases but **classical methods are equal or better**, because they can search a wider choice. Quantum advantage is not expected at these sizes.

---

## 12. Tab-by-tab tour of the app

1. **Operations dashboard**
   - Header "Network operations: AI vs quantum"; **"How it works"** (the 9 steps, each labelled AI / quantum / human / calculation).
   - **Step 1 — Load network data (15-minute files):** "Process next file", "Start over", schedule (Manual / Fast demo / Real time) with countdown.
   - **Step 2 — How is each tower doing? (latest 15 minutes):** tower cards with KPIs; out-of-limit values flagged; link to the open incident.
   - **Step 3 — Problems found:** incident list (id, tower, severity, flags, status) → **incident detail**:
     - Timeline "Where is this incident now?"
     - (1) What went wrong? (2) Why did it happen? + Evidence used (3) What should we do? Two answers (AI vs quantum plans, plan score, % of best, problems covered, approval flag, Technical details: BF-DCQO vs QAOA table, top measured answers)
     - **Qiskit card** (simulator / IBM, shots, results, details, OpenQASM)
     - (4) Which answer is better, and why? + full comparison table (5) Is the plan safe to send to a person? (reviewer checks) (6) Who decides, and who fixes it? (approval, assignment, history) (7) Summary report (AI brief)
     - Agent activity log (what each agent received and returned).
2. **Human approval**
   - **Sign-in box** (team member + approver code; shows name, title and key fingerprint when signed in; Sign out).
   - "Waiting for approval (N)" list → decision form: choose AI or Quantum solution (Recommended badge), comment (required for Request changes), **Approve and assign / Request changes / Reject** — locked with a message if you are not the right person. The Qiskit card is here too (IBM runs need sign-in).
   - **Work tracker** (who is fixing what; Start work / Mark resolved; notes; signed).
   - **Decision history** (every human action; link to the signed audit trail).
3. **Tower data** — Tower CSV files (per tower, paged rows with problems highlighted), 15-minute capture files (average per tower = what the agents use, plus raw per-minute samples), Scenario files.
4. **Network planning** — "What is this tab?" intro, scenario picker, sub-tabs Routing & congestion / Tower placement / Spectrum allocation, maps, tables, classical plan, **Quantum answer** ("Run quantum solver", classical vs quantum, how well each quantum method did, chance of best per bias-field iteration).
5. **Quantum security** — intro (3 features), Signed audit trail (Verify / Tamper test), Encrypted tower link, Quantum-risk check + benchmark, Signing keys.
6. **Attack lab** — eight attack cards (DDoS flood, change a value, replay, fake tower, harvest now decrypt later, downgrade, guess the code, rewrite history); each has a Start button, an animation, every check with its time, and the result.
7. **Help & glossary** — every panel has a **?** icon (hover = short explanation; click = full page: why it exists, how to read it, rows, columns, terms). Pages include Qiskit, Shots, Quantum security, Approver sign-in, Tower link, 5G risk, quantum engine, each planning tool, KPIs.
- **Project assistant** ("Ask about this project" button, bottom right) — a chatbot that answers from the project's knowledge base (19 facts) with sources; if AI is unavailable it quotes the most relevant facts with citations.

---

## 13. Demo video

- File `Signal-Warriors-full-demo.mp4`, **16 min 22 s**, 1366×768, narrated (Windows voice) with captions, recorded from the live app. Not in the GitHub repo (too large; `demo_video/` is git-ignored) — shared separately.
- On-screen badges: purple **"Qiskit in use"** and green **"Post-quantum cryptography in use"** wherever each is used. Waiting periods are cut short ("fast-forwarded").
- Contents in order: intro and the problem → Operations dashboard (9 steps, schedule modes, process a file — PQC encryption) → incident INC-0001 step by step → **Qiskit**: why, shots, 100 vs 4,000 shots, fidelity 1.0, OpenQASM → comparison, reviewer, approval, report, activity log → **Human approval**: Arjun signs in and is **locked out** of the high-severity incident; Meera signs in → **live run on IBM ibm_marrakesh** (0.3% vs 53%) and the honest explanation → Meera approves the quantum plan (signed), requests changes on a medium incident, work tracker Start work → Mark resolved, decision history → summary report → **Quantum security** tab (verify, tamper test, tower link, 5G risk, benchmark, keys) → Tower data → Network planning (peak traffic, optimised vs shortest path, flood quantum routing, emergency placement, spectrum with interference) → Help pages → project assistant → summary of where Qiskit and PQC are used.

---

## 14. How to run (for reference)

1. Windows PowerShell, project root: `py -3 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`; set `GROQ_API_KEY` (free) or `ANTHROPIC_API_KEY` and optionally `IBM_QUANTUM_TOKEN`. **Never commit `.env`.**
3. Terminal 1: `python run.py` (API on port 8000). Terminal 2: `cd frontend`, `npm install`, `npm run dev`, open `http://127.0.0.1:5173`.
4. First start creates keys and approver codes in `data/keys/`; read codes from `data/keys/approver_codes.txt`, hand out, delete the file.
5. Tests: `python -m unittest agents.test_qiskit agents.test_security agents.test_quantum_planning agents.test_operations agents.test_ai_agents agents.test_network_agents agents.test_forecast_agent agents.test_monitor_agent api.test_main api.test_project_assistant` (93 tests).
6. Main API endpoints: `/api/ops/...` (status, batches/next, schedule, reset, incidents, decision, work, team, events, agents, actions), `/api/security/...` (login, audit, audit/verify, audit/tamper-test, link, keys, benchmark), `/api/qiskit/...` (status, incidents/{id}/runs), `/api/network/...` (routing, placement, spectrum, topology; `?quantum=true&scenario=flood`), `/api/towers/...`, `/api/chat`. Interactive docs at `/docs`.

---

## 15. Limitations (say these honestly)

- Demo data replayed from CSV files, not live telemetry; the map is synthetic; team names are fictional.
- AI text can be wrong; it is labelled, and fallbacks are labelled.
- Quantum decisions come from a **simulator**; real IBM hardware is too noisy for this circuit depth (results near random). **No quantum advantage at these problem sizes.**
- The tower link is simulated on one computer (the encryption itself is real).
- State is in memory; it resets when the API restarts.
- Nothing is applied to a real network; everything is advisory.
- Not yet protected by sign-in: the "Start over" (reset) and schedule controls.
- Windows Smart App Control limits Qiskit to version 2.3.1 on this PC.

---

## 16. Likely questions — short answers

- **Why use quantum at all if it gives no advantage?** To build and fairly test a quantum pipeline end to end on a real operations problem: same scoring, graded against the exact best, run on simulators and real IBM hardware. It shows exactly where quantum stands today and is ready for larger problems and better hardware.
- **Is it real quantum hardware?** Decisions use an exact simulator (ideal quantum computer). The same circuit was also run on **real IBM chips (ibm_fez, ibm_marrakesh, 156 qubits)** via Qiskit; results were noise-dominated (0.3–0.4% vs 53% ideal).
- **What is BF-DCQO in one line?** A 2024 quantum optimisation method that uses a short circuit with a counterdiabatic correction and learns bias fields from the best measurements, with no angle tuning.
- **Why compare with QAOA?** QAOA (2014) is the best-known standard quantum optimisation baseline; comparing shows the newer method's benefit (BF-DCQO usually reaches a higher chance of the best answer).
- **What is a shot / number of samples?** One run + measurement = one sample (one plan). Shots for 99% certainty = ln(0.01)/ln(1−p); about 7 shots when p ≈ 50%.
- **Time difference AI vs quantum?** Example: AI ~2.5 s (network + model), quantum simulation ~0.5 s locally, Qiskit simulator ~0.2–0.7 s, real IBM hardware ~20–35 s end to end including queue (only ~3 s on the chip).
- **Why post-quantum cryptography in a network-ops tool?** Approvals and tower data must stay trustworthy and private for years; "harvest now, decrypt later" means today's recorded data is at risk. Using NIST's 2024 standards (ML-KEM, ML-DSA) now protects them.
- **Why hybrid (ML-KEM + X25519)?** Secure if either algorithm holds — protects against both quantum attacks and possible undiscovered flaws in the new algorithm. This is how industry (TLS X25519MLKEM768) deploys it.
- **What does ML-DSA protect?** Authenticity and integrity: who approved what, and that plans weren't changed after the agents signed them. Tamper test proves it.
- **What's the cost of PQC?** Speed is similar; size is the cost (signatures 3,309 B vs 64 B; KEM ciphertext 1,088 B vs 32 B) — about +14,400 B per KPI file, mostly the four tower signatures.
- **Who approves what?** High severity: NOC Shift Manager (Meera Iyer). Medium/low: Duty Network Engineer (Arjun Nair). Work: the assigned engineer. Low-risk-only plans on non-high incidents are auto-approved by policy.
- **What happens on "Request changes"?** The comment goes back to the AI optimizer, the agents rework the plan, and it returns for approval (rework count increases).
- **What if the AI key is missing or out of credit?** Labelled rule-based fallbacks run; the flow never stops.
- **What does COW mean?** Cell on Wheels — a mobile cell tower on a truck used after disasters or for big events.

---

## 17. Glossary

- **5G NR / n78:** 5G New Radio; n78 is the 3.3–3.8 GHz band (here 100 MHz at 3.5 GHz).
- **KPI:** key performance indicator (RSRP, RSRQ, SINR, Latency, PacketLoss, Throughput, CQI, Congestion).
- **NOC:** Network Operations Centre.
- **Backhaul:** links from towers to the core network (fibre or microwave).
- **Sub-band / reuse-1 / reuse-3:** splitting the band so neighbouring cells use different parts; reuse-1 = everyone uses the full band.
- **QUBO:** quadratic unconstrained binary optimisation — yes/no decisions with pairwise interactions; maps directly onto qubits.
- **Qubit / superposition / measurement:** quantum bit; can hold 0 and 1 at once; measuring gives 0 or 1.
- **Shot:** one circuit run + measurement.
- **Fidelity:** how alike two quantum states are (0–1).
- **Trotter step:** one small time slice of a simulated quantum evolution.
- **Counterdiabatic term:** an extra term that stops the state jumping away from the best answer during a fast evolution.
- **Bias field:** a per-qubit tilt toward 0 or 1 learned from the best samples.
- **Transpile:** rewrite a circuit into a device's native gates and wiring.
- **QPU:** quantum processing unit (the real chip). **Heavy-hex:** IBM's qubit wiring layout.
- **Qiskit / qiskit-ibm-runtime / SamplerV2 / StatevectorSampler:** IBM's toolkit / its cloud runtime client / the hardware sampling primitive / the exact local sampler.
- **OpenQASM:** text format for quantum circuits.
- **PQC:** post-quantum cryptography — classical algorithms believed secure against quantum computers.
- **ML-KEM (FIPS 203):** module-lattice key encapsulation (formerly Kyber); used to agree a secret key.
- **ML-DSA (FIPS 204):** module-lattice digital signatures (formerly Dilithium).
- **SLH-DSA (FIPS 205):** hash-based signatures (formerly SPHINCS+).
- **X25519 / Ed25519:** today's elliptic-curve key exchange / signatures.
- **AES-256-GCM:** symmetric encryption that also detects changes.
- **HKDF:** key-derivation function. **SHA3-256:** hash function. **scrypt:** slow password hash.
- **Shor's / Grover's algorithm:** quantum algorithms that break public-key crypto / halve symmetric key strength.
- **Harvest now, decrypt later:** record encrypted data today, decrypt it with a future quantum computer.
- **SUCI / SUPI:** concealed / permanent 5G subscriber identity. **5G-AKA:** 5G authentication. **NEA/NIA:** 5G radio encryption/integrity. **SBA / N32:** 5G core service interfaces / inter-operator link. **IPsec / IKEv2:** transport encryption.
- **MILP / HiGHS:** mixed-integer linear programming / the open-source solver used.
- **COBYLA:** classical optimiser used to tune QAOA angles.
- **LangGraph:** framework for building agent workflows as graphs.
- **COW:** Cell on Wheels.
