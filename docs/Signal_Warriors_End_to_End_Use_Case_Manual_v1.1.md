# Signal Warriors: End-to-End Use Case Manual

**A visual guide to the dashboard, the workflow and the technology behind it**

- **Version:** 1.1, with the new chapter 13 on quantum experiments
- **Date:** 25 December 2026
- **Code described:** commit `1cd5d83` plus the quantum experiments in the working folder
- **For:** operators, approvers, engineers, planners, security reviewers, judges and newcomers

> This is a demo. It uses recorded and simulated data, gives advice only, and never changes a real network.

**How to use this manual.** Read chapters 1 to 4 for the story. Use chapter 6 beside the open dashboard. Use the appendices to look up a label, a status or a source line. Text in **bold** is something you can press or open. Text in *italics* is wording from the screen.

<a id="sec-overview"></a>

# 1 Executive overview

<a id="sec-what"></a>

## 1.1 What Signal Warriors demonstrates

Signal Warriors is a demo of a mobile network's operations centre. It reads network measurements, finds problems, prepares two repair plans for each problem, and asks a person to decide.

It shows four ideas working together:

- **AI in operations.** A language model judges each location, explains the likely cause, picks a fix and writes the report.
- **Quantum optimisation.** The same repair choice is also solved by a quantum algorithm on a simulated quantum computer. Both plans get the same score, so they can be compared fairly.
- **A person in charge.** Risky plans wait for a signed decision. High-severity plans need signed votes from two different people.
- **Post-quantum security.** Files and decisions are protected with the 2024 NIST standards made to resist future quantum computers.

The full project name in the code is *HybridQuantumAI_5g6g_KPI_Prediction_routing*. The dashboard shows the short name, Signal Warriors.

<a id="sec-problem"></a>

## 1.2 The problem it addresses

A network team watches many measurements for many places. When something goes wrong, they must notice it, find the cause, choose a fix, get approval, give the work to the right engineer and write it down. Signal Warriors joins these steps in one flow and keeps a record that cannot be changed unnoticed.

<a id="sec-users"></a>

## 1.3 Who uses it

<a id="tab-1"></a>
**Table 1. People and what they do in the dashboard**

| Person | Main pages | What they do |
|---|---|---|
| NOC operator | Live home, Operations | Watches locations, processes files, opens incidents |
| Approver | Human approval | Signs in, compares plans, approves, asks for changes or rejects |
| Assigned engineer | Human approval, work tracker | Starts the work and marks it resolved |
| Network planner | Network planning | Tests events and compares routing, coverage and spectrum plans |
| Security reviewer | Quantum security, Attack lab | Verifies signatures and tests the defences |
| Anyone new | Key concepts, Project assistant | Learns the ideas and asks questions |

NOC means network operations centre.

<a id="sec-journey"></a>

## 1.4 The main journey

1. An operator processes a 15-minute file on **Operations**.
2. The agents find problem locations and open incidents.
3. Each incident gets a cause, an AI plan, a quantum plan, a comparison and a safety review.
4. An approver signs in on **Human approval** and decides.
5. The assigned engineer starts and finishes the work.
6. The dashboard writes a report. Every step stays in the signed audit trail.

[Chapter 4](#sec-workflow) follows one real incident through all of these steps.

<a id="sec-real"></a>

## 1.5 What is real, simulated or assumed

<a id="tab-2"></a>
**Table 2. Real, recorded, simulated and assumed parts**

| Part | Status | Detail |
|---|---|---|
| KPI values in the 15-minute files | Recorded | Unchanged rows from the supplied workbooks, played on a demo schedule |
| Live telemetry panel | Simulated | Random values around each location's averages. It is not radio telemetry |
| AI text and decisions | Real AI calls, if a key is set | Without a working key, labelled rules are used |
| Quantum computer | Simulated | Exact calculation on a normal computer. IBM hardware is optional and only used on request |
| Encryption and signatures | Real algorithms | Both ends of the tower link run on one computer, so the link itself is simulated |
| City coordinates | Real | Used to work out distance and delay between cities |
| Links, districts, neighbour sites, small cells | Assumed | The workbooks do not contain them |
| Planning events (flood, stadium and others) | Invented | Built from each location's own KPI file |
| Team names | Fictional | Placeholders in `data/team.json` |

<a id="sec-not"></a>

## 1.6 What the system does not do

- It does not change any real network equipment. All plans are advice.
- It does not receive live radio data.
- It does not search the internet for causes or fixes.
- It does not prove that quantum is better. With 8 possible fixes there are only 256 plans, and a normal computer checks them all.
- It does not keep incidents after the API restarts.

<a id="sec-arch"></a>

# 2 System map and architecture

<a id="sec-parts"></a>

## 2.1 The major parts

<a id="fig-architecture"></a>

![Figure 1. System architecture: browser, server and optional outside services](manual-images/diagram-architecture.svg)

1. **React app.** Draws the nine sections. The address after `#` selects the page.
2. **Polling.** Most pages ask the API for new data every few seconds.
3. **Live stream.** The live telemetry panel keeps one connection open and receives readings.
4. **Session storage.** Holds the signed-in role, name and code for this browser tab only.
5. **Local storage.** Remembers the light or dark theme.
6. **Project assistant.** Sends a question and up to 8 recent messages. The history is not saved.
7. **FastAPI routes.** Check each request and pass it to the right module.
8. **Operations coordinator.** Runs files, the schedule, incidents, approvals and work.
9. **Incident agents.** Eight agents handle a file and its incidents.
10. **Planners.** Three planning tools. They make no AI calls.
11. **Quantum engine.** Solves plan choices. Qiskit can rebuild the same circuit as a check.
12. **Security.** Signing, sealing, the audit trail and the attack lab.
13. **Data files.** Read when needed. The API does not write to them.
14. **Keys.** Created on the first start.
15. **AI provider.** Called by five incident agents and the project assistant.
16. **IBM Quantum.** Used only for a hardware run requested by a signed-in person.

<a id="sec-where"></a>

## 2.2 What runs where

<a id="tab-3"></a>
**Table 3. Browser-side and server-side work**

| Runs in the browser | Runs on the server |
|---|---|
| Drawing pages, charts, maps and animations | Reading CSV files and averaging measurements |
| Marking a value as unusual, using limits from the API | Learned limits, detection, forecasts and all agents |
| Remembering the signed-in person in this tab | Checking the approver code and permissions |
| Playing the flood animation in the Attack lab | Running the attack and every cryptographic check |
| Choosing a scenario or tool | Calculating routing, coverage and spectrum plans |

The browser never receives an AI key, a private key or a stored code hash. The development server (Vite) forwards every address that starts with `/api` to port 8000.

<a id="sec-datamoves"></a>

## 2.3 Data moving between the parts

<a id="tab-4"></a>
**Table 4. Main data flows**

| From | To | What moves |
|---|---|---|
| `data/batches` | IngestAgent | One capture file, signed and encrypted, then opened and checked |
| IngestAgent | DetectionAgent | One averaged reading per location |
| DetectionAgent | AI provider | Location id, unusual KPI values and how far they are from normal |
| Coordinator | Browser | Status, incidents, events and the team, as JSON |
| Browser | Coordinator | Decisions and work updates with the role and code headers |
| Coordinator | Audit trail | One signed record per plan, vote, decision and work update |
| Planners | Browser | Plans, maps and tables, as JSON |

Phone model, carrier, band and network type counts also go to the AI in the cause analysis step. The files hold no names or phone numbers.

<a id="sec-sourcemap"></a>

## 2.4 Source map

<a id="tab-5"></a>
**Table 5. Where to find each part in the source**

| Area | Files |
|---|---|
| Page shell and routes | `frontend/src/App.jsx`, `api.js`, `kpi.js`, `theme.jsx`, `ui.jsx` |
| Live home | `frontend/src/home/Home.jsx`, `Tower3D.jsx` |
| Operations and incident cards | `frontend/src/ops/` |
| Human approval | `frontend/src/approvals/` |
| Location data | `frontend/src/data/TowerDataPage.jsx` |
| Network planning | `frontend/src/network/` |
| Quantum security and Attack lab | `frontend/src/security/` |
| Help and assistant | `frontend/src/help/`, `ProjectAssistant.jsx` |
| API routes | `api/` |
| Agents, planners, quantum, security | `agents/` |
| AI provider settings | `config/settings.py` |
| Data | `data/` |
| Assistant facts | `knowledge_base/project_knowledge.json` |

[Appendix F](#sec-app-files) lists every module.

<a id="sec-setup"></a>

# 3 Setup and first run

<a id="sec-need"></a>

## 3.1 What you need

- Windows with PowerShell, Python 3.10 or newer, and Node.js with npm.
- Optional: one AI key, from Groq (free tier) or Anthropic (paid).
- Optional: an IBM Quantum token, only for real quantum hardware.

The software versions checked for this manual were Python 3.13, NumPy 2.5.5, pandas 2.3.3, FastAPI 0.165.1, LangGraph 1.2.25, cryptography 51.0.1 and Qiskit 2.3.1. NumPy 2 is needed, although the requirements file asks only for 1.24 (see [Appendix J](#sec-notes)).

<a id="sec-api-start"></a>

## 3.2 Start the API

Run these commands once, from the project folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Then start the API, and keep the window open:

```powershell
python run.py
```

The API listens on `http://127.0.0.1:8000`. It reloads by itself when a Python file changes, and every reload clears the incidents.

On the first start, the server creates its keys and one code for each team member in `data/keys/`. The plain codes are written once to a text file in that folder. Give each person their code, then delete that file. The server keeps only slow hashes of the codes.

<a id="sec-ui-start"></a>

## 3.3 Start the dashboard

In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The page opens on **Live home**.

<a id="sec-ai-setup"></a>

## 3.4 Choose an AI provider

Copy `.env.example` to `.env` and set one key. Never share or commit `.env`.

<a id="tab-6"></a>
**Table 6. AI settings**

| Setting | Meaning |
|---|---|
| `GROQ_API_KEY` | Groq key. Default model `openai/gpt-oss-120b` |
| `ANTHROPIC_API_KEY` | Anthropic key. Default model `claude-opus-5-5` |
| `SW_AI_PROVIDER` | Set to `claude` to use Claude when both keys exist. Otherwise Groq is used |
| `SW_GROQ_MODEL`, `SW_CLAUDE_MODEL` | Another model, if your key allows it |
| `SW_CLAUDE_EFFORT` | `low` (default) to `max` |
| `IBM_QUANTUM_TOKEN` | Optional. Allows runs on IBM quantum hardware |
| `SW_KEY_DIR` | Optional. Another folder for keys and code hashes |

Restart the API after changing `.env`. To list the models your key can use, run `python -m config.list_models`.

<a id="sec-noai"></a>

## 3.5 Run without an AI key

Everything still works. The anomaly model judges the locations, and rules write the cause, plan, review and report. The page labels every such result. [Figure 6](#fig-state-fallback) shows an example.

<a id="sec-demo"></a>

## 3.6 Start with demo data

1. Open **Operations**.
2. Press **Process next file** in the *Load network data* panel, or press **Play fast demo** at the top.
3. Wait until the incidents show *Awaiting approval*.
4. Open **Human approval**, sign in and decide.

> **Automatic start:** the first time you open **Operations** in a browser tab, Fast demo starts by itself if the schedule is off and files are left. Press **Pause** to stop it. It does not start again in that tab.

<a id="sec-demo-live"></a>

## 3.7 Demo schedule and live telemetry are different

<a id="tab-7"></a>
**Table 7. Two moving things that are easy to confuse**

|  | 15-minute files | Live telemetry panel |
|---|---|---|
| Source | Recorded workbook measurements | Random simulation around the averages |
| Speed | One file per press, per 30 seconds or per 15 minutes | One reading every 1, 2 or 5 seconds |
| Judged by | AI with the anomaly model | Anomaly model only |
| Opens incidents | Yes | No |
| Controlled by | *Load network data* and *Play fast demo* | *Pause*, *Start* and *Every* in the panel |

Neither is live radio data. The **Real time** schedule only means that recorded files are processed every 15 minutes.

<a id="sec-workflow"></a>

# 4 End-to-end core workflow

<a id="sec-flow"></a>

## 4.1 The flow at a glance

<a id="fig-flow"></a>

![Figure 2. End-to-end data and decision flow](manual-images/diagram-flow.svg)

1. **Capture file.** 120 rows: 15 measurements for each of 8 locations.
2. **Sign and encrypt.** Done in memory before the file is read.
3. **IngestAgent.** Refuses a file that was changed or not signed by its towers.
4. **DetectionAgent.** One AI call judges all 8 locations.
5. **AnalyzerAgent.** Explains the likely cause.
6. **OptimizerAgent.** The AI picks fixes from a list of eight.
7. **QuantumAgent.** Solves the same choice. Runs at the same time as step 6.
8. **ComparisonAgent.** Scores both plans the same way.
9. **ReviewerAgent.** Checks the package.
10. **Human approval.** Approve, request changes or reject.
11. **Assigned engineer.** Does the work.
12. **BriefAgent.** Writes the report after the decision.
13. **Signed audit trail.** Records every important step.

<a id="sec-stages"></a>

## 4.2 Stages in the code and on the screen

The code has **eight agents** in the incident pipeline. The incident page shows **nine stages**, because it adds two human stages and leaves out reading the file. The page then explains the result in **seven numbered cards** plus one Qiskit card.

<a id="tab-8"></a>
**Table 8. One flow, three ways to count it**

| Agent or person | Stage on the progress list | Card on the incident page |
|---|---|---|
| IngestAgent | not shown (see the activity log) | none |
| DetectionAgent | 1 Detect / predict incident | 1 What went wrong? |
| AnalyzerAgent | 2 Analyze likely cause | 2 Why did it happen? |
| OptimizerAgent | 3 AI solution | 3 What should we do? Two answers |
| QuantumAgent | 4 Quantum solution | 3, and the Qiskit card |
| ComparisonAgent | 5 Compare AI vs quantum | 4 AI vs Quantum: which answer is better, and why? |
| ReviewerAgent | 6 Review | 5 Is the plan safe to send to a person? |
| Approver | 7 Human approval | 6 Who decides, and who fixes it? |
| Assigned engineer | 8 Assigned engineer works on it | 6 |
| BriefAgent | 9 Brief | 7 Summary report |

The summary report card has its own nine-step picture, *The incident from start to finish*: Detected, Cause found, AI plan, Quantum plan, Recommended, Safety checks, Human decision, Fix work and Report.

<a id="fig-pipeline"></a>

![Figure 3. Agent pipeline: what each stage receives and produces](manual-images/diagram-pipeline.svg)

1. **IngestAgent** is a calculation. It also notes the worst phone value for each KPI.
2. **DetectionAgent** sees only KPIs that are at least one spread worse than normal.
3. **AnalyzerAgent** must quote the exact window averages, or its answer is refused.
4. **OptimizerAgent** may only use action ids from the catalog.
5. **QuantumAgent** uses no AI.
6. **ComparisonAgent** recommends the AI plan when both are equally good.
7. **ReviewerAgent** never approves anything by itself.
8. **Human approval** is the only way to accept a risky plan.
9. **Assigned engineer** is the owner of most actions in the chosen plan.
10. **BriefAgent** runs after the decision, also when the plan was rejected.

<a id="sec-example"></a>

## 4.3 Worked example: INC-0005 in Tokyo

This example was run for this manual with an AI key, on file `kpi_20261203_0000.csv`. AI wording and times change from run to run. The KPI values, plan scores and rules do not.

<a id="sec-w1"></a>

### 4.3.1 Step 1. Choose how files are processed

Press **Process next file**, or choose *Manual*, *Fast demo* or *Real time*. The schedule waits until earlier incidents have finished analysing before it takes the next file.

<a id="sec-w2"></a>

### 4.3.2 Step 2. Read and average the data

**IngestAgent** opens the sealed file, checks 8 tower signatures and averages 15 measurements per location. Tokyo's congestion averages 2.467 of 3 and its jitter 3.316 ms.

<a id="sec-w3"></a>

### 4.3.3 Step 3. Detect and forecast

<a id="fig-detection"></a>

![Figure 4. How a window becomes healthy, predicted or an incident](manual-images/diagram-detection.svg)

1. **Window averages** for the ten judged KPIs.
2. **Anomaly model.** It learned from 2,512 older windows. Tokyo scored 96: worse than 96% of them.
3. **AI verdict.** The AI said *medium* for Tokyo.
4. **Two safety checks.** The model rated the window high, so the AI could not lower it.
5. **Forecast.** Runs when at least 12 windows are known. It never lowers a result.
6. **Incident.** A new incident opens if the location has no open one.
7. **Predicted.** Healthy now, but a KPI has at least a 40% chance of passing its limit within an hour.
8. **Healthy.** Nothing opens.

The incident page shows the badge *AI + safety check* and the full reason. If a location already has an open incident, the new problem is counted as a repeat instead.

<a id="sec-w4"></a>

### 4.3.4 Step 4. Find the likely cause

**AnalyzerAgent** wrote that raised congestion with higher jitter was the likely cause, with *medium* confidence, and quoted four KPI values as evidence. A quoted value that does not match the data makes the whole answer invalid, and rules are used instead.

<a id="sec-w5"></a>

### 4.3.5 Step 5. Make the AI plan

**OptimizerAgent** chose *Load-balance to neighbours* and *Apply QoS traffic shaping*.

> **What really happened:** the first AI request for this step hit the provider's free-tier limit (HTTP 429). The dashboard used its rule-based plan and labelled it. After the approver asked for changes, the AI answered normally and chose the same two actions.

<a id="sec-w6"></a>

### 4.3.6 Step 6. Make the quantum plan

**QuantumAgent** found the same two actions. Its last circuit returned the best plan in 57% of runs. A random guess would do so in 0.4%.

<a id="sec-w7"></a>

### 4.3.7 Step 7. Compare the plans

Both plans scored 7.42, which is 100% of the best possible score. The result was a tie, so the AI plan was recommended because it runs on normal servers. [Section 8.6](#sec-score) explains the score.

<a id="sec-w8"></a>

### 4.3.8 Step 8. Review the package

**ReviewerAgent** ran five rule checks and one AI check. All passed, and the verdict was *ready for approval*.

<a id="sec-w9"></a>

### 4.3.9 Step 9. Route it for approval

<a id="tab-9"></a>
**Table 9. How the approval route is chosen**

| Situation | Route |
|---|---|
| High severity | Signed votes from 2 of 3: Shift Manager, Duty Engineer, RF Engineer |
| Reviewer verdict is *needs attention* | A person must decide |
| Any action with medium or high risk | A person must decide |
| The AI asked for approval | A person must decide |
| Only low-risk actions, not high severity, no reviewer flag | Approved by policy, signed as *Auto-approved* |

For incidents that are not high severity, the person is the Duty Network Engineer or the NOC Shift Manager. In the same file, INC-0002 (Mumbai) and INC-0004 (San Francisco) had low-risk plans and were approved by policy.

<a id="sec-w10"></a>

### 4.3.10 Step 10. Decide

Meera signed in and used **Request changes** with a comment. Only the AI plan, comparison and review ran again. The cause and the quantum plan were kept. Then Meera signed vote 1 and Arjun signed vote 2 for the same plan, and the incident became *Approved · assigned*.

<a id="sec-w11"></a>

### 4.3.11 Step 11. Do the work

The plan went to Sneha Pillai, Capacity Planning Engineer. Sneha pressed **Start work**, then **Mark resolved**, with a note each time. When a plan has actions for different teams, the whole plan goes to the team with the most actions. If teams are equal, the first action in the catalog order decides.

<a id="sec-w12"></a>

### 4.3.12 Step 12. Read the report

**BriefAgent** wrote a title and summary. The report sections are filled from the data, not written freely by the AI. The audit trail held 22 signed records at the end of the session.

<a id="fig-lifecycle"></a>

![Figure 5. Human approval and work-tracking lifecycle](manual-images/diagram-lifecycle.svg)

1. **Analyzing.** Agents are working, also after a change request.
2. **Awaiting approval.** The plan is locked and signed.
3. **Approved · assigned.** An engineer is named.
4. **In progress.** Set by **Start work**.
5. **Resolved.** Set by **Mark resolved**. The API also accepts going from approved straight to resolved.
6. **Rejected.** The incident closes without work.
7. **Error.** An unexpected failure. The message is shown on the incident.
8. **Signed records.** Each action adds a record.
9. **Brief.** Written after an approval or a rejection. Its last section changes with the work status.

<a id="sec-states"></a>

## 4.4 States you may see

<a id="tab-10"></a>
**Table 10. Dashboard states in the workflow**

| State | What you see | What to do |
|---|---|---|
| No data | *No data yet*, *Process a file to see this location*, *No incidents yet* | Process a file |
| Running | *Analyzing*, *Working…*, *Waiting for the previous step…* | Wait. Free AI plans can take a minute or more |
| AI unavailable | Badges *Rule-based (AI unavailable)* or *Anomaly model · AI unavailable* | Continue, or check the AI key |
| Waiting for approval | *Awaiting approval*, a number beside **Human approval** | Sign in and decide |
| Needs attention | *Some checks failed: the approver must read them carefully* | Read the failed check first |
| Error | Status *Error* and a red message on the incident | See [Chapter 11](#sec-trouble) |
| Completed | *Resolved* or *Rejected*, and a written report | Read the report |
| All files used | *All files processed* and *All files played* | Sign in and press **Start over** |

<a id="fig-state-fallback"></a>

![Figure 6. The same capture file judged without AI (San Francisco)](manual-images/state-fallback.jpg)

1. **The anomaly model decided.** The badge says that the AI could not be reached and the anomaly model decided.
2. **Model's reason.** The reason is a fixed sentence with the unusualness score.

<a id="fig-state-attention"></a>

![Figure 7. A review with a failed check](manual-images/state-attention.jpg)

1. **Some checks failed.** The verdict asks the approver to be careful. The plan is never approved by policy in this case.
2. **Failed check.** A red cross marks the failed check and explains it.
3. **Reviewer note.** The note says that the AI consistency review was skipped.

The same measurements gave different results with and without AI. With AI, San Francisco had one bad KPI and a one-action plan. Without AI, the model found two bad KPIs and the plan left one of them only partly covered. The severity was medium both times.

<a id="sec-shell"></a>

# 5 Dashboard shell and navigation

<a id="sec-frame"></a>

## 5.1 The page frame

<a id="fig-shell"></a>

![Figure 8. The application shell on the Operations page](manual-images/shell.jpg)

1. **Brand link.** Opens **Live home**. The small text is the full project name.
2. **Current section.** The current page has a blue background and a coloured edge.
3. **Section list.** Eight links in this picture; version 1.1 adds *Quantum experiments*. Each changes the address after `#`.
4. **Pending approvals.** How many incidents wait for approval. It disappears at zero.
5. **Light / dark switch.** Switches between *Light mode* and *Dark mode*. The choice is remembered.
6. **API connection.** *API connected*, *Connecting to the API…* or *API unavailable*. Checked every 2 seconds.
7. **Who is signed in.** *Signed in as* and the name, or *Not signed in* with a link to sign in.
8. **Data note.** A reminder of what is recorded, simulated and advisory.
9. **Page area.** The selected page.
10. **Project assistant.** Opens the project assistant ([Section 6.9](#sec-assistant)).

<a id="sec-routes"></a>

## 5.2 Sections and addresses

<a id="tab-11"></a>
**Table 11. Sections, addresses and detail addresses**

| Menu label | Address | Detail address | Page title |
|---|---|---|---|
| Live home | `#/home` | none | Every location, live in 3D. |
| Operations | `#/ops` | `#/ops/INC-0001` opens that incident | Signal Warriors NOC |
| Human approval | `#/approvals` | `#/approvals/INC-0001` selects that incident | Human approval |
| Location data | `#/data` | none | Location data |
| Network planning | `#/planning` | none | Network planning |
| Quantum experiments | `#/experiments` | none, see [Chapter 13](#sec-xp) | Quantum experiments |
| Quantum security | `#/security` | none | Quantum security |
| Attack lab | `#/lab` | `#/lab/ddos`, `tamper`, `replay`, `impersonate`, `harvest`, `downgrade`, `brute`, `steal`, `audit` | Try to break it. |
| Key concepts | `#/help` | `#/help/` and a topic id, see [Section 6.8](#sec-help) | Key concepts |

An unknown address opens **Live home**. An unknown attack opens the DDoS flood. An unknown help topic shows *Unknown help topic.* The page scrolls to the top when the section changes, but not when you switch attacks or incidents.

<a id="sec-helptips"></a>

## 5.3 Help buttons

<a id="fig-tooltip"></a>

![Figure 9. A help tooltip](manual-images/tooltip.jpg)

1. **Help button.** A question mark beside a title. Its spoken name is *What is …?*
2. **Topic title.** The topic title.
3. **Short explanation.** A short explanation.
4. **Key details.** Opens the full topic page.

Point at the button, focus it with the keyboard or click it. **Escape** closes it.

<a id="sec-shell-other"></a>

## 5.4 Other shell behaviour

- **Skip to content** appears when you press Tab first. It moves the keyboard to the page area.
- When the API cannot be reached, a red banner appears ([Figure 108](#fig-state-down)). The page reconnects by itself.
- On narrow screens the menu becomes a drawer with **Open menu** and **Close menu** ([Section 6.10](#sec-narrow)).
- Honest labels, not buttons: *Demo CSV data · 8 locations*, *1 file = 15-minute window*, *Quantum is simulated on a normal computer*, *Advisory only · no real equipment changed*, *Tower link simulated locally*.

<a id="sec-tabs"></a>

# 6 Complete tab-by-tab reference

Each part below lists the visible regions, what every control does, and what happens on the server. *Information* means that you can only read it. API paths are explained in [Chapter 9](#sec-api).

<a id="sec-home"></a>

## 6.1 Live home

**Purpose:** a visual summary of all locations. **For:** everyone. **Sign-in:** not needed. **Address:** `#/home`.

<a id="fig-home-hero"></a>

![Figure 10. Live home: introduction and four numbers](manual-images/home-hero.jpg)

1. **Introduction.** The introduction, with the line *8 locations · 4 countries*.
2. **Files processed.** How many of the 100 demo files are done.
3. **Locations with an issue.** Locations whose newest window is an incident.
4. **Waiting for approval.** Incidents waiting for a decision. Orange when not zero.
5. **Last file sealed in.** Time to sign and encrypt the last file, in milliseconds.

<a id="fig-home-ticker"></a>

![Figure 11. The strip of locations (moves to the one you look at)](manual-images/home-ticker.jpg)

1. **Selected location.** The location in the middle of the screen.
2. **Other location.** Click another name to scroll to it. The dot shows its state.

<a id="fig-home-tower"></a>

![Figure 12. One location with its 3D tower and data card](manual-images/home-tower.jpg)

1. **3D tower name.** Which tower is shown. *Live 3D* means animated, not live radio data.
2. **3D tower.** Drag it, or use the arrow keys, to turn it. Gaps in the waves grow with the dropped-connection rate.
3. **Antenna legend.** *Coverage antenna*, *Delay antenna* and *Speed antenna*. Red means that a KPI in that group was judged bad.
4. **State.** *Healthy*, *Waiting* (no data, or a predicted problem) or *Incident* with its severity.
5. **Unusualness score.** Unusualness from 0 to 100, shown as */100 unusual*.
6. **Problem labels.** Problem names, or *No problem in this window.*
7. **Reason.** The reason, marked *AI* or *Anomaly model*.
8. **KPI values.** The ten judged KPIs of the newest window. A red tile was judged bad.
9. **Links.** **Open INC-…** opens the incident, on the approval page if it is waiting. **Location data** opens the data page.

<a id="tab-12"></a>
**Table 12. What each antenna group contains**

| Antenna | KPIs |
|---|---|
| Coverage | Signal strength, dropped connections, handovers |
| Delay | Delay, jitter, internet ping |
| Speed | Download, upload, congestion, video quality |

If a warning exists, a line such as *Next 60 min* names the KPI and its chance, *% likely*.

<a id="fig-home-minds"></a>

![Figure 13. Two minds, one network: the AI panel and the quantum panel](manual-images/home-minds.jpg)

1. **Agent list.** Every agent with *AI* or *Calc*, and the last time it was seen in the newest 40 events. A dash means not in that list.
2. **Latest agent work.** The four newest agent results. Before any work it says *Waiting for the next file…*
3. **Eight qubits.** Decoration for the eight simulated qubits.
4. **Who won.** Results over all incidents: *AI wins*, *Quantum wins* and *Ties*.
5. **Honesty label.** A reminder. Note that low-risk plans can be approved by policy, without a person ([Section 4.3.9](#sec-w9)).

The button **See INC-…: AI vs Quantum** opens an incident on the approval page.

<a id="fig-home-lock"></a>

![Figure 14. Post-quantum lock and section cards](manual-images/home-lock.jpg)

1. **File size before and after sealing.** The *KPI file* and its *Sealed* size in bytes. Sealed is larger because it carries eight signatures.
2. **Lock facts.** *Lock* (method), *Signature*, *Seal / open* times and *Checked*: *Signature valid* or *Signature failed*.
3. **File progress.** One square per file: done, now or later. With a schedule, it also shows *next in* and the seconds.
4. **Section cards.** **Open a section**: seven links to the other pages. *waiting* shows open approvals.

The bar at the bottom (*Signal Warriors · live network*) names what is on screen and links to it. Its round button is **Pause motion** or **Play motion**. Motion starts paused if your computer asks for reduced motion.

<a id="tab-13"></a>
**Table 13. Live home: data and refresh**

| Data | API call | Refresh |
|---|---|---|
| Locations, files, lock | `GET /api/ops/status` | 2 s |
| Incidents and wins | `GET /api/ops/incidents` | 5 s |
| Agent work | `GET /api/ops/events` | 3 s |
| Agent list | `GET /api/ops/agents` | 60 s |

<a id="sec-ops"></a>

## 6.2 Operations

**Purpose:** watch locations, process files and study incidents. **For:** operators. **Sign-in:** only for *Start over*. **Address:** `#/ops`.

<a id="sec-ops-header"></a>

### 6.2.1 Header, live tiles and summary

<a id="fig-ops-header"></a>

![Figure 15. Operations header, live tiles and summary strip](manual-images/ops-header.jpg)

1. **Playback state.** *PLAYING · Fast demo*, *PLAYING · Real time*, *Paused* or *All files played*.
2. **Play fast demo / Pause.** Starts the 30-second schedule. While playing it becomes **Pause**. Calls `POST /api/ops/schedule`.
3. **Live average tile.** Average of the newest simulated reading over all locations. The four tiles are *Average download*, *Average delay*, *Average signal* and *Dropped connections*.
4. **Sparkline.** The last 45 readings as a small line.
5. **Tile verdict.** *Normal in all locations*, *Unusual in 2 of 8 locations* or *Waiting for the live feed*.
6. **Files.** Files processed and total, with a small bar.
7. **Locations with an issue.** Locations with an open incident. This can differ from the Live home number, which counts only the newest window.
8. **Waiting for approval.** Incidents waiting. **Review** opens the approval page.
9. **Work in progress.** Approved plus in-progress incidents.
10. **Resolved.** Resolved incidents.

While a schedule runs, *Next file in* counts down. The four tiles come from the simulated live feed, not from the capture files.

<a id="sec-ops-live"></a>

### 6.2.2 Live telemetry

<a id="fig-ops-live"></a>

![Figure 16. Live telemetry panel](manual-images/ops-live.jpg)

1. **Stream state.** *Streaming*, *Connecting…*, *Reconnecting…* or *Paused*.
2. **Simulation label.** *Simulated live · not radio telemetry.* Always visible.
3. **Reading interval.** **Every** 1, 2 or 5 seconds. Changing it starts a new simulation.
4. **Pause / Start.** **Pause** closes the stream. **Start** opens a new one.
5. **Location buttons.** Choose the location to highlight. The text is *Normal*, *Unusual* or *Serious*, judged by the anomaly model.
6. **Chart legend.** The chosen KPI and unit, the highlighted location, *other locations* and the *learned limit*.
7. **Live chart.** Up to 90 readings. Point at it to see all locations at one moment.
8. **Now line.** The chosen location, its simulated episode and its unusualness. Episodes are *Normal*, *Weak coverage*, *Busy cells* and *Slow transport link*.
9. **KPI buttons.** Choose the KPI to chart. A warning sign marks a value past its learned limit.

The browser opens `GET /api/live?interval=…` as a stream. Before two readings arrive it says *Waiting for live readings…*

<a id="sec-ops-glance"></a>

### 6.2.3 Locations at a glance and the secure link

<a id="fig-ops-glance"></a>

![Figure 17. Locations at a glance, and Secure link to the NOC](manual-images/ops-glance.jpg)

1. **Location row.** One location and country, with the score of its newest window.
2. **Unusualness bar.** Bar length is the unusualness. 100 is worse than every past window.
3. **State and problem names.** *Issue*, *At risk*, *Healthy* or *No data*, and up to three problem names.
4. **Signature check.** *Signed & verified* or *Check failed* for the last file.
5. **Link diagram.** Eight locations around the NOC. Dots move along the lines while a schedule runs. It is a drawing, not real network traffic.
6. **Last sealed file.** Method, sealed size and time for the last file.

<a id="sec-ops-feed"></a>

### 6.2.4 Alarms & events

<a id="fig-ops-feed"></a>

![Figure 18. Alarms & events](manual-images/ops-feed.jpg)

1. **Waiting for approval.** Incidents waiting for approval. Opens the approval page.
2. **Event type.** *Critical* (high severity or an error), *Degraded* (other severity, or AI not available) or *Event* (normal agent work).
3. **Time.** When it happened, in your computer's time zone.
4. **Title.** The incident and location, or the agent and what it worked on.
5. **What happened.** Problem names or the agent's one-line result.

The panel mixes the 4 newest incidents with the 8 newest agent events and shows the latest 8. When empty it says *Nothing yet. Events appear as files are processed.*

<a id="sec-ops-cards"></a>

### 6.2.5 Location health

<a id="fig-ops-cards"></a>

![Figure 19. Location health for the latest 15-minute window (first four of eight)](manual-images/ops-cards.jpg)

1. **State badge.** *Issue*, *May get worse*, *Healthy* or *No data yet*.
2. **Unusual score.** Unusualness from 0 to 100.
3. **Who decided, and why.** *Decided by AI*, *AI + safety check* or *Anomaly model · AI unavailable*, and the reason.
4. **Ten judged KPIs.** The average of 15 measurements. Point at a row for its meaning and learned limit.
5. **KPI judged bad.** A red row was judged bad. An orange sign without a red row is past its limit but was not judged a problem.
6. **Open incident.** Shows the incident below. Appears only while the location has an open incident.

When a warning exists, *Next-hour forecast* lists the KPI and its chance.

<a id="sec-ops-list"></a>

### 6.2.6 Incident list and title

<a id="fig-ops-list"></a>

![Figure 20. Incident list and the selected incident](manual-images/ops-list.jpg)

1. **Incident count.** All incidents, newest first.
2. **Selected incident.** Click to open. Calls `GET /api/ops/incidents/{id}` every 2 seconds.
3. **Severity.** *High severity*, *Medium severity* or *Low · predicted*.
4. **Problems.** The KPIs judged bad.
5. **Status.** The incident status. Under it, *Recommended: AI plan* or *Quantum plan*.
6. **Incident title.** Location and the bad KPIs in plain words. For a prediction it ends with *may go bad*.
7. **Severity and status.** Severity and status again.
8. **Step strip.** One block per stage, and a sentence such as *6 of 9 steps finished · now: Human approval*.

With nothing selected the panel says *Choose an incident to see what went wrong…* While data arrives it says *Loading incident…*

<a id="sec-ops-timeline"></a>

### 6.2.7 Incident progress

<a id="fig-ops-timeline"></a>

![Figure 21. Incident progress list](manual-images/ops-timeline.jpg)

1. **Step marker.** A tick when finished, otherwise the stage number.
2. **Step name.** The stage name.
3. **Who does it.** *AI*, *Quantum computer (simulated)*, *Calculation*, *Rules + AI*, *Person (approver)* or *Person (engineer)*.
4. **Step status.** The stage status, see [Appendix B](#sec-status-inventory).
5. **Time taken.** Time for this stage in milliseconds. For AI it includes waiting for the provider.
6. **Result in one line.** The result of the stage in one line.

<a id="sec-card1"></a>

### 6.2.8 Card 1: What went wrong?

<a id="fig-inc-detection"></a>

![Figure 22. What went wrong?](manual-images/inc-detection.jpg)

1. **Who decided.** Who decided: *Decided by AI*, *AI + safety check* or *Anomaly model · AI unavailable*.
2. **Reason.** Why this is a problem. Written by the AI, except for the safety sentence.
3. **Facts.** *Location*, *Window* (Indian time), severity and *Unusualness*. *Still bad in … later window(s)* appears for repeats.
4. **Normal and unusual zones.** Red is the unusual side and green the normal side of the learned limit.
5. **Learned limit.** The learned limit.
6. **Measured average.** The average of 15 phones, shown as a large marker.
7. **Legend.** The markers: *average of 15 phones*, *worst phone*, *unusual (worst 10%)* and *normal zone*.
8. **Exact values.** Opens the numbers, the usual range and the *worst phone* value.

A prediction shows *may go bad*, a *% chance* and *within … minutes*. Until 12 windows exist, a note says *The next-hour forecast starts once 12 windows (3 hours) of data are collected*.

<a id="sec-card2"></a>

### 6.2.9 Card 2: Why did it happen?

<a id="fig-inc-cause"></a>

![Figure 23. Why did it happen?](manual-images/inc-cause.jpg)

1. **Written by.** *Written by AI* or *Rule-based (AI unavailable)*.
2. **Evidence.** Up to four KPI values used as evidence.
3. **Likely cause.** The likely cause. It is an opinion, not proof.
4. **Confidence.** *low*, *medium* or *high*. Rule-based answers are always *low*.
5. **Why the evidence matters.** Opens the reason for each piece of evidence.

<a id="sec-card3"></a>

### 6.2.10 Card 3: What should we do? Two answers

<a id="fig-inc-plans"></a>

![Figure 24. Two answers: scores and chosen fixes](manual-images/inc-plans.jpg)

1. **Issue in plain words.** A short description of the problem, written with the AI plan.
2. **Score bars.** Each bar is the share of the best possible score. The numbers are the share and the score.
3. **AI, Quantum and best plan.** Three columns: *AI*, *Quantum* and *Best of all 256*.
4. **One possible fix.** One of the eight possible fixes. `q0` to `q7` are the qubit numbers.
5. **Chosen fix.** A tick means that the plan uses the fix.

<a id="fig-inc-plans-detail"></a>

![Figure 25. Step-by-step fixes of each plan (opened)](manual-images/inc-plans-detail.jpg)

1. **AI solution.** The AI plan, and whether a language model or a simple rule chose it. *Best* marks the recommended plan.
2. **One fix.** What the fix does, *Fixes* (KPIs it helps), *Done by* and *Risk*.
3. **Quantum solution.** The quantum plan.
4. **Score line.** *Plan score*, *Best possible reached* and *Problems covered*.
5. **Approval flag.** Says if a person must approve, and why.

When both plans are the same, a box explains *Both chose the same fixes. That is expected here.* A plan with no actions says *No fix needed: keep monitoring.*

<a id="fig-inc-tech"></a>

![Figure 26. Technical details of both plans (opened)](manual-images/inc-tech.jpg)

1. **How the AI plan was made.** The method, the reason and the time of the AI plan. The quantum line below adds qubits, circuit, two-qubit gates and shots.
2. **BF-DCQO and QAOA compared.** *Found the best plan?*, *Chance per run* and *Time* for *BF-DCQO (2024), used* and *QAOA (2014), baseline*.
3. **Most likely measured answers.** *Measured result* as eight bits, its *Fixes*, *Chance per run* and *Score*.

<a id="sec-qiskit"></a>

### 6.2.11 Check the quantum answer with Qiskit

<a id="fig-inc-qiskit"></a>

![Figure 27. Qiskit card: the search and the run controls](manual-images/inc-qiskit.jpg)

1. **256 possible plans.** Each dot is one plan: *best plan*, *other likely answers* or *other plans*.
2. **Best plan as 8 qubits.** The best plan as eight qubits. 1 means use the fix.
3. **Chance in one try.** *Random guess* compared with *Quantum circuit*.
4. **Learning per round.** The share of shots on the best plan after each learning round.
5. **Run on.** **Qiskit simulator** or **IBM quantum computer**. Hardware needs a token and sign-in.
6. **Shots.** 100, 250, 500, 1,000, 2,000 or 4,000. More shots give a steadier result.
7. **Run.** Starts the run. Calls `POST /api/qiskit/incidents/{id}/runs`.

<a id="fig-inc-qiskit-result"></a>

![Figure 28. Qiskit card: result of a simulator run](manual-images/inc-qiskit-result.jpg)

1. **List of runs.** *Where*, *Shots*, *Found the best plan?*, *Shots on the best plan*, *Shots for 99% sure*, *Compiled circuit* and *Time*. In this picture a second run has just started.
2. **Three checks.** *Same circuit as our engine*, *Found the best plan* and *Same answer as the QuantumAgent*.
3. **Where the shots landed.** The most common answers and how many shots gave them.
4. **Measured and noise-free.** *Measured* compared with *Noise-free theory*.

**Details of the latest finished run** adds the answer, the circuit after compiling, the learning rounds, a table of measured results and the circuit text (*OpenQASM 2 source*). Runs are kept in memory only. No hardware run was made for this manual.

<a id="tab-14"></a>
**Table 14. Qiskit messages**

| Message | Meaning |
|---|---|
| Needs IBM_QUANTUM_TOKEN in .env | Hardware is not configured |
| Sign in on the Human approval tab first: hardware runs use the team's IBM minutes. | Token is set, but nobody is signed in |
| Waiting in IBM's queue. / Running on the IBM quantum computer. | A hardware job is not finished |
| Qiskit is not installed on the server. | The simulator run is not possible either |

<a id="sec-card4"></a>

### 6.2.12 Card 4: AI vs Quantum

<a id="fig-inc-compare"></a>

![Figure 29. AI vs Quantum: which answer is better, and why?](manual-images/inc-compare.jpg)

1. **Recommended plan.** *Best: AI solution* or *Best: Quantum solution*.
2. **Verdict.** The result in one or two sentences.
3. **Two sides.** Both sides. *Recommended* marks one of them.
4. **Compared measure.** Five measures: *Plan score*, *Share of best plan*, *Problems covered*, *Compute time* and *Fixes in the plan*. A star marks the better side.
5. **Reasons.** The reasons, including honest limits of the quantum result.

<a id="fig-inc-compare-table"></a>

![Figure 30. Full comparison table (opened)](manual-images/inc-compare-table.jpg)

1. **What is compared.** Nine rows, each with a short explanation.
2. **AI solution.** The value for the AI plan.
3. **Quantum solution.** The value for the quantum plan.
4. **Better.** *AI*, *Quantum*, *Equal*, or a dash when it is only information.

*Hardware needed* and *Explainability* are always given to the AI plan. They are fixed judgements in the code, not measurements.

<a id="sec-card56"></a>

### 6.2.13 Cards 5 and 6: review, decision and work

<a id="fig-inc-review"></a>

![Figure 31. Safety review, and who decides](manual-images/inc-review.jpg)

1. **Written by.** Who wrote the notes.
2. **Reviewer verdict.** *All checks passed: sent to a person for approval.* or *Some checks failed…*
3. **Checks.** Five rule checks and, with AI, *AI consistency review*.
4. **Incident status.** The incident status.
5. **Who must decide.** Who must decide and why, with **Open in the Human approval tab**. Not shown when approved by policy.
6. **History.** Opens the *History of this incident*.

<a id="tab-15"></a>
**Table 15. The six reviewer checks**

| Check | Passes when |
|---|---|
| Evidence matches the data | Every quoted KPI value equals the window average |
| No conflicting actions | The recommended plan has no forbidden pair |
| Breached KPIs covered | The chosen fixes reach a combined strength of 0.5 on every bad KPI |
| Close to the best possible plan | The plan has at least 90% of the best score |
| Advisory only | Always passes. It reminds you that nothing changes by itself |
| AI consistency review | The AI finds cause, actions and steps consistent |

<a id="fig-inc-decision"></a>

![Figure 32. Card 6 after the decision](manual-images/inc-decision.jpg)

1. **Incident status.** The status after the work.
2. **Decision.** Who decided, in which role, and when.
3. **Chosen plan.** The plan that was chosen, then the comment and the assigned engineer.
4. **History of this incident.** Every event of this incident, with time and person.

<a id="sec-card7"></a>

### 6.2.14 Card 7: Summary report

<a id="fig-inc-brief"></a>

![Figure 33. Summary report: journey and summary](manual-images/inc-brief.jpg)

1. **Written by.** *Written by AI* or *Rule-based (AI unavailable)*.
2. **Incident journey.** Nine steps from *Detected* to *Report*, each with its result.
3. **Four facts.** *Severity*, *Best possible score*, *Winner* and *Status*.
4. **Report title.** Written by the AI, at most 120 characters.
5. **Plain summary.** A short summary for a newcomer.
6. **Report section.** *1. What happened* and *2. Why it likely happened*, filled from the data.

<a id="fig-inc-brief-end"></a>

![Figure 34. Summary report: the remaining sections](manual-images/inc-brief-end.jpg)

1. **The two solutions.** Both plans, their scores and the comparison.
2. **Review.** Every check with *Passed* or *FAILED*.
3. **Human decision.** Who decided, when and with what comment.
4. **Who is fixing it.** The engineer, the work status and the steps of the chosen plan.
5. **Disclaimers.** Three fixed limits of the demo.

Before the decision the card says *The report is written after the human decision.* The AI summary is not rewritten when the work status changes later. Only section 6 is updated.

<a id="sec-ops-controls"></a>

### 6.2.15 Load network data

<a id="fig-ops-controls"></a>

![Figure 35. Load network data](manual-images/ops-controls.jpg)

1. **Next file.** The file that comes next, or *All files processed*.
2. **Process next file.** Processes one file now. Shows *Processing…* while the detection step runs. Calls `POST /api/ops/batches/next`.
3. **Start over.** Clears all incidents and returns to the first file. The audit trail is kept and records who did it. Calls `POST /api/ops/reset`.
4. **Sign-in hint.** **Start over** needs a signed-in team member. Any role may use it.
5. **Manual.** Nothing happens until you press the button.
6. **Fast demo.** One file every 30 seconds, or later if incidents are still being analysed.
7. **Real time.** One file every 15 minutes. Still recorded data.
8. **Last file.** File name, window, number of samples and new incidents.

> **Warning:** *Start over* cannot be undone. It removes every incident, decision and report from the dashboard, and incident numbers start again at INC-0001. Only the audit trail keeps the old records, until the API restarts.

<a id="sec-ops-log"></a>

### 6.2.16 Agent activity log

<a id="fig-ops-log"></a>

![Figure 36. Agent activity log (opened)](manual-images/ops-log.jpg)

1. **Time.** When the step finished.
2. **Agent.** The agent.
3. **For.** The incident, or the capture file.
4. **Result.** The result, or the error.
5. **Took.** Time taken.

It shows the newest 25 events, without *running* ones. The server keeps up to 300.

<a id="sec-approvals"></a>

## 6.3 Human approval

**Purpose:** decide on incidents and follow the work. **For:** approvers and engineers. **Sign-in:** needed for every action. **Address:** `#/approvals`.

<a id="sec-signin"></a>

### 6.3.1 Sign-in and queue

<a id="fig-appr-queue"></a>

![Figure 37. Human approval before sign-in](manual-images/appr-queue.jpg)

1. **Honesty label.** A reminder that the quantum result is simulated.
2. **Team member.** Choose your name and role.
3. **Approver code.** Type your personal code. The example text in the box is not a real code.
4. **Sign in.** Checks the code with `POST /api/security/login`. Shows *Checking…* while it works.
5. **Waiting for approval.** Number of waiting incidents. When empty it says *Nothing is waiting.*
6. **Queue entry.** Incident, severity, problems, *To:* the approver and *since* the time.
7. **Incident to review.** The incident to review. Its decision box and evidence follow below.

<a id="fig-appr-signed"></a>

![Figure 38. After sign-in](manual-images/appr-signed.jpg)

1. **Signed-in person.** Name and job title.
2. **Key fingerprint.** The fingerprint of this person's public signing key. It is not secret.
3. **Sign out.** Forgets the person and code in this tab.

The code stays in the browser tab's session storage and is sent with each signed action. It is never shown again. If the server answers that the code is not valid, the page signs you out.

<a id="tab-16"></a>
**Table 16. Sign-in messages**

| Message | Cause |
|---|---|
| Sign in with your approver code first. | An action was sent without a role and code |
| Wrong approver code. | The code does not belong to that person |
| Too many wrong codes. Try again in 60 seconds. | Five wrong codes within 60 seconds. The right code is refused too until the wait is over |
| Unknown team member. | The role is not in the team file |

<a id="sec-permissions"></a>

### 6.3.2 Who may do what

<a id="tab-17"></a>
**Table 17. Role and permission rules checked by the server**

| Action | Not high severity | High severity |
|---|---|---|
| Approve | Duty Network Engineer or NOC Shift Manager, one signature | 2 different members of the group, same plan |
| Request changes | Duty Network Engineer or NOC Shift Manager | Any one group member |
| Reject | Duty Network Engineer or NOC Shift Manager | Any one group member |
| Start work, Mark resolved | The assigned engineer or the NOC Shift Manager | Same |
| Start over | Any signed-in team member | Same |

The group for high severity is the NOC Shift Manager, the Duty Network Engineer and the RF Optimisation Engineer.

<a id="sec-decide"></a>

### 6.3.3 Decide

<a id="fig-appr-decide"></a>

![Figure 39. Decision form for a high-severity incident](manual-images/appr-decide.jpg)

1. **Why it was routed here.** Severity, who must sign, and the reason.
2. **Vote counter.** *2-of-3 approval group* and the number of signed votes.
3. **Group member.** Each member with *not signed yet* or the signed plan.
4. **AI solution.** The AI plan with its actions and score. *Recommended* marks the suggested plan.
5. **Quantum solution.** The quantum plan. You may choose the plan that is not recommended.
6. **Who is signing.** Your name and which vote this is.
7. **Comment.** Optional, but required for **Request changes**. At most 1,000 characters.
8. **Sign vote.** Signs one vote. The last vote is labelled *Sign vote 2 of 2, approve and assign*.
9. **Request changes.** Sends the comment to the AI optimizer. Votes start again from zero.
10. **Reject.** Closes the incident without work.

For other incidents there is no group box and the main button is **Approve and assign**. The three buttons show *Signing and saving…*, *Sending…* and *Rejecting…* while they work. All use `POST /api/ops/incidents/{id}/decision`.

<a id="fig-appr-vote1"></a>

![Figure 40. After the first vote](manual-images/appr-vote1.jpg)

1. **1 of 2 votes.** One circle is filled.
2. **Signed vote.** The member who signed, the chosen plan and the signature size.
3. **You already signed.** You cannot vote twice. Another member must sign in.
4. **Other plan is locked.** The other plan is locked, because both votes must be for the same plan.

<a id="fig-appr-locked"></a>

![Figure 41. Form while nobody is signed in](manual-images/appr-locked.jpg)

1. **Lock message.** Says who may decide. A signed-in person without permission sees *You are signed in as …* and *Only … can decide this one.*
2. **Comment.** You can type, but not send.
3. **Disabled buttons.** All three buttons are disabled.

<a id="fig-appr-changes"></a>

![Figure 42. Message after requesting changes](manual-images/appr-changes.jpg)

1. **Result message.** What happened. Approvals and rejections show similar messages.
2. **Dismiss message.** Hides the message (*Dismiss message*).

**What is signed.** Each vote is an ML-DSA-65 signature over the incident, the decision, the chosen plan and the fingerprint of the whole plan. Before any approval the server checks that the plan still matches the version signed by the agents. If not, it answers *The plan no longer matches the version the agents signed, so it cannot be approved.* You can check all signatures in [Section 6.6.1](#sec-audit).

The evidence cards 1 to 5 and the Qiskit card follow below the form. They are the same as in [Section 6.2](#sec-ops).

<a id="sec-work"></a>

### 6.3.4 Work tracker and decision history

<a id="fig-appr-work"></a>

![Figure 43. Work tracker, signed in as the Capacity Planning Engineer](manual-images/appr-work.jpg)

1. **Problem.** Incident and location. Opens the incident.
2. **Approved answer.** The chosen plan and its actions.
3. **Assigned to.** The engineer and job title.
4. **Status.** *Approved · assigned*, *In progress* or *Resolved*.
5. **Note.** Optional text, stored in the signed record.
6. **Start work.** **Start work**, then **Mark resolved**. Calls `POST /api/ops/incidents/{id}/work`.
7. **Locked row.** *Sign in as …* means that this work belongs to somebody else.

<a id="fig-appr-after"></a>

![Figure 44. After resolving, and the decision history](manual-images/appr-after.jpg)

1. **Signed update message.** Confirms that the update is signed.
2. **Done.** Finished work shows *Done*.
3. **Decision history.** The latest 30 human and policy events.
4. **By.** The person, *Policy* or *System*.
5. **Action.** What was done.
6. **Comment.** The comment or note.

Before any approval the tracker says *No approved work yet.* and the history *No decisions yet.* The history is part of the memory of the API. The signed copy is on the **Quantum security** page.

<a id="tab-18"></a>
**Table 18. Human approval: data and refresh**

| Data | API call | Refresh |
|---|---|---|
| Queue | `GET /api/ops/incidents` | 2.5 s |
| Selected incident | `GET /api/ops/incidents/{id}` | 3 s |
| Decided incidents | `GET /api/ops/incidents/{id}` for each | 2.5 s |
| Team list | `GET /api/ops/team` | 60 s |

<a id="sec-data"></a>

## 6.4 Location data

**Purpose:** look at the numbers behind the dashboard. **For:** everyone. **Sign-in:** not needed. **Address:** `#/data`. The page only reads data. The request for this manual called it *Tower data*. The code still calls a location a tower.

<a id="sec-data-csv"></a>

### 6.4.1 Location CSV files

<a id="fig-data-csv"></a>

![Figure 45. Location CSV files](manual-images/data-csv.jpg)

1. **View buttons.** **Location CSV files**, **15-minute capture files** and **Scenario files**.
2. **Location buttons.** Choose one of 8 locations. Calls `GET /api/towers/{id}/snapshot`.
3. **File facts.** File name, country, number of rows, rows with a problem, average delay and average speed.
4. **Problem filter.** **Show only rows with a problem** hides the others.
5. **Data kind.** Says that these are source rows.
6. **Row.** Position in the file, starting at 1.
7. **Demo time.** Demo schedule time in Indian time. It is not the time of measurement.
8. **KPI column.** One column for each of the 15 KPIs, with unit and learned limit.
9. **Value past its limit.** A red value with ▲ is past its learned limit.

<a id="fig-data-csv-right"></a>

![Figure 46. The same table, scrolled to the right](manual-images/data-csv-right.jpg)

1. **Problems column.** *none*, or the number and names of the problems.
2. **Problem count.** The colour shows medium or high.

<a id="fig-data-pager"></a>

![Figure 47. Page buttons (25 rows per page)](manual-images/data-pager.jpg)

1. **Previous.** Goes back. Disabled on the first page.
2. **Page number.** Current page and number of pages.
3. **Next.** Goes forward. Disabled on the last page.

A row counts as a problem when all its KPIs together are worse than 80% of past rows and at least one KPI is past its limit. The anomaly model judges these rows, not the AI. So a red value alone does not make a problem row.

<a id="sec-data-files"></a>

### 6.4.2 15-minute capture files

<a id="fig-data-files"></a>

![Figure 48. 15-minute capture files](manual-images/data-files.jpg)

1. **Capture files.** 100 files. Click one to open it. Calls `GET /api/ops/batches/{file}`.
2. **Processed.** *processed* marks files that the dashboard has already used.
3. **File and window.** File name and start of its window.
4. **Averages: what agents use.** One average per location. **These are the values the agents use.**
5. **Location filter.** **All locations** or one location, for the lower table.
6. **Every measurement.** All 120 rows, with the real time in *Measured*, and *Network*, *Carrier*, *Band* and *Phone*.

**Why single rows look different from the averages.** One phone can have a very weak signal while the average of 15 phones is normal. Congestion for one phone is exactly 1, 2 or 3, and a dropped connection is 0% or 100%, but averages lie between. The two tables also use different learned limits: one for averages and one for single measurements.

<a id="sec-data-scenarios"></a>

### 6.4.3 Scenario files

<a id="fig-data-scenarios"></a>

![Figure 49. Scenario files](manual-images/data-scenarios.jpg)

1. **Scenario buttons.** Four invented events: **Flood: Chennai and Mumbai down**, **Stadium event in Mumbai**, **Sea cable cut at Chennai** and **Interference in New York**.
2. **Story and file.** The story and the file name.
3. **Averages: what planners use.** The averages that the planners use.
4. **Site that is down.** *down* marks a site without power. Its signal is written as -140 dBm and most values as 0.
5. **All rows.** 64 rows: 8 rows of 15 minutes for each location.

Tables scroll sideways inside their frame. While data loads the page says *Loading location file…* or *Loading file…*

<a id="sec-planning"></a>

## 6.5 Network planning

**Purpose:** test events and compare plans. **For:** planners. **Sign-in:** not needed. **Address:** `#/planning`. Nothing is applied to a network, and no AI is used.

<a id="fig-planning"></a>

![Figure 50. Network planning: inputs, tools and outputs](manual-images/diagram-planning.svg)

1. **KPI values.** Download speed stands for traffic.
2. **Real distances** between the cities, times 1.3 for cable routes.
3. **Assumed layout** from `data/network_topology.json`.
4. **Your choices** on the page.
5. **Routing & congestion.** All 8 locations share the links.
6. **Tower placement.** All 8 cities are planned together.
7. **Spectrum allocation.** One city at a time.
8. **Quantum solver.** Runs only when you press the button. Available in all three tools.

<a id="fig-plan-intro"></a>

![Figure 51. Network planning introduction](manual-images/plan-intro.jpg)

1. **Honesty labels.** Three honest labels.
2. **Routing & congestion.** Finds paths to the core and shows overloaded links.
3. **Tower placement.** Finds where new or emergency sites help most.
4. **Spectrum allocation.** Gives each cell a part of the radio band.
5. **Related incident action.** The incident action that belongs to the tool. The two pages plan separately.

<a id="sec-plan-scenarios"></a>

### 6.5.1 Scenarios and results at a glance

<a id="fig-plan-flood"></a>

![Figure 52. Scenario cards and overview (Flood)](manual-images/plan-flood.jpg)

1. **Plan type label.** *Advisory demo plan · classical + simulated quantum · no AI*.
2. **Chosen scenario.** **Current network** or one of four events.
3. **Event picture.** An animated drawing of the event. It is not data.
4. **Story.** The story and its KPI file.
5. **What gets worse.** KPIs that change for the worse. The hollow dot is today, the filled dot is the event and the dashed line is the learned limit. Failed sites and cut cables are listed first.
6. **Busiest link.** The fullest link. Above 90% is congested. Lower is better.
7. **People covered (assumed).** Share of the assumed demand inside a site's reach. Higher is better.
8. **Traffic served.** Share of traffic that the cells of the main city can carry. Higher is better.
9. **Tool tabs.** **Routing & congestion**, **Tower placement** and **Spectrum allocation**. Clicking a result card opens the same tool.

Each result card compares *Today*, *Event, no plan* and *With the plan*. For the current network the bars are *Without a plan* and *With the plan*.

<a id="tab-19"></a>
**Table 19. Results of the five scenarios (measured for this manual)**

| Scenario | Busiest link | Congested links | Average delay to core | Coverage | Demand served in the main city |
|---|---|---|---|---|---|
| Current network | 111% → 83% | 1 → 0 | 119.5 → 55.2 ms | 73% → 81%, 4 new sites | Chennai 91% → 99% |
| Flood | 142% → 114% | 3 → 2 | 390.0 → 197.5 ms | 54% → 73%, 4 emergency cells | Kolkata 91% → 98% |
| Stadium | 154% → 88% | 1 → 0 | 282.2 → 56.6 ms | 73% → 80%, 4 new sites | Mumbai 84% → 92% |
| Sea cable cut | 140% → 112% | 2 → 2 | 266.0 → 169.7 ms | 73% → 81%, 4 new sites | Chennai 91% → 99% |
| Interference | 99% → 83% | 1 → 0 | 77.3 → 52.0 ms | 67% → 81%, 5 new sites | New York 80% → 86% |

<a id="fig-plan-sc-stadium"></a>

![Figure 53. Overview of the stadium event](manual-images/plan-sc-stadium.jpg)

1. **KPI changes.** Four Mumbai KPIs pass their limits.
2. **Results at a glance.** Better routing removes the congestion.

<a id="fig-plan-sc-fiber"></a>

![Figure 54. Overview of the sea cable cut](manual-images/plan-sc-fiber.jpg)

1. **KPI changes.** The cut cable and three slow Chennai KPIs.
2. **Results at a glance.** Coverage does not change, because no site is down.

<a id="fig-plan-sc-interference"></a>

![Figure 55. Overview of the interference event](manual-images/plan-sc-interference.jpg)

1. **KPI changes.** Weaker New York KPIs.
2. **Results at a glance.** The busiest link falls below today's value, because New York sends less traffic.

<a id="fig-plan-sc-current"></a>

![Figure 56. Overview of the current network](manual-images/plan-sc-current.jpg)

1. **KPI changes.** No event, so nothing gets worse.
2. **Results at a glance.** Two bars per card.

> **Two coverage numbers in the flood:** the overview says 73% for *Today*, and the tool says 71% for *All 8 sites working*. The failed sites have no signal reading in the flood file, so the tool gives them a standard reach.

<a id="sec-routing"></a>

### 6.5.2 Routing & congestion

<a id="fig-plan-routing"></a>

![Figure 57. Routing & congestion (Sea cable cut)](manual-images/plan-routing.jpg)

1. **Traffic level.** **Current**, **Busy hour ×1.3**, **Peak ×1.6** or **Event surge ×2**. Multiplies all traffic.
2. **Before / After.** **Before: shortest path** or **After: with the plan**. Changes the map only.
3. **Re-run routing.** Calculates again.
4. **Summary.** The result in one sentence.
5. **Three measures.** *Busiest link*, *Congested links (>90%)* and *Avg. delay to core*, before and after.
6. **Link map.** Locations, core and links. Dots move along the real paths of the plan. Click a location to follow only its traffic. A red cross marks a cut cable or a failed site.
7. **Map legend.** Green is below 70% full, orange 70–90% and red above 90%. Solid is land fibre, dashed is sea cable, thicker is more capacity.
8. **How full is each link.** *How full is each link?* The hollow dot is *shortest path only*, the filled dot is *with the plan*.

<a id="fig-plan-routing-table"></a>

![Figure 58. Traffic routes to the core](manual-images/plan-routing-table.jpg)

1. **Location.** Click a name to follow it on the map. The congestion value is below.
2. **Traffic.** Average download speed, used as traffic.
3. **Paths.** Share of the traffic on each path. *direct* means straight to the core.
4. **Delay to core.** Before and after. Includes waiting on busy links.

<a id="fig-plan-routing-advice"></a>

![Figure 59. Congestion control advice](manual-images/plan-routing-advice.jpg)

1. **Advice type and priority.** *reroute*, *capacity* or *shaping*. The colour shows high, medium or low priority.
2. **One advice.** What to do, with amounts. If nothing is needed it says *No action needed at this traffic level.*

A link can be more than 100% full. That means more traffic is offered than it can carry.

<a id="sec-placement"></a>

### 6.5.3 Tower placement

<a id="fig-plan-placement"></a>

![Figure 60. Tower placement (Flood)](manual-images/plan-placement.jpg)

1. **Failed sites.** **Disaster mode · failed sites**: tick sites that should be down. Sites that fail in the scenario are ticked and locked.
2. **Coverage target.** *80% (default)*, *Restore pre-failure level*, or 85, 90, 95 or 99%.
3. **Max new sites.** At most 2 to 16 new sites.
4. **Before / After.** **Before**, or **After: with the plan**.
5. **Summary.** The result, and if the target is met. It turns orange if not.
6. **Three measures.** Coverage with all sites, coverage before and after, and the number of new sites with their reach.
7. **Coverage map.** Each square is one city, 12 km wide. Green is covered demand, red is uncovered and darker is more people. Dashed circles are failed or new sites.
8. **Still uncovered.** Districts that stay uncovered, or *Every district is covered.*
9. **Coverage by location.** Signal, and coverage before and after. Green was covered before, blue is added by the plan.
10. **Emergency cells.** Each new site, where it is and how much demand it adds.

With failed sites the tool plans emergency cells, called *COW* (cell on wheels), with 3.5 km reach. Otherwise it plans *New macro sites* with 4.0 km reach.

<a id="sec-spectrum"></a>

### 6.5.4 Spectrum allocation

<a id="fig-plan-spectrum"></a>

![Figure 61. Spectrum allocation: who uses which part of the band (Interference)](manual-images/plan-spectrum.jpg)

1. **Location.** The city to plan. It starts with the main city of the scenario.
2. **Spectrum.** 100 MHz (n78), 60 MHz or 40 MHz.
3. **Sub-bands.** **Best (auto)** or 1 to 4 equal parts. *reuse-1* means that all cells use the whole band.
4. **Before / After.** **Before: all on the full band** or **After: with the plan**.
5. **Three measures.** *Worst cell capacity*, *Mean SINR* and *Total capacity*.
6. **Noisy part of the band.** Noise from the faulty equipment.
7. **Cell's channel.** The part of the band this cell uses, in MHz.
8. **Cell's speed.** The speed that the cell can carry.

<a id="fig-plan-spectrum-map"></a>

![Figure 62. Spectrum map and tables](manual-images/plan-spectrum-map.jpg)

1. **Cell map.** Wedges are macro sectors, dots are small cells. *Faulty equipment* marks the noise source.
2. **Channel legend.** One colour per channel.
3. **Plan comparison.** *Reuse-1*, *Reuse-3* and the optimised plan.
4. **Cells that change channel.** Cells that leave the full band, with quality and speed before and after.
5. **Sub-band trade-off.** What 1, 2, 3 or 4 sub-bands would give. The chosen row is highlighted.

If the chosen city's site is down, only its assumed neighbours and small cells are planned, and the page says so. The plan may lower total capacity a little to help the weakest cells. In the interference event the total goes from 4,776 to 4,688 Mbps, while the worst cell rises from 4 to 62 Mbps.

<a id="sec-quantum-panel"></a>

### 6.5.5 Quantum answer

<a id="fig-plan-quantum"></a>

![Figure 63. Quantum answer for tower placement (Flood)](manual-images/plan-quantum.jpg)

1. **Run quantum solver.** **Run quantum solver**, later **Run again**. Adds `quantum=true` to the same API call and takes a few seconds.
2. **The question.** What the quantum computer is asked, and how the question becomes qubits.
3. **Quantum answer.** The answer in plain words.
4. **Classical vs quantum.** *Classical vs quantum*. Green is the best real plan. The last column is the true best answer to the same question.
5. **Verdict.** A short judgement.

<a id="fig-plan-solvers"></a>

![Figure 64. How well each quantum method did](manual-images/plan-solvers.jpg)

1. **BF-DCQO result.** *Found the exact best* or how far short it is, the chance per run, circuit, gates, shots and time.
2. **Chance per iteration.** The chance after each round.
3. **QAOA baseline.** The older method. For more than 16 qubits it is skipped, and the card says why.

If there is nothing to decide, a note says so, for example *No new site is needed*. Changing any setting clears the quantum answer.

<a id="sec-security"></a>

## 6.6 Quantum security

**Purpose:** see and test how files and decisions are protected. **For:** security reviewers. **Sign-in:** not needed. **Address:** `#/security`.

<a id="fig-sec-intro"></a>

![Figure 65. Quantum security introduction](manual-images/sec-intro.jpg)

1. **Honesty labels.** *Tower link simulated locally* and *Quantum is simulated on a normal computer*.
2. **Tower signs.** Each tower signs its own samples.
3. **File is locked.** Two secrets make one key, and the file is encrypted.
4. **NOC opens & checks.** A changed or forged file is refused before any agent reads it.
5. **Agents & people act.** Plans and decisions are signed by whoever made them.
6. **Audit chain.** Every record links to the one before.

<a id="fig-link"></a>

![Figure 66. Tower-to-NOC: sign, encrypt, decrypt and verify](manual-images/diagram-link.svg)

1. **File** from `data/batches`.
2. **Sign.** The signature covers the file name, the tower and its rows, so rows cannot be moved to another file or tower.
3. **ML-KEM-768** gives a quantum-safe secret.
4. **X25519** gives a second secret.
5. **HKDF** needs both, so an attacker must break both.
6. **AES-256-GCM** hides the content and adds the seal.
7. **Envelope.** Everything a listener could see.
8. **Rebuild the key** with the NOC's two private keys.
9. **Open.** Any changed byte fails here.
10. **Verify** all signatures.
11. **Average.** The agents now receive the data.

> **What the protection does and does not cover.** The algorithms are real. The link is not: the server signs, seals and opens each file in its own memory, right after reading it from disk. A file changed on disk *before* that step would be signed as it is.

<a id="sec-audit"></a>

### 6.6.1 Signed audit trail

<a id="fig-sec-audit"></a>

![Figure 67. Signed audit trail](manual-images/sec-audit.jpg)

1. **Latest five records.** The newest five records, oldest first.
2. **Record hash.** The first characters of the record's hash, and *after* the hash before it.
3. **Verify all signatures.** Checks every signature, link and count. Calls `POST /api/security/audit/verify`.
4. **Tamper test.** Changes and deletes records in a **copy**. Calls `POST /api/security/audit/tamper-test`.
5. **Action.** What happened, for example *Plan signed* or *Approval vote*.
6. **By.** Who did it. *agents' key* means that the system key signed it.
7. **Details.** Plan, actions, comment and the start of the plan fingerprint.
8. **Signed by key.** Fingerprint of the public key.
9. **Signature.** Signature size: 3,309 bytes for ML-DSA-65.

<a id="fig-sec-verify"></a>

![Figure 68. Result of Verify all signatures](manual-images/sec-verify.jpg)

1. **All records are correct.** All records are signed correctly, the chain is unbroken and none are missing.

<a id="fig-sec-tamper"></a>

![Figure 69. Result of Tamper test (on a copy)](manual-images/sec-tamper.jpg)

1. **Problems found in the copy.** Three tests: a changed record, a deleted newest record, and records deleted with a stolen system key. Each was detected.

<a id="fig-audit"></a>

![Figure 70. How the audit chain is verified](manual-images/diagram-audit.svg)

1. **Records.** Each holds the hash of the one before.
2. **Signed record count** shows if records at the end are missing.
3. **Witness checkpoint.** A thief with the system key still cannot fake it.
4. **Order.** Numbers without a gap.
5. **Chain.** Each stored hash fits the record before.
6. **Signature.** The signer and the text fit.
7. **Record count.** Nothing is missing at the end.
8. **Checkpoint.** At least two witnesses agree.

A checkpoint is made after every processed file and after every finished analysis. Records added after the newest checkpoint are protected by the signed count only, until the next one.

<a id="sec-quorum"></a>

### 6.6.2 No single key can approve or rewrite history

<a id="fig-sec-group"></a>

![Figure 71. Approval group and witness checkpoints](manual-images/sec-group.jpg)

1. **Approval group.** *2 of 3 for high-severity incidents*. The list is signed by the root key (ML-DSA-87).
2. **Group member.** A member with the key fingerprint.
3. **Witness checkpoints.** How many witnesses exist and how many are needed.
4. **Witnesses.** *NOC*, *Regional* and *Security*, with *signed* or *missing*.

In this demo all keys are on one computer. In a real network each key would be on its own device.

<a id="sec-link"></a>

### 6.6.3 Encrypted tower link

<a id="fig-sec-link"></a>

![Figure 72. Encrypted tower link: transfer table](manual-images/sec-link.jpg)

1. **File.** Capture file.
2. **Received.** When it was processed.
3. **File size.** Size before protection.
4. **Encrypted size.** Size after protection.
5. **Extra bytes.** The difference: 27,694 bytes, mostly eight signatures of 3,309 bytes.
6. **Sign + encrypt.** Time on the tower side.
7. **Decrypt + check.** Time on the NOC side.
8. **Signed by.** *8 sites*. The last column, *Integrity*, says *intact* or *refused*.

The table keeps the newest 20 transfers. A refused file stops the processing with an error, so it does not normally appear here.

<a id="sec-risk"></a>

### 6.6.4 Quantum-risk check

<a id="fig-sec-risk"></a>

![Figure 73. Quantum-risk check of a 5G network](manual-images/sec-risk.jpg)

1. **Part of 5G.** Six parts of a 5G network, how they are protected today and the threat.
2. **Risk.** *high*, *medium* or *low*.
3. **In this demo.** A green tick shows where this demo already uses the replacement.

This table is fixed text in the page. It is general information, not a scan of a network. The page says that NIST plans to retire RSA and elliptic-curve methods by 2035.

<a id="tab-20"></a>
**Table 20. Quantum-risk check in short**

| Part of 5G | Threat | Risk | Replacement named on the page |
|---|---|---|---|
| Subscriber identity (SUCI) | Shor's algorithm | high | ML-KEM, hybrid with X25519 |
| Core network interfaces (SBA, N32 between operators) | Shor's algorithm, recorded sessions | high | Hybrid TLS X25519MLKEM768, later ML-DSA certificates |
| Backhaul and transport (IPsec / IKEv2) | Shor's algorithm, recorded traffic | high | IKEv2 with an extra ML-KEM exchange (RFC 9370) |
| Software, configuration and O&M signatures | Shor's algorithm, forged updates | medium | ML-DSA or SLH-DSA |
| Subscriber authentication (5G-AKA) | Grover's algorithm | low | 256-bit K |
| Radio encryption and integrity (NEA / NIA) | Grover's algorithm | low | 256-bit algorithms |

<a id="fig-sec-bench"></a>

![Figure 74. Today's methods and their replacements, measured on this computer](manual-images/sec-bench.jpg)

1. **Benchmark table.** Average of 50 runs. Times differ between computers. Sizes do not.

<a id="tab-21"></a>
**Table 21. Benchmark measured for this manual**

| Method | Quantum-safe | Public key | Sent each time | First step | Second step |
|---|---|---|---|---|---|
| X25519 | no | 32 B | 32 B | 0.026 ms | 0.082 ms |
| ML-KEM-768 | yes | 1,184 B | 1,088 B | 0.404 ms | 0.053 ms |
| Ed25519 | no | 32 B | 64 B | 0.064 ms | 0.158 ms |
| ML-DSA-65 | yes | 1,952 B | 3,309 B | 0.374 ms | 0.073 ms |

The benchmark runs once per API start, then the page shows the same result.

<a id="sec-keys"></a>

### 6.6.5 Signing keys

<a id="fig-sec-keys"></a>

![Figure 75. Signing keys (test keys made for this manual)](manual-images/sec-keys.jpg)

1. **Name.** Agents, 7 people, 8 locations, the root key and 3 witnesses. The last row is the NOC receiver.
2. **Algorithm.** ML-DSA-65, or ML-DSA-87 for the long-lived keys.
3. **Public key fingerprint.** A short check value of the public key.
4. **Key age.** Age in 15-minute windows. After 1,024 windows (about 10.7 days) it says *renew now*. The demo does not renew keys by itself.

Private keys never leave the server and are not in git. The dashboard shows only public information.

<a id="sec-lab"></a>

## 6.7 Attack lab

**Purpose:** try to break the protection and see what stops each attack. **For:** security reviewers and demos. **Sign-in:** not needed. **Address:** `#/lab`.

The request for this manual listed eight attacks. The current code has **nine**: *Steal an approver's key* was added.

<a id="fig-lab-hero"></a>

![Figure 76. Attack lab introduction](manual-images/lab-hero.jpg)

1. **Lab facts.** *9 attacks*, *real crypto checks* and *live data untouched*.
2. **Path of a report.** The path of a report: *Tower*, *Signs*, *Locks*, *Shields*, *PQC checks* and *NOC*.

<a id="fig-lab"></a>

![Figure 77. Attack lab checks and the attacks they stop](manual-images/diagram-lab.svg)

1. **Rate limit.** Used only in the DDoS test.
2. **Quick check.** Cheap, so junk costs almost nothing.
3. **Open the lock.** Fails if any byte changed or a part is missing.
4. **Check the signature.** Only a registered tower key fits.
5. **Check it is new.** Stops old, genuine reports.
6. **Guess the code** uses the real sign-in check with a throw-away role.
7. **Steal an approver's key** uses the real voting rules with keys made for the test.
8. **Rewrite history** works on a copy of the real audit trail.

**What stays untouched.** The lab never changes incidents, stored keys, approver codes or the real audit trail. It does use the towers' and NOC's stored demo keys to make genuine reports. Attacker keys live only in memory.

<a id="sec-walk"></a>

### 6.7.1 How a report is locked, step by step

<a id="fig-lab-walk"></a>

![Figure 78. Step 1: The values](manual-images/lab-walk.jpg)

1. **Tower.** Choose a location. A new report is locked at once.
2. **Lock a new report.** Makes a new report with fresh secrets.
3. **Play all steps.** **Play all steps** or **Pause**. Moves on every 3.2 seconds.
4. **Eight steps.** Click a step to open it.
5. **Progress.** How far you are.
6. **The 15 values.** The 15 values of the location's worst demo window.
7. **Back / Next.** Moves one step.

<a id="fig-lab-step2"></a>

![Figure 79. Step 2: Write the report](manual-images/lab-step2.jpg)

1. **Report as text.** Location, report number 42, the time and the values, as text. The number and time stop replays later.

<a id="fig-lab-step3"></a>

![Figure 80. Step 3: Fingerprint](manual-images/lab-step3.jpg)

1. **SHA3-256 fingerprint.** 64 characters made with SHA3-256.
2. **Changed bits.** Changing the signal by 0.1 changes about half of the 256 bits.

<a id="fig-lab-step4"></a>

![Figure 81. Step 4: Tower signs](manual-images/lab-step4.jpg)

1. **Tower's private key.** Only this tower has it.
2. **Signature.** 3,309 bytes. Everybody can check it with the public key.

<a id="fig-lab-step5"></a>

![Figure 82. Step 5: Two secrets, one key](manual-images/lab-step5.jpg)

1. **ML-KEM-768 secret.** The quantum-safe secret and its 1,088-byte capsule.
2. **X25519 secret.** The secret of today's method and its 32-byte public part.
3. **HKDF.** Mixes both secrets.
4. **AES-256 key.** The final key. It is never sent. Only the first bytes of each secret are shown.

<a id="fig-lab-step6"></a>

![Figure 83. Step 6: Encrypt](manual-images/lab-step6.jpg)

1. **Plain bytes.** Each value as readable bytes.
2. **Encrypted bytes.** The same bytes after AES-256-GCM.
3. **AES-GCM tag.** The seal of the whole report.

<a id="fig-lab-step7"></a>

![Figure 84. Step 7: The envelope](manual-images/lab-step7.jpg)

1. **Envelope map.** The parts of the message, drawn by size.
2. **Bytes per part.** Name and size of each part.
3. **What a spy sees.** The text before, and what a listener sees.

<a id="fig-lab-step8"></a>

![Figure 85. Step 8: NOC opens it](manual-images/lab-step8.jpg)

1. **Checks at the NOC.** Four real checks with their time.
2. **Result.** *Report accepted* or *Report refused.*
3. **Time per step.** Time of each step on this computer.

A report is about 4.8 kB in total, although its text is only about 330 bytes. The signature and the capsule take most of the space.

<a id="sec-anatomy"></a>

### 6.7.2 The attack picker and the parts every attack has

<a id="fig-lab-picker"></a>

![Figure 86. Choose one of nine attacks](manual-images/lab-picker.jpg)

1. **Selected attack.** The selected attack. Each has its own address, for example `#/lab/ddos`.
2. **Steal an approver's key.** The attack added after the older documents were written.

<a id="fig-lab-anatomy"></a>

![Figure 87. Explanation and strength card (DDoS flood)](manual-images/lab-anatomy.jpg)

1. **The story.** Why somebody would do it.
2. **The attack.** What the attacker does.
3. **The defence.** What stops it.
4. **Role of PQC.** What post-quantum cryptography adds.
5. **Strength scale.** Bits of security: 64 is weak, 128 strong today, 192 is NIST level 3.
6. **One shield.** One shield. Labels are *quantum-safe*, *broken by quantum* or *rule, always applied*.
7. **Honest weak point.** What the defence cannot do.

<a id="tab-22"></a>
**Table 22. The nine attacks, their controls and their results**

| Attack | You can choose | Attempts in the test | Result |
|---|---|---|---|
| DDoS flood | Bots 10–2,000, requests per bot 1–20 | The same flood with shields off, then on | Off: most reports are lost. On: all arrive |
| Change a value | Tower, KPI, new value | Change bytes, keep the signature, sign with own key | All three stopped, real report accepted |
| Replay | Tower | Send recorded report 41 again after report 42 | Refused: number already used |
| Fake tower | Tower | Claim a real tower, claim a new *Tower 99* | Both stopped at the signature |
| Harvest now, decrypt later | Tower | Open an old lock and a hybrid lock with the X25519 secret known | Old lock opens, hybrid stays locked |
| Downgrade | Tower | Use the old lock, cut out the ML-KEM part | Both refused, normal lock accepted |
| Guess the code | 6–40 guesses | Random codes, then the real person | Locked after 5 wrong codes |
| Steal an approver's key | Whose key | Five tricks with one stolen key | All five refused, two real people accepted |
| Rewrite history | nothing | Change, delete, delete with a stolen system key | All three detected |

A green *Control* attempt proves that a genuine report still works. **Show every check and its time** opens the details of an attempt.

<a id="tab-23"></a>
**Table 23. Honest weak points shown by the app**

| Attack | Weak point |
|---|---|
| DDoS flood | A flood bigger than the network link must be stopped by the internet provider |
| Change a value | A hacked tower can sign false values |
| Replay | The last report number is only in memory |
| Fake tower | In this demo all private keys are on one computer |
| Harvest now, decrypt later | ML-KEM is new, so X25519 is kept as insurance |
| Downgrade | Every tower must be updated before the old format can be switched off |
| Guess the code | Short codes are weak if the code file is stolen |
| Steal an approver's key | Two stolen keys are enough to approve |
| Rewrite history | Records after the newest checkpoint have weaker protection |

<a id="sec-lab-ddos"></a>

### 6.7.3 Attack 1: DDoS flood

<a id="fig-lab-ddos-off"></a>

![Figure 88. DDoS flood with shields off](manual-images/lab-ddos-off.jpg)

1. **Bots.** Number of attacking devices.
2. **Requests per bot.** Requests each device sends per second.
3. **Attack size.** The product of the two.
4. **Start DDoS attack.** Runs both floods on the server, then plays them. Calls `POST /api/lab/ddos`.
5. **Shields off / on / Replay.** **1. Shields off**, **2. Shields on** and **Replay**.
6. **Flood animation.** Red is an attack request, green a tower report and yellow a lost report. The picture shows samples and only 4 tower symbols, although all 8 locations send.
7. **Requests per tick.** Requests in each tenth of a second.
8. **Counters.** Live counters.
9. **Gateway log.** The gateway's log.
10. **Result and next step.** The result, with a button to switch the shields on.

<a id="fig-lab-ddos-on"></a>

![Figure 89. The same flood with shields on](manual-images/lab-ddos-on.jpg)

1. **Stopped by rate limit.** Too many requests from one address, or from all unknown addresses.
2. **Stopped by quick check.** Bytes that do not look like a report.
3. **Refused by PQC check.** Looks right, but the seal is wrong.
4. **Tower reports delivered.** All reports arrive.
5. **Shields off and on compared.** Both runs side by side. No fake file was believed in either run.

The flood lasts 10 virtual seconds and is calculated in about a second. No real network traffic is sent. The limits are 1 request per second for each unknown address, 40 per second for all unknown addresses and 2 per second for each tower. The gateway serves 250 requests per second. Results vary a little: two runs for this manual delivered 6% and 10% of reports with shields off, and 100% with shields on. Only one flood can run at a time.

<a id="sec-lab-tamper"></a>

### 6.7.4 Attack 2: Change a value

<a id="fig-lab-tamper"></a>

![Figure 90. Change a value: first two attempts](manual-images/lab-tamper.jpg)

1. **Tower.** Whose report is attacked.
2. **Value to change.** Any of the 15 KPIs. A normal value is suggested when you change the KPI.
3. **Attacker's value.** The real value and the value the attacker wants.
4. **Start attack.** Calls `POST /api/lab/tamper`.
5. **What the attacker wants.** What the location really reports, and what the attacker wants the NOC to see.
6. **Attempt 1.** One byte is changed on the way. The seal breaks.
7. **Path through the checks.** The path stops at the check that failed.
8. **Changed byte.** Which byte was changed.
9. **Attempt 2.** The value is changed but the old signature is kept. The fingerprint no longer fits.

<a id="fig-lab-tamper2"></a>

![Figure 91. Change a value: third attempt and control](manual-images/lab-tamper2.jpg)

1. **Attempt 3.** Signed with the attacker's own key, which is not registered.
2. **Every check and its time.** Every check, its method, result and time (opened).
3. **Control: real report.** The real report is accepted.
4. **Verdict.** The real value was kept.

If one changed value is not enough to hide all problems, the right box still shows a problem, as in this example.

<a id="sec-lab-replay"></a>

### 6.7.5 Attack 3: Replay

<a id="fig-lab-replay"></a>

![Figure 92. Replay](manual-images/lab-replay.jpg)

1. **Minute 0.** A healthy report is sent. The attacker records it.
2. **Minute 15.** The tower reports its real problem.
3. **Minute 21: replay.** The recorded report is sent again.
4. **Reason.** The signed number shows that it is old.
5. **Verdict.** Correct cryptography alone would not have stopped this.

A report must have a new number and be at most 5 minutes old.

<a id="sec-lab-fake"></a>

### 6.7.6 Attack 4: Fake tower

<a id="fig-lab-fake"></a>

![Figure 93. Fake tower](manual-images/lab-fake.jpg)

1. **Registered key.** The key registered for the real tower.
2. **Attacker's key.** The attacker's key.
3. **Claims a real tower.** The lock opens, but the signature does not fit.
4. **Claims a new tower.** An unknown name is refused.
5. **Verdict.** Anyone can lock a file for the NOC. Only the signature proves who sent it.

<a id="sec-lab-harvest"></a>

### 6.7.7 Attack 5: Harvest now, decrypt later

<a id="fig-lab-harvest"></a>

![Figure 94. Harvest now, decrypt later](manual-images/lab-harvest.jpg)

1. **Three moments.** Record today, break X25519 later, then try both files.
2. **Old lock opens.** With only X25519, all values are readable.
3. **Hybrid lock holds.** The ML-KEM secret is still missing. 2,000 random guesses fail.
4. **Verdict.** Data recorded today stays private.

No quantum attack is run. The lab simply gives the attacker the X25519 secret, which is what a large quantum computer could find.

<a id="sec-lab-downgrade"></a>

### 6.7.8 Attack 6: Downgrade

<a id="fig-lab-downgrade"></a>

![Figure 95. Downgrade](manual-images/lab-downgrade.jpg)

1. **Old lock.** Stopped by the quick check: only the hybrid format is accepted.
2. **ML-KEM part removed.** Without the capsule the key cannot be rebuilt.
3. **Control: hybrid lock.** Accepted.
4. **Verdict.** Both downgrade attempts fail.

<a id="sec-lab-brute"></a>

### 6.7.9 Attack 7: Guess the code

<a id="fig-lab-brute"></a>

![Figure 96. Guess the code](manual-images/lab-brute.jpg)

1. **Attacker's guesses.** How many codes to try.
2. **Wrong code.** Checked with the slow scrypt method, about 40 ms each.
3. **Role locked.** Refused without checking the code.
4. **The real person.** The right code also waits while the role is locked.
5. **The numbers.** 853 billion possible codes, 5 guesses per 60 seconds, and about 162,270 years to try half.
6. **Verdict.** The honest side effect: an attacker can lock out a real person for a minute.

<a id="sec-lab-steal"></a>

### 6.7.10 Attack 8: Steal an approver's key

<a id="fig-lab-steal"></a>

![Figure 97. Steal an approver's key](manual-images/lab-steal.jpg)

1. **Whose key is stolen?** **Meera**, **Arjun** or **Kavya**.
2. **Root key.** Signs the member list and the rule *2 of 3*.
3. **Approval group and attacker.** The stolen key is marked. The attacker's own key is not in the group.
4. **Old rule.** With one approver, the stolen key was enough.
5. **New rule.** With 2 of 3, it is not.
6. **Attempt 1.** One attempt with each vote and the reason for refusal.
7. **Vote meter.** Valid votes and votes needed.

<a id="fig-lab-steal-sim"></a>

![Figure 98. Verdict, and a simulated next step](manual-images/lab-steal-sim.jpg)

1. **Verdict.** The same rule protects real high-severity incidents in the dashboard.
2. **Simulation label.** *SIMULATION*: this part is not real cryptography.
3. **Shares combine.** Shares of one key would combine into one signature.
4. **Sizes compared.** Two signatures today are 6,618 bytes. One combined signature would be 3,309 bytes.

The five tricks are: use the stolen key alone, sign twice, add a vote from an unknown key, reuse a vote from another incident, and swap the plan after a real vote.

<a id="sec-lab-audit"></a>

### 6.7.11 Attack 9: Rewrite history

<a id="fig-lab-audit"></a>

![Figure 99. Rewrite history](manual-images/lab-audit.jpg)

1. **Change a record.** A changed record no longer fits its signature.
2. **Delete the newest record.** The signed count shows that one is missing.
3. **Stolen system key.** The signed count is fooled, but the witness checkpoint is not.
4. **Real trail untouched.** Only a copy was changed.

This attack needs at least one record. If there is none, it says *No records yet. Process a capture file first.*

<a id="sec-help"></a>

## 6.8 Key concepts and help

**Purpose:** short explanations. **For:** everyone. **Address:** `#/help`.

<a id="fig-help-index"></a>

![Figure 100. Key concepts](manual-images/help-index.jpg)

1. **Honesty labels.** The same honest labels as on other pages.
2. **Topic card.** Click a card to open the topic.

<a id="fig-help-topic"></a>

![Figure 101. A topic page: Quantum solution and scoring](manual-images/help-topic.jpg)

1. **All key concepts.** Back to the list.
2. **Back to Operations.** Back to **Operations**.
3. **Topic title.** The title.
4. **Short explanation.** The same text as in the tooltip.
5. **Formula.** Only this topic has a formula.
6. **Section.** One section with text or bullets.

<a id="tab-24"></a>
**Table 24. The five help topics**

| Topic | Address | Content | Opened from |
|---|---|---|---|
| How KPI issues are analyzed | `#/help/kpi-analysis` | Learning what is normal, the AI decides, unusualness score, cause analysis, recorded data and the live feed | Location health, Load network data, card 1, Location data |
| What the AI uses—and does not use | `#/help/ai-and-model` | API key and model, incident agents, where knowledge comes from, project chatbot | Card 2, AI solution |
| Quantum solution and scoring | `#/help/quantum-optimizer` | Formula, small example, how the quantum answer is checked | Cards 3 and 4, Quantum solution, Qiskit card, Shots |
| Post-quantum cryptography in this demo | `#/help/post-quantum-crypto` | Signed plans, file protection, important limitation, Attack lab | Quantum security |
| Network planning | `#/help/network-planning` | The three tools, data and limits | Network planning |

<a id="sec-assistant"></a>

## 6.9 Project assistant

**Purpose:** ask questions about the project. **Opened by:** the button **Ask about this project** on every page.

<a id="fig-chat-open"></a>

![Figure 102. Project assistant](manual-images/chat-open.jpg)

1. **Project assistant.** The title, with *Grounded in project files*.
2. **Close assistant.** Closes the drawer. **Escape** or a click outside also closes it.
3. **Context.** Always *Project knowledge*. The page does not send a selected location or row.
4. **Greeting.** What you can ask about.
5. **Try asking.** *Try asking*: five example questions. They disappear after the first question.
6. **Your question.** At most 1,500 characters. **Enter** sends, **Shift+Enter** starts a new line.
7. **Limits note.** A reminder that AI can make mistakes.
8. **Send question.** Sends the question. Calls `POST /api/chat`.

The five examples are: *Explain the use case*, *Where is AI used, and which model powers it?*, *How are incidents detected?*, *Is the telemetry live?* and *How do I run the project?*

<a id="fig-chat-question"></a>

![Figure 103. A question and its answer](manual-images/chat-question.jpg)

1. **Your question.** What you asked.
2. **The answer.** The answer. Labels such as [S1] point to the sources. List marks may appear as plain stars.

<a id="fig-chat-answer"></a>

![Figure 104. Sources of the answer](manual-images/chat-answer.jpg)

1. **Sources.** Click to open the list.
2. **One source.** Title and file paths of one source.

**How it finds facts.** The server compares the words of your question with 22 prepared facts and short summaries of the 8 location files. Words in a fact's keywords count 4, in its title 2 and in its text 1. It sends the best facts, normally up to six, to the AI. Broad questions such as *Explain the use case* use up to 20. It does not read the whole source code.

<a id="tab-25"></a>
**Table 25. Assistant states**

| State | What you see |
|---|---|
| Working | *Checking project knowledge…* |
| Greeting | A short welcome, without an AI call |
| No matching fact | It says that it could not find the detail and does not guess |
| AI unavailable | A notice, and an answer made of sentences from the facts |
| Error | A red message, for example a time-out |

> **Check important answers.** The prepared facts were corrected on 25 December 2026 to match the code. AI wording can still be wrong, so open the sources.

<a id="sec-narrow"></a>

## 6.10 Narrow screens

<a id="fig-mob-ops"></a>

![Figure 105. Operations on a phone (390 pixels wide)](manual-images/mob-ops.jpg)

1. **Open menu.** Opens the menu.
2. **Light / dark switch.** Light or dark.
3. **Play fast demo.** The same button as on a large screen.
4. **Live average tile.** Panels are stacked in one column.

<a id="fig-mob-menu"></a>

![Figure 106. The menu on a phone](manual-images/mob-menu.jpg)

1. **Close menu.** Closes the menu. In light mode its X is white on white, so the button is there but hard to see ([Appendix J](#sec-notes)). **Escape** also works.
2. **Sections.** The same sections as on a large screen.
3. **Theme, connection, sign-in.** Theme, connection and sign-in state.

<a id="fig-mob-data"></a>

![Figure 107. Location data on a phone](manual-images/mob-data.jpg)

1. **View buttons.** Buttons are stacked.
2. **Location buttons.** Buttons wrap to more lines.
3. **Table scrolls sideways.** Wide tables scroll sideways. The hint *Swipe the table sideways to see every column.* is shown below the table.

<a id="sec-ref"></a>

# 7 KPI and terminology reference

<a id="sec-kpis"></a>

## 7.1 The 15 KPIs in the current code

KPI means key performance indicator. The request for this manual listed eight radio KPIs with fixed thresholds. The current code uses **15 other KPIs and no hand-written thresholds**. [Section 7.2](#sec-oldkpis) explains the older names.

**Learned limit** means: in the older data, only the worst 10% of values went past this point. The limits below come from `data/kpi_model.json` and change if the model is trained again.

<a id="tab-26"></a>
**Table 26. The ten judged KPIs**

| Name on screen (key) | Unit | Meaning | Bad when | Normal average | Limit for a 15-phone average | Limit for one phone | Problem name |
|---|---|---|---|---|---|---|---|
| Signal strength (`Signal`) | dBm | How strong the signal is. Closer to 0 is stronger | low | -84.8 | below -89.5 | below -105 | Weak Signal |
| Download speed (`Download`) | Mbps | How fast data reaches the phone | low | 552 | below 465 | below 190 | Slow Download |
| Upload speed (`Upload`) | Mbps | How fast data leaves the phone | low | 84.9 | below 72.5 | below 33 | Slow Upload |
| Delay (`Latency`) | ms | Time for data to travel across the network | high | 10.5 | above 12.3 | above 18.1 | High Latency |
| Jitter (`Jitter`) | ms | How much the delay jumps around | high | 2.56 | above 3.03 | above 4.52 | High Jitter |
| Internet ping (`Ping`) | ms | Time to reach a server on the internet and come back | high | 55.0 | above 63.5 | above 91 | Slow Internet Ping |
| Congestion (`Congestion`) | of 3 | How busy the cell is: 1 low, 2 medium, 3 high | high | 2.00 | above 2.27 | above 3 (cannot happen) | Network Congestion |
| Dropped connections (`Dropped`) | % | Share of measurements that lost the connection | high | 50.2 | above 66.7 | above 100 (cannot happen) | Dropped Connections |
| Handovers (`Handovers`) | none | How often the phone switched cells | high | 2.01 | above 2.47 | above 4 | Too Many Handovers |
| Video quality (`Video`) | of 5 | Streaming quality from 1 (poor) to 5 (best) | low | 3.00 | below 2.53 | below 1 (cannot happen) | Poor Video Quality |

A normal dropped-connection average of 50% would be very poor in a real network. It is a property of the supplied data set.

<a id="tab-27"></a>
**Table 27. The five KPIs shown for information only**

| Name on screen (key) | Unit | Meaning | Normal average |
|---|---|---|---|
| Voice over 5G (`VoNR`) | % | Share of phones with 5G voice switched on | 50.1 |
| Phone temperature (`Temperature`) | °C | Temperature of the phone | 32.4 |
| Phone battery (`Battery`) | % | Battery level of the phone | 54.5 |
| Data used (`DataUsed`) | MB | Data used in the session | 254 |
| Connected time (`Duration`) | min | How long the phone was connected | 29.9 |

These five have no limit and never raise a problem. *Data used* also sets how much each city counts in tower placement.

<a id="tab-28"></a>
**Table 28. Where the KPIs appear**

| Place | KPIs shown |
|---|---|
| Live home, Location health, live telemetry | The ten judged KPIs |
| Live tiles | Download, delay, signal, dropped connections |
| Location data, Attack lab reports | All 15 |
| Incident cards | Only the bad, forecast or quoted KPIs |
| Routing | Download (as traffic), congestion |
| Tower placement | Signal (reach), data used (demand) |
| Spectrum allocation | Download, signal, congestion |

<a id="sec-oldkpis"></a>

## 7.2 The older eight KPIs

RSRP, RSRQ, SINR, Latency, PacketLoss, Throughput, CQI and Congestion were used by an earlier version with four towers. They remain in older documents and in unused `data/telecom_kpi*.csv` files.

<a id="tab-29"></a>
**Table 29. Older KPI names and their status today**

| Older KPI | Expansion | Status in the current code |
|---|---|---|
| RSRP | Reference Signal Received Power | Not used. The nearest KPI is *Signal strength*, but the code does not say that it is RSRP |
| RSRQ | Reference Signal Received Quality | Not used |
| SINR | Signal to Interference plus Noise Ratio | Not a KPI. Used as a calculated value in *Spectrum allocation* |
| Latency | none | Still used, shown as *Delay*. The old limit of 100 is gone |
| PacketLoss | Packet loss | Not used. *Dropped connections* is a different measurement |
| Throughput | none | Replaced by *Download speed* and *Upload speed* |
| CQI | Channel Quality Indicator | Not used |
| Congestion | none | Still used, but on a scale from 1 to 3. The old limit of 1 is gone |

The four radio expansions are standard mobile-network terms. They appear in `docs/Signal-Warriors-Knowledge-Base.md`, not in the current code.

<a id="sec-glossary"></a>

## 7.3 Glossary

<a id="sec-g-inc"></a>

### 7.3.1 Detection and incidents

<a id="tab-30"></a>
**Table 30. Terms: detection and incidents**

| Term | Meaning here |
|---|---|
| AI fallback | A rule-based result used when the AI cannot answer. Always labelled |
| Anomaly model | Statistics learned from older data that say how unusual a value is |
| Average, window average | Mean of the 15 measurements of one location |
| Batch, capture file | One CSV file with 120 measurements, played as 15 minutes |
| Breach, breached KPI | A KPI judged bad in a window |
| Confidence | How sure the analyzer is: low, medium or high |
| Deviation | How many spreads (standard deviations) a value is on its bad side |
| Evidence | KPI values used to explain a cause |
| Forecast | A calculated look one hour ahead. No AI |
| Healthy | No problem now, and none expected |
| Incident | A problem that is followed until it is resolved or rejected |
| Learned limit | The point that only the worst 10% of older values passed |
| Location, tower, site | One monitored place. The code says *tower* |
| Model (AI) | The language model of the chosen provider |
| Predicted incident | Healthy now, but likely to pass a limit soon |
| Recurrence, repeat | The same location is bad again while its incident is open |
| Sample, measurement | One row from one phone |
| Severity | high, medium, low (predicted) or healthy |
| Unusualness, risk score | Share of older windows that were less bad, 0 to 100. Not a failure chance |
| Window | One 15-minute period |
| Worst phone | The worst single value in the window |

<a id="sec-g-plan"></a>

### 7.3.2 Plans and optimisation

<a id="tab-31"></a>
**Table 31. Terms: plans and quantum**

| Term | Meaning here |
|---|---|
| Action, fix | One of eight allowed repairs |
| BF-DCQO | Bias-field digitized counterdiabatic quantum optimisation (2024). Gives the quantum answer |
| Baseline | An older or simpler method used for comparison |
| Bias field | A learned push of each qubit towards 0 or 1 |
| Circuit | The list of steps run on the qubits |
| Classical | Runs on a normal computer without a quantum method |
| Conflict | Two actions that must not run in the same maintenance window |
| Exact best | The true best answer, found by checking every possible answer |
| Fidelity | How equal two quantum states are. 1 means identical |
| Gap | How far an answer is from the exact best |
| Overlap | Two actions that help the same KPI do not add up fully |
| Owner | The engineer role that carries out an action |
| Plan | A set of actions, or no action |
| Plan score | Benefit minus cost, overlap, conflict and coordination. Higher is better |
| QAOA | Quantum Approximate Optimisation Algorithm (2014). The baseline |
| Qiskit | IBM's open quantum toolkit |
| QPU | Quantum processing unit, a real quantum chip |
| QUBO | Quadratic unconstrained binary optimisation: yes/no choices with pair effects |
| Qubit | Quantum bit. Here one qubit is one yes/no choice |
| Risk (of an action) | low, medium or high, fixed in the action list |
| Shot | One run and measurement of a circuit |
| Simulator | A normal program that calculates the ideal quantum result |
| Trotter step | A small time slice of the circuit |
| Two-qubit gate | A step that links two qubits. More of them mean more errors on real hardware |

<a id="sec-g-people"></a>

### 7.3.3 People and approval

<a id="tab-32"></a>
**Table 32. Terms: people and approval**

| Term | Meaning here |
|---|---|
| Advisory | A suggestion. Nothing is changed by the system |
| Approval | A signed decision to carry out one plan |
| Approver | The person allowed to decide |
| Approver code | A personal secret, 8 characters |
| Assignee | The engineer who gets the work |
| Auto-approved, Policy | Accepted by a fixed rule because the risk is low |
| Brief | The report written after the decision |
| NOC | Network operations centre |
| Quorum, 2-of-3 | Two different members of a group of three must sign |
| Request changes | Send the plan back with a comment |
| Resolved | The engineer says that the work is finished |
| Reviewer | The agent that checks the package before a person sees it |
| Work in progress | The engineer has started |

<a id="sec-g-sec"></a>

### 7.3.4 Security

<a id="tab-33"></a>
**Table 33. Terms: security**

| Term | Meaning here |
|---|---|
| AES-256-GCM | Advanced Encryption Standard with a 256-bit key in Galois/Counter Mode. Hides data and detects changes |
| Audit chain, audit trail | Signed records, each holding the hash of the one before |
| Capsule | The part of the envelope that carries the ML-KEM secret |
| DDoS | Distributed denial of service: a flood from many devices |
| Downgrade | Forcing an older, weaker method |
| Ed25519 | A signature method used today. Not quantum-safe |
| Envelope | The complete protected message |
| Fingerprint | A short hash that identifies a key or a report |
| FIPS | US Federal Information Processing Standard. 203 is ML-KEM, 204 is ML-DSA, 205 is SLH-DSA |
| Grover's algorithm | A quantum method that weakens secret-key ciphers a little |
| Harvest now, decrypt later | Record today, break in the future |
| Hash | A fixed-length check value of any data |
| HKDF | HMAC-based key derivation function. Turns secrets into one key |
| Hybrid | Two methods together. Safe while one of them holds |
| ML-DSA-65, ML-DSA-87 | Module-Lattice Digital Signature Algorithm. 87 is the stronger level |
| ML-KEM-768 | Module-Lattice Key Encapsulation Mechanism. Shares a secret safely |
| Nonce | A number used once |
| PQC | Post-quantum cryptography. Runs on normal computers |
| Private key, public key | The secret half that signs or opens, and the open half that checks or locks |
| Replay | Sending an old, genuine message again |
| Root key | The key that signs who is in the approval group |
| scrypt | A deliberately slow hash for codes |
| SHA3-256 | Secure Hash Algorithm 3 with 256 bits |
| Shor's algorithm | A quantum method that would break X25519, RSA and elliptic curves |
| Signature | Proof of who signed and that nothing changed |
| SLH-DSA | Stateless Hash-Based Digital Signature Algorithm. Named on the risk table, not used here |
| Tag, seal | 16 bytes that break if anything changed |
| Threshold signature | Several people make one signature. Only simulated here |
| Witness, checkpoint | Independent keys that sign how many records exist |
| X25519 | A key-exchange method used today. Not quantum-safe |

<a id="sec-g-radio"></a>

### 7.3.5 Planning and radio

<a id="tab-34"></a>
**Table 34. Terms: planning and radio**

| Term | Meaning here |
|---|---|
| Backhaul | The connection from a site to the core |
| Beamwidth, sector | The direction and width an antenna covers. A macro site has three sectors |
| Capacity | The most traffic a link or cell can carry |
| Core | The centre of the network, assumed in Singapore |
| COW | Cell on wheels: a mobile emergency cell |
| Coverage | Share of demand within reach of a site |
| Demand | How much people use the network, assumed per district |
| Fairness score | Rewards total speed without starving weak cells |
| Fiber, sea cable (subsea) | The two link types in the assumed layout. The older version had microwave links |
| Macro cell, small cell | A large site, and a small one for busy spots |
| MILP | Mixed-integer linear programme: an exact planning method |
| Mbps, MHz, dB, dBm, ms | Speed, width of band, ratio, power, time |
| n78 | A 5G band near 3.5 GHz. The tool uses 3400–3500 MHz |
| Queueing | Waiting time on a busy link |
| Reuse-1, reuse-3 | All cells share the whole band, or the band is split in three |
| SINR | Signal to interference plus noise ratio. Higher is better |
| Spectrum, sub-band | The radio band, and one equal part of it |
| Utilisation | Traffic divided by capacity |

<a id="sec-g-5g"></a>

### 7.3.6 5G terms on the risk table

<a id="tab-35"></a>
**Table 35. Terms: 5G and network security names**

| Term | Expansion |
|---|---|
| 3GPP | 3rd Generation Partnership Project, the mobile standards group |
| 5G-AKA | 5G Authentication and Key Agreement |
| ECIES | Elliptic Curve Integrated Encryption Scheme |
| ECDSA, RSA | Elliptic Curve Digital Signature Algorithm; Rivest–Shamir–Adleman |
| IPsec, IKEv2 | Internet Protocol Security; Internet Key Exchange version 2 |
| MILENAGE, TUAK | Two algorithm sets used by SIM authentication (names, not abbreviations) |
| N32, SBA | The interface between operators; Service-Based Architecture |
| NEA, NIA | Encryption and integrity algorithms for 5G radio |
| NIST | US National Institute of Standards and Technology |
| O&M | Operation and maintenance |
| SNOW 3G, ZUC | Two radio cipher names |
| SUCI, SUPI | Subscription Concealed Identifier; Subscription Permanent Identifier |
| TLS | Transport Layer Security |

These expansions are general standards knowledge. The code uses the short forms only.

<a id="sec-calc"></a>

# 8 Data, scenarios, rules and calculations

<a id="sec-files"></a>

## 8.1 Files

<a id="tab-36"></a>
**Table 36. Data files**

| File | Content | Used by |
|---|---|---|
| `data/locations/*.csv` | 8 files, 414 windows each, averages of 15 measurements | Location data, planners, live simulation, assistant |
| `data/batches/kpi_*.csv` | The last 100 windows with every measurement, 120 rows each | IngestAgent, Location data |
| `data/kpi_model.json` | Averages, spreads and limits learned from 2,512 older windows (37,680 measurements) | Detection, colours, live check |
| `data/scenarios/` | `scenarios.json` and 4 CSV files, 64 rows each | Network planning, Location data |
| `data/network_topology.json` | Core, 13 links, districts, neighbour sites, small cells | Planners |
| `data/team.json` | 7 fictional people | Approval, assignment |
| `data/keys/` | Private keys and code hashes. Not in git | Security |

**From workbook to file.** Each location's measurements are sorted by their real time and grouped by 15. No value is invented. The originals cover many months, so the 15-minute times starting on 3 December 2026 are a demo schedule. The real time stays in the *Measured* column. The model learned from the first 314 windows of each location, so the 100 demo files are new to it. To rebuild everything, run `python -m scripts.import_kpi_workbooks`. That replaces the location files, all capture files and the model.

<a id="sec-scenarios"></a>

## 8.2 Scenarios defined in the project

<a id="tab-37"></a>
**Table 37. The five scenarios**

| Id | Name on screen | Main city | What changes |
|---|---|---|---|
| `current` | Current network | Chennai | Nothing |
| `flood` | Flood: Chennai and Mumbai down | Kolkata | Two sites fail. Kolkata's traffic ×1.3, Delhi's ×1.15, with worse congestion and delay |
| `stadium` | Stadium event in Mumbai | Mumbai | Traffic ×2.2, a crowd 4.3 km west, small cells ×1.6 busier |
| `fiber_cut` | Sea cable cut at Chennai | Chennai | The link from Chennai to the core is gone. Higher delay, ping and jitter |
| `interference` | Interference in New York | New York | Noise on 3400–3433 MHz, weaker signal and download |

<a id="sec-detection-rules"></a>

## 8.3 Detection rules

1. **Deviation** = (value − average) ÷ spread, counted on the bad side only.
2. **Badness** of a window = sum of the squared deviations of the ten judged KPIs.
3. **Unusualness** = share of older windows with a lower badness, from 0 to 100.
4. **Model alone:** incident when unusualness is at least 80 and at least one KPI is past its limit. High from 95, otherwise medium.
5. **With AI:** the AI chooses healthy, medium or high. It may only name KPIs that are worse than average. If it names none, the model decides. If the model says high, the result stays high.
6. **Severity weight** of a bad KPI: 0.4 at one spread or less, rising to 1.0 at three spreads.

<a id="sec-forecast-rules"></a>

## 8.4 Forecast rules

For each KPI three small methods are fitted: damped Holt smoothing (follows a trend), AR(1) (returns to the average) and persistence (stays the same). The one with the smallest recent error is used. It needs 12 windows and looks 4 windows ahead. A warning appears when a KPI that is fine now has at least a 40% chance of passing its limit. Warnings are rare, because windows in this data set behave almost independently.

<a id="sec-actions"></a>

## 8.5 The eight allowed actions

<a id="tab-38"></a>
**Table 38. Action catalog**

| Action on screen (id) | Short name in the matrix | Helps (strength) | Cost | Risk | Done by |
|---|---|---|---|---|---|
| Adjust antenna tilt (`tilt`) | Antenna tilt | Signal 0.6, Dropped 0.4, Handovers 0.4 | 1.5 | medium | RF Optimisation Engineer |
| Reduce neighbour transmit power (`power`) | Neighbour power | Dropped 0.6, Download 0.4, Upload 0.4, Jitter 0.3 | 1.5 | medium | RF Optimisation Engineer |
| Move to a cleaner sub-band (`subband`) | Cleaner sub-band | Upload 0.7, Download 0.6, Jitter 0.3 | 2.5 | medium | RF Optimisation Engineer |
| Load-balance to neighbours (`loadbalance`) | Load-balance | Congestion 0.7, Handovers 0.6, Latency 0.3 | 1.5 | low | Capacity Planning Engineer |
| Reroute backhaul traffic (`reroute`) | Reroute backhaul | Latency 0.7, Ping 0.7, Jitter 0.5 | 1.5 | medium | Transport / Backhaul Engineer |
| Apply QoS traffic shaping (`qos`) | QoS shaping | Video 0.6, Jitter 0.5, Congestion 0.3, Latency 0.3 | 0.8 | low | NOC Engineer |
| Activate an extra carrier (`carrier`) | Extra carrier | Download 0.8, Congestion 0.6, Upload 0.4, Video 0.4 | 3.0 | medium | Capacity Planning Engineer |
| Activate standby small cell (`smallcell`) | Small cell | Signal 0.7, Congestion 0.5, Download 0.5, Dropped 0.4 | 4.0 | high | Field Operations Engineer |

QoS means quality of service, and RF means radio frequency. The AI cannot invent other actions: an unknown id makes its answer invalid.

<a id="sec-score"></a>

## 8.6 The plan score

```text
score = sum of (benefit - cost) for each chosen action
        - sum of (overlap + conflict + 0.6) for each pair of chosen actions

benefit  = 10 x sum over bad KPIs of (strength x severity weight)
overlap  =  5 x sum over bad KPIs of (smaller strength of the two x severity weight)
conflict =  6 for sub-band with extra carrier, 2 for tilt with small cell, otherwise 0
```

For a KPI that is only forecast, the weight is 0.3 × its chance.

**Example, INC-0005.** Congestion has weight 0.787 and jitter 0.727.

<a id="tab-39"></a>
**Table 39. Checking the score by hand**

| Part | Calculation | Value |
|---|---|---|
| Load-balance | 10 × (0.7 × 0.787) − 1.5 | 4.009 |
| QoS shaping | 10 × (0.3 × 0.787 + 0.5 × 0.727) − 0.8 | 5.196 |
| Pair penalty | 5 × (0.3 × 0.787) + 0.6 | 1.781 |
| **Score** | 4.009 + 5.196 − 1.781 | **7.42** |

*Share of best plan* = 100 × score ÷ best score. A KPI counts as covered when the strengths of the chosen actions add up to at least 0.5.

<a id="sec-compare-rules"></a>

## 8.7 How the plans are compared

- The higher score wins. A difference of 0.05 or less is a tie, and then the AI plan is recommended.
- The exact best plan comes from scoring all 256 combinations.
- Without AI, the "AI solution" is a greedy plan: it adds the action with the largest gain until nothing helps. It is labelled *Rule-based (AI unavailable)*.

<a id="sec-quantum-rules"></a>

## 8.8 How the quantum answer is found

BF-DCQO runs up to 12 rounds of 200 shots with 4 Trotter steps. The best 10% of each round set the bias fields of the next. It stops after 3 rounds without a better answer. QAOA uses 3 layers (2 for more than 10 qubits) and 1,000 shots. Every answer is graded against the exact best. The simulator allows at most 18 qubits.

*Shots for 99% sure* = ln(0.01) ÷ ln(1 − share of shots on the best plan), rounded up.

<a id="sec-plan-rules"></a>

## 8.9 Planning calculations

<a id="tab-40"></a>
**Table 40. Formulas used by the planners**

| Tool | Calculation |
|---|---|
| Link delay without traffic | Distance in km × 1.3 ÷ 200, in ms |
| Waiting time | 2 ms × u ÷ (1 − u), where u is utilisation. Above 95% it rises steeply but stays finite |
| Routing plan | Each location's traffic is sent in 20 parts. Each part takes the fastest path at that moment |
| Capacity advice | Links above 90% after the plan |
| Shaping advice | Locations whose congestion is past the learned limit, at most 30% of the traffic |
| Reach of a site | 4.0 km × 10^((signal − normal) ÷ 35) |
| Demand | Districts on a 1 km grid, weighted by *Data used* |
| Placement | Adds one site at a time until the target is met. Exact solver, greedy backup |
| Cell speed | Width × min(0.75 × log₂(1 + SINR), 5.5) |
| Spectrum plan | Best sum of log(speed), weighted by demand, for 1 to 4 sub-bands |

<a id="sec-provenance"></a>

## 8.10 Where each number comes from

<a id="tab-41"></a>
**Table 41. Origin of displayed values**

| Kind | Examples |
|---|---|
| Raw recorded data | Every measurement in the capture files |
| Calculated from recorded data | Averages, unusualness, forecasts, plan scores, routing and coverage |
| Simulated values | Live telemetry, live tiles, qubit results, DDoS traffic |
| Written by AI | Detection reason, likely cause, plan reason and steps, review notes, report title and summary, assistant answers |
| Fixed text or judgement | Risk table, strength cards, action costs, *Hardware needed*, *Explainability* |
| Measured on this computer | Seal and open times, benchmark, compute times |
| Assumed | Links, capacities, districts, small cells, demand |

<a id="sec-api"></a>

# 9 API and interaction map

FastAPI also offers interactive documentation at `http://127.0.0.1:8000/docs`. *Signed* means that the headers `X-Approver-Role` and `X-Approver-Code` are required.

<a id="sec-api-read"></a>

## 9.1 Read-only endpoints used by the dashboard

<a id="tab-42"></a>
**Table 42. Read-only endpoints**

| Method and path | Called by | Parameters | Fields shown |
|---|---|---|---|
| `GET /api/ops/status` | Shell, Live home, Operations | none | files, schedule, `next_run_at`, `towers`, `processed`, counts |
| `GET /api/ops/incidents` | Live home, Operations, Human approval | `status` (optional, not used by the page) | id, severity, status, flags, recommended, winner |
| `GET /api/ops/incidents/{id}` | Operations, Human approval | id | every agent result, decision, stages, log, brief |
| `GET /api/ops/events` | Live home, Operations | `limit` 1–300, default 40 | agent, status, summary, time |
| `GET /api/ops/agents` | Live home | none | name, role, `uses_llm` |
| `GET /api/ops/team` | Human approval | none | name, title |
| `GET /api/ops/batches` | Location data | none | file, processed |
| `GET /api/ops/batches/{file}` | Location data | file name from the list | averages, rows |
| `GET /api/towers` | Location data, Network planning | none | id, name, area |
| `GET /api/towers/{id}/snapshot` | Location data | id | records, problems, averages |
| `GET /api/kpis` | Whole page, once | none | limits and normal values |
| `GET /api/live` | Operations | `interval` 0.5–10 s | stream of simulated readings |
| `GET /api/network/scenarios` | Network planning, Location data | none | name, story, failed sites, cut links |
| `GET /api/network/scenarios/{id}` | Network planning, Location data | id | averages, rows |
| `GET /api/network/topology` | Routing map | `scenario` | core, towers, links |
| `GET /api/network/routing` | Overview, Routing | `scenario`, `traffic_scale` 0.1–3, `quantum` | links, routes, advice, quantum |
| `GET /api/network/placement` | Overview, Placement | `scenario`, `failed`, `target_coverage`, `max_new_sites`, `quantum` | cities, sites, grid, quantum |
| `GET /api/network/spectrum` | Overview, Spectrum | `scenario`, `location`, `total_bandwidth_mhz`, `subbands`, `quantum` | cells, plans, options, quantum |
| `GET /api/qiskit/status` | Qiskit card | none | version, hardware ready, shot choices |
| `GET /api/qiskit/incidents/{id}/runs` | Qiskit card | id | runs and results |
| `GET /api/security/audit` | Quantum security | `incident_id` (optional, not used by the page) | records |
| `GET /api/security/quorum` | Quantum security | none | group, witnesses, checkpoints |
| `GET /api/security/link` | Quantum security | none | transfers |
| `GET /api/security/keys` | Quantum security | none | fingerprints, sizes, age |
| `GET /api/security/benchmark` | Quantum security | none | sizes and times |
| `GET /api/lab/towers` | Attack lab | none | locations and their worst window |

<a id="sec-api-act"></a>

## 9.2 Endpoints that do something

<a id="tab-43"></a>
**Table 43. Endpoints that process, decide, test or ask**

| Method and path | Called by | Request | Signed | Effect |
|---|---|---|---|---|
| `POST /api/ops/batches/next` | Process next file | none | no | Processes one file, may open incidents, signs a checkpoint |
| `POST /api/ops/schedule` | Play, Pause, schedule choice, automatic start | `mode`: off, demo, real | no | Starts or stops the schedule |
| `POST /api/ops/reset` | Start over | none | any role | Clears incidents and runs, keeps the audit trail |
| `POST /api/ops/incidents/{id}/decision` | Decision form | `decision`, `solution`, `comment` | permitted role | Signs a vote or decision, may start a rework |
| `POST /api/ops/incidents/{id}/work` | Work tracker | `status`, `note` | assignee or Shift Manager | Signs a work update |
| `POST /api/security/login` | Sign in | `role`, `code` | code in the body | Checks the code. Wrong tries are counted |
| `POST /api/security/audit/verify` | Verify all signatures | none | no | Checks only |
| `POST /api/security/audit/tamper-test` | Tamper test, Rewrite history | none | no | Works on a copy |
| `POST /api/qiskit/incidents/{id}/runs` | Run | `target`, `shots` | only for `ibm` | Stores a run in memory. Hardware runs use IBM time |
| `POST /api/chat` | Project assistant | `question`, `history`, `tower_id`, `selected_row` | no | May make one AI call |
| `POST /api/lab/encrypt` | Walkthrough | `tower_id` | no | Test only |
| `POST /api/lab/ddos` | DDoS flood | `bots`, `rate_per_bot` | no | Test only, one at a time |
| `POST /api/lab/tamper` | Change a value | `tower_id`, `parameter`, `value` | no | Test only |
| `POST /api/lab/replay` | Replay | `tower_id` | no | Test only |
| `POST /api/lab/impersonate` | Fake tower | `tower_id` | no | Test only |
| `POST /api/lab/harvest` | Harvest now | `tower_id` | no | Test only |
| `POST /api/lab/downgrade` | Downgrade | `tower_id` | no | Test only |
| `POST /api/lab/brute-force` | Guess the code | `guesses` | no | Test only, throw-away role |
| `POST /api/lab/steal-key` | Steal a key | `stolen` | no | Test only, throw-away keys |

<a id="sec-api-unused"></a>

## 9.3 Endpoints the dashboard does not use

- `GET /api/ops/actions` returns the action catalog.
- `GET /api/towers/{id}/forecast` forecasts after the end of a location file.
- The approver code protects decisions, but **processing files and changing the schedule need no sign-in**.

<a id="sec-safety"></a>

# 10 Roles, safety, security and limitations

<a id="sec-roles"></a>

## 10.1 Roles

<a id="tab-44"></a>
**Table 44. The demo team (fictional names from the team file)**

| Role id | Name | Title | Works on or approves |
|---|---|---|---|
| `noc_shift_manager` | Meera Iyer | NOC Shift Manager | May act on every incident. One vote in the group |
| `duty_engineer` | Arjun Nair | Duty Network Engineer | Medium and low severity. One vote in the group |
| `rf_engineer` | Kavya Rao | RF Optimisation Engineer | Tilt, power, sub-band. One vote in the group |
| `transport_engineer` | Rahul Menon | Transport / Backhaul Engineer | Rerouting |
| `capacity_engineer` | Sneha Pillai | Capacity Planning Engineer | Load balancing, extra carrier |
| `noc_engineer` | Vikram Das | NOC Engineer | QoS shaping, monitoring |
| `field_engineer` | Imran Khan | Field Operations Engineer | Small cells |

[Section 6.3.2](#sec-permissions) lists who may do what. The Shift Manager may act on every incident, but for a high-severity approval still counts as only one of two votes.

<a id="sec-saferules"></a>

## 10.2 Safety rules in the code

- A plan can be approved only while the incident is waiting, and only if it matches the signed version.
- *Request changes* needs a comment.
- AI answers must have the right form. Wrong values, unknown actions or missing fields lead to the labelled fallback.
- AI calls are limited: two at a time, with a time limit of 45 seconds for detection and 90 seconds for the other agents.
- Capture files are chosen from a fixed folder, so a request cannot read other files.
- A capture file with a wrong signature, a changed byte, an unknown location or a missing column is refused.
- AI keys, private keys and codes are not included in API answers. IBM error texts are cleaned of the token.

<a id="sec-persist"></a>

## 10.3 What is kept, and for how long

<a id="tab-45"></a>
**Table 45. Persistence**

| Information | Kept where | Lost when |
|---|---|---|
| Incidents, decisions, reports, schedule, activity | Server memory | API restart or *Start over* |
| Signed audit trail and checkpoints | Server memory | API restart. *Start over* keeps it |
| Qiskit runs | Server memory | API restart or *Start over* |
| Lock after wrong codes | Server memory | 60 seconds, a correct code, or API restart |
| Keys and code hashes | `data/keys/` on disk | Only if the files are deleted |
| Signed-in person | Browser tab | *Sign out*, closing the tab, or a refused code |
| Theme | Browser | Browser data is cleared |
| Assistant conversation | The open page | Page reload |

> **Important:** the audit trail shows if records were changed while the API runs. It is not saved to disk, so it is not yet a permanent archive.

<a id="sec-limits"></a>

## 10.4 Limits to keep in mind

- The API has no sign-in for reading, processing, scheduling or testing. It listens only on this computer (`127.0.0.1`). Do not open it to a network as it is.
- All private keys are on one computer. This proves the method, not a safe key storage.
- The capture file is signed by the server itself, just after it is read from disk.
- The code of a signed-in person stays readable in the browser tab until sign-out.
- A code lock can also keep the real person out for a minute.
- AI text can be wrong, even when all checks pass.
- Quantum results are ideal. Earlier project notes report that real IBM chips gave results close to random for this circuit. That was not repeated for this manual.

<a id="sec-trouble"></a>

# 11 Troubleshooting and operational reference

<a id="sec-t-api"></a>

## 11.1 Is the API running?

The bottom of the menu shows *API connected* when it is. If not:

<a id="fig-state-down"></a>

![Figure 108. The page when the API cannot be reached](manual-images/state-down.jpg)

1. **Error banner.** The banner names the error and the start command. It disappears by itself when the API is back.
2. **API unavailable.** *API unavailable*.

You can also open `http://127.0.0.1:8000/docs`. Start the API with `python run.py` and the dashboard with `npm run dev` in the `frontend` folder.

<a id="sec-t-common"></a>

## 11.2 Common problems

<a id="tab-46"></a>
**Table 46. Problems and what to do**

| What you see | Likely cause | What to do | Needs |
|---|---|---|---|
| Cannot reach the API. | The API is stopped or restarting | Start it, then wait a few seconds | Terminal |
| Incidents disappeared | The API restarted. This also happens when a Python file is edited | Process files again | Nothing |
| Files start by themselves | Automatic Fast demo on first opening | Press **Pause** | Nothing |
| Rule-based badges, *HTTP 429* | Rate limit or free quota of the AI provider | Wait, or use **Manual** | Nothing |
| *GROQ_API_KEY is not configured* or *ANTHROPIC_API_KEY is not configured* | No key in `.env` | Add one key and restart the API | Configuration |
| *HTTP 401*, *402* or *403* from the provider | Key refused, no credit, or model not allowed | Check the key, credit and model name | Configuration |
| *HTTP 404* from the provider | Model name not found | Run `python -m config.list_models` | Configuration |
| Analysis takes very long | Free AI plans make requests wait | Wait. The schedule waits too | Nothing |
| Sign in with your approver code first. | Not signed in | Sign in on **Human approval** | Sign-in |
| Too many wrong codes. | Role locked | Wait 60 seconds | Sign-in |
| Only … may decide on INC-… | Your role may not do this | Ask the named person | Sign-in |
| … has already signed. | One person cannot vote twice | Another group member must sign | Sign-in |
| This incident is not waiting for approval. | It was decided in the meantime | Open it again | Nothing |
| Write what should change in the comment. | Empty comment with **Request changes** | Add a comment | Nothing |
| All capture files have been processed. | All 100 files are used | **Start over**. This clears all incidents | Sign-in |
| *is refused* or *failed its integrity check* | A capture file is damaged or wrongly built | Restore the file | Files |
| *Next file in* stays at 0 s | A scheduled file failed. The schedule does not show this error | Press **Pause**, then **Process next file** to see the message | Nothing |
| Another flood test is still running. | Two DDoS tests at once | Wait a moment | Nothing |
| Qiskit could not load | Qiskit is not installed or is blocked by Windows | Continue without it. The quantum answer does not need Qiskit | Configuration |
| No records yet. | Nothing was processed | Process a file | Nothing |

<a id="sec-t-safe"></a>

## 11.3 What is safe to repeat

Reading pages, verifying signatures, tamper tests, all Attack lab tests, planning tools, the quantum solver and Qiskit simulator runs can be repeated freely. Processing a file moves to the next file. A hardware run uses IBM time. *Start over* and an API restart clear incidents.

> **Do not delete `data/keys/` to fix a problem.** New keys and new codes would be made, and everyone would need a new code.

<a id="sec-t-dev"></a>

## 11.4 Before you change code

Stop the schedule first, because every saved Python file restarts the API. To run the tests, use `python -m unittest` with the test modules in `agents/` and `api/`, and `npm run build` in `frontend`.

<a id="sec-app"></a>

# 12 Appendices

<a id="sec-app-labels"></a>

## Appendix A. Label and control inventory

This table was made by parsing the frontend source code, not from memory. It lists the fixed labels, headings, buttons, choices, column names, spoken names and tooltips of each page. A dot (…) stands for a value that changes. Longer sentences and joining words are left out.

If the last column has a section number only, the label is explained there. Text that comes from the AI or from data is not listed, because it changes. [Section 8.10](#sec-provenance) says where it comes from.

<a id="tab-47"></a>
**Table 47. Labels: Shell**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| API connected | Label | [Section 5.1](#sec-frame) |
| API unavailable | Label | [Section 5.1](#sec-frame) |
| Attack lab | Label | [Section 6.7](#sec-lab) |
| Cannot reach the API. | Label | [Section 11.2](#sec-t-common) |
| Close menu | Spoken name | [Section 5.4](#sec-shell-other) |
| Connecting to the API… | Label | [Section 5.1](#sec-frame) |
| Dark mode | Spoken name | [Section 5.1](#sec-frame) |
| Human approval | Label | [Section 6.3](#sec-approvals) |
| HybridQuantumAI 5G/6G KPI prediction & routing | Link | Subtitle of the brand link. |
| HybridQuantumAI_5g6g_KPI_Prediction_routing | Tooltip | [Section 1.1](#sec-what) |
| Key concepts | Label | [Section 6.8](#sec-help) |
| Light mode | Button | [Section 5.1](#sec-frame) |
| Live home | Label | [Section 6.1](#sec-home) |
| Location data | Label | [Section 6.4](#sec-data) |
| Network planning | Label | [Section 6.5](#sec-planning) |
| Not signed in | Label | [Section 5.1](#sec-frame) |
| Open menu. Current section: … | Button | Spoken name of the phone menu button. |
| Operations | Label | [Section 6.2](#sec-ops) |
| python run.py | Label | [Section 3.2](#sec-api-start) |
| Quantum security | Label | [Section 6.6](#sec-security) |
| Sections | Spoken name | [Section 5.2](#sec-routes) |
| Sign in to approve | Link | Link to the approval page. |
| Signal Warriors | Link | [Section 5.2](#sec-routes) |
| Signed in as | Label | [Section 5.1](#sec-frame) |
| Skip to content | Link | [Section 5.4](#sec-shell-other) |
| Switch to dark mode | Button | Tooltip of the theme switch. |
| Switch to light mode | Button | Tooltip of the theme switch. |
| … waiting for approval | Link | [Section 4.4](#sec-states) |
| waiting for approval | Link | [Section 4.4](#sec-states) |

<a id="tab-48"></a>
**Table 48. Labels: All pages**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| 1 file = 15-minute window | Label | [Section 5.4](#sec-shell-other) |
| Advisory only · no real equipment changed | Label | [Section 5.4](#sec-shell-other) |
| Demo CSV data · 8 locations | Label | [Section 5.4](#sec-shell-other) |
| Quantum is simulated on a normal computer | Label | [Section 5.4](#sec-shell-other) |
| Runs on a copy · live data untouched | Label | Prepared label. No page uses it at present. |
| Swipe the table sideways to see every column. | Label | [Section 6.10](#sec-narrow) |
| Tower link simulated locally | Label | [Section 5.4](#sec-shell-other) |

<a id="tab-49"></a>
**Table 49. Labels: Live home**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| % likely | Label | [Section 6.1](#sec-home) |
| /100 unusual | Label | [Section 6.1](#sec-home) |
| 8 locations · 4 countries | Label | [Section 6.1](#sec-home) |
| agents read every file | Heading | [Section 6.1](#sec-home) |
| AI | Label | [Section 6.1](#sec-home) |
| AI & Quantum | Label | [Section 6.1](#sec-home) |
| AI vs Quantum | Link | [Section 6.1](#sec-home) |
| AI vs Quantum answers waiting for a person | Label | Text on the Human approval card. |
| AI wins | Label | [Section 6.1](#sec-home) |
| Anomaly model | Label | [Section 6.1](#sec-home) |
| Attack lab | Label | [Section 6.7](#sec-lab) |
| Berlin | Label | One of the 8 locations. |
| Calc | Label | [Section 6.1](#sec-home) |
| Checked | Measure | [Section 6.1](#sec-home) |
| Chennai | Label | [Section 6.4.1](#sec-data-csv) |
| Congestion | Label | [Section 6.1](#sec-home) |
| Coverage | Label | [Section 6.1](#sec-home) |
| Delay | Label | [Section 6.1](#sec-home) |
| Delhi | Label | [Section 6.4.1](#sec-data-csv) |
| Download | Label | [Section 6.1](#sec-home) |
| Drag to turn | Label | Hint for the 3D tower. |
| Dropped | Label | [Section 6.1](#sec-home) |
| Every file travels sealed | Heading | Heading of the lock panel. |
| Every KPI, file by file | Label | Text on the Location data card. |
| Every location | Heading | [Section 5.2](#sec-routes) |
| Explore | Label | Small heading above the section cards. |
| File | Label | [Section 6.1](#sec-home) |
| Files processed | Label | [Section 6.1](#sec-home) |
| Handovers | Label | [Section 6.1](#sec-home) |
| Healthy | Label | [Section 6.1](#sec-home) |
| Human approval | Label | [Section 6.3](#sec-approvals) |
| Incident… | Label | [Section 6.1](#sec-home) |
| Jitter | Label | [Section 6.1](#sec-home) |
| Jump to a tower | Spoken name | Spoken name of the location strip. |
| Key concepts | Label | [Section 6.8](#sec-help) |
| Kolkata | Label | [Section 6.4.1](#sec-data-csv) |
| KPI file | Label | [Section 6.1](#sec-home) |
| Last file sealed in | Label | [Section 6.1](#sec-home) |
| Latency | Label | [Section 7.1](#sec-kpis) |
| Latest agent work | Spoken name | [Section 6.1](#sec-home) |
| Live 3D | Label | [Section 6.1](#sec-home) |
| … live data | Label | [Section 6.1](#sec-home) |
| live in 3D | Heading | [Section 5.2](#sec-routes) |
| Live telemetry and the AI check of every location | Label | Text on the Operations card. |
| Location data | Label | [Section 6.4](#sec-data) |
| Locations with an issue | Label | [Section 6.1](#sec-home) |
| Lock | Measure | [Section 6.1](#sec-home) |
| ML-DSA-65 | Label | [Section 7.3.4](#sec-g-sec) |
| ML-KEM and ML-DSA locks, explained | Label | Text on the Quantum security card. |
| ML-KEM-768 + X25519, AES-256-GCM | Label | [Section 6.1](#sec-home) |
| … ms / … ms | Label | [Section 6.1](#sec-home) |
| Mumbai | Label | [Section 6.4.1](#sec-data-csv) |
| Network planning | Label | [Section 6.5](#sec-planning) |
| New York | Label | [Section 6.4.1](#sec-data-csv) |
| Next | Label | [Section 6.1](#sec-home) |
| Nine attacks, and how each is stopped | Label | Text on the Attack lab card. |
| No problem in this window. | Label | [Section 6.1](#sec-home) |
| … of … files processed | Label | [Section 6.1](#sec-home) |
| Open … | Link | [Section 6.1](#sec-home) |
| Open a section | Heading | [Section 6.1](#sec-home) |
| Operations | Label | [Section 6.2](#sec-ops) |
| Pause motion | Button | [Section 6.1](#sec-home) |
| Ping | Label | [Section 6.1](#sec-home) |
| Plain-English guide to every idea | Label | Text on the Key concepts card. |
| Play motion | Button | [Section 6.1](#sec-home) |
| Post-quantum lock | Label | [Section 6.1](#sec-home) |
| Quantum security | Label | [Section 6.6](#sec-security) |
| Quantum wins | Label | [Section 6.1](#sec-home) |
| Routing, new sites and spectrum | Label | Text on the Network planning card. |
| Same problem, a second answer | Heading | Heading of the quantum panel. |
| San Francisco | Label | [Section 6.4.1](#sec-data-csv) |
| Seal / open | Measure | [Section 6.1](#sec-home) |
| Sealed | Label | [Section 6.1](#sec-home) |
| See | Link | [Section 6.1](#sec-home) |
| Signal | Label | [Section 6.1](#sec-home) |
| Signature | Measure | [Section 6.1](#sec-home) |
| Signature failed | Label | [Section 6.1](#sec-home) |
| Signature valid | Label | [Section 6.1](#sec-home) |
| sites signed | Label | How many locations signed the file. |
| Speed | Label | [Section 6.1](#sec-home) |
| The AI | Label | [Section 6.1](#sec-home) |
| The quantum | Label | [Section 6.1](#sec-home) |
| Ties | Label | [Section 6.1](#sec-home) |
| Tokyo | Label | [Section 6.4.1](#sec-data-csv) |
| Two minds, one network | Heading | [Section 6.1](#sec-home) |
| Upload | Label | [Section 6.1](#sec-home) |
| Video | Label | [Section 6.1](#sec-home) |
| Waiting | Label | [Section 6.1](#sec-home) |
| Waiting for approval | Label | [Section 6.1](#sec-home) |
| Waiting for the next file… | Label | [Section 6.1](#sec-home) |

<a id="tab-50"></a>
**Table 50. Labels: Operations**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| …% of demo files processed | Label | Spoken value of the small bar. |
| A little unusual | Label | Orange sign: past the limit, not judged a problem. |
| Agent | Column | [Section 6.2.4](#sec-ops-feed) |
| Agent activity log | Spoken name | [Section 6.2.16](#sec-ops-log) |
| Agent activity log (latest 25) | Opens details | Opens the log. |
| … agent · … | Label | [Section 6.2.4](#sec-ops-feed) |
| AI plan | Button | [Section 6.2.6](#sec-ops-list) |
| Alarms & events | Heading | [Section 6.2.4](#sec-ops-feed) |
| All files played | Heading | [Section 6.2.1](#sec-ops-header) |
| All files processed | Label | [Section 6.2.15](#sec-ops-controls) |
| At risk | Label | [Section 6.2.3](#sec-ops-glance) |
| Automatic processing | Field group | Heading of the schedule choice. |
| Average delay | Label | [Section 6.2.1](#sec-ops-header) |
| Average download | Label | [Section 6.2.1](#sec-ops-header) |
| Average signal | Label | [Section 6.2.1](#sec-ops-header) |
| Check failed | Label | [Section 6.2.3](#sec-ops-glance) |
| Choose a KPI to chart | Spoken name | Spoken name of the KPI buttons. |
| Choose a location | Spoken name | [Section 6.7.1](#sec-walk) |
| Connecting to the API… | Label | [Section 5.1](#sec-frame) |
| Controls | Heading | [Section 6.2.11](#sec-qiskit) |
| Download | Label | [Section 6.2.1](#sec-ops-header) |
| Dropped | Label | [Section 6.2.1](#sec-ops-header) |
| Dropped connections | Label | [Section 6.2.1](#sec-ops-header) |
| Every | Field | [Section 6.2.2](#sec-ops-live) |
| Fast demo | Label | [Section 6.2.1](#sec-ops-header) |
| Files | Label | [Section 6.2](#sec-ops) |
| Fine | Spoken name | [Section 8.4](#sec-forecast-rules) |
| For | Column | [Section 6.2](#sec-ops) |
| Healthy | Label | [Section 6.2.3](#sec-ops-glance) |
| How unusual this window is compared with past windows | Tooltip | Tooltip of Unusual. |
| Incidents | Heading | [Section 6.2](#sec-ops) |
| Incidents (…) | Heading | [Section 6.2](#sec-ops) |
| Incidents and agent activity, newest first | Label | Subtitle of Alarms & events. |
| Issue | Label | [Section 6.2.1](#sec-ops-header) |
| Judged bad | Label | [Section 6.2.5](#sec-ops-cards) |
| Last file | Label | [Section 6.2.3](#sec-ops-glance) |
| Latency | Label | [Section 7.1](#sec-kpis) |
| learned limit | Label | [Section 6.2.2](#sec-ops-live) |
| Live averages over all locations (simulated) | Spoken name | Spoken name of the tiles. |
| Live telemetry | Spoken name | [Section 6.2.2](#sec-ops-live) |
| Load network data | Heading | [Section 6.2.15](#sec-ops-controls) |
| Loading incident… | Label | [Section 6.2.6](#sec-ops-list) |
| Location data | Link | [Section 6.4](#sec-data) |
| Location health · latest 15-minute window | Heading | Title of the location cards. |
| Locations at a glance | Heading | [Section 6.2.3](#sec-ops-glance) |
| Locations with an issue | Label | [Section 6.2.1](#sec-ops-header) |
| locations → NOC · simulated on this computer | Label | Subtitle of the link diagram. |
| Manual | Label | [Section 6.2.11](#sec-qiskit) |
| May get worse | Label | [Section 6.2.5](#sec-ops-cards) |
| … ms | Label | [Section 7.1](#sec-kpis) |
| Network operations centre | Label | [Section 7.3.3](#sec-g-people) |
| New incidents: …. | Label | [Section 6.2.15](#sec-ops-controls) |
| Next file | Label | [Section 6.2.1](#sec-ops-header) |
| Next file in | Label | [Section 6.2.1](#sec-ops-header) |
| Next-hour forecast | Label | [Section 6.2.5](#sec-ops-cards) |
| No agent activity yet. | Label | The log is empty. |
| No data | Label | [Section 6.2.3](#sec-ops-glance) |
| No data yet | Label | [Section 6.2.5](#sec-ops-cards) |
| No incidents yet. Process a file first. | Label | The list is empty. |
| No new incidents. | Label | The last file opened none. |
| NOC | Label | [Section 6.2.3](#sec-ops-glance) |
| Normal | Label | [Section 6.2.1](#sec-ops-header) |
| Normal in all locations | Label | [Section 6.2.1](#sec-ops-header) |
| Nothing happens until you press “Process next file”. | Label | Explains Manual. |
| Nothing yet. Events appear as files are processed. | Label | [Section 6.2.4](#sec-ops-feed) |
| Open | Button | [Section 6.2.1](#sec-ops-header) |
| Operations | Heading | [Section 6.2](#sec-ops) |
| Pause | Button | [Section 6.2.1](#sec-ops-header) |
| Paused | Heading | [Section 6.2.1](#sec-ops-header) |
| Play fast demo | Button | [Section 6.2.1](#sec-ops-header) |
| PLAYING | Heading | [Section 6.2.1](#sec-ops-header) |
| Process a file to see this location. | Label | [Section 4.4](#sec-states) |
| Process next file | Button | [Section 6.2.15](#sec-ops-controls) |
| Processing… | Button | [Section 6.2.15](#sec-ops-controls) |
| Quantum plan | Button | [Section 6.2.6](#sec-ops-list) |
| Real time | Label | [Section 6.2.1](#sec-ops-header) |
| Recommended | Button | [Section 6.2.6](#sec-ops-list) |
| Resolved | Label | [Section 6.2.1](#sec-ops-header) |
| Result | Column | [Section 6.2.4](#sec-ops-feed) |
| Review | Link | [Section 6.2.1](#sec-ops-header) |
| Secure link to the NOC | Heading | [Section 6.2.3](#sec-ops-glance) |
| Serious | Label | [Section 6.2.2](#sec-ops-live) |
| Sign in | Link | [Section 6.2](#sec-ops) |
| Signal | Label | [Section 6.2.1](#sec-ops-header) |
| Signal Warriors NOC | Heading | [Section 5.2](#sec-routes) |
| Signed & verified | Label | [Section 6.2.3](#sec-ops-glance) |
| Simulated live · not radio telemetry. | Label | [Section 6.2.2](#sec-ops-live) |
| Start | Button | [Section 6.2](#sec-ops) |
| Start over | Button | [Section 6.2](#sec-ops) |
| Starting over… | Button | The reset is running. |
| Summary | Spoken name | [Section 6.2.1](#sec-ops-header) |
| Time | Column | [Section 6.2.1](#sec-ops-header) |
| Took | Column | [Section 6.2.16](#sec-ops-log) |
| Unusual | Label | [Section 6.2.1](#sec-ops-header) |
| Unusual in | Label | [Section 6.2.1](#sec-ops-header) |
| … unusualness … of 100, … | Label | [Section 6.2](#sec-ops) |
| Unusualness … out of 100 | Label | Spoken value of the bar. |
| … waiting for approval | Link | [Section 6.2.1](#sec-ops-header) |
| Waiting for approval | Label | [Section 6.2.1](#sec-ops-header) |
| Waiting for live readings… | Label | [Section 6.2.2](#sec-ops-live) |
| Waiting for the live feed | Label | [Section 6.2.1](#sec-ops-header) |
| Work in progress | Label | [Section 6.2.1](#sec-ops-header) |
| Your KPI data, judged by AI | Heading | Small heading above Location health. |
| … · … bytes sealed in … ms | Label | Method, size and time of the last file. |

<a id="tab-51"></a>
**Table 51. Labels: Incident cards**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| % chance | Label | [Section 6.2.8](#sec-card1) |
| …% of best | Label | Share of the best possible score. |
| 100% = best possible | Label | Hint for Share of best plan. |
| 8 fixes = 8 qubits = 256 possible plans | Label | Heading of the dot picture. |
| …: … …, normally … | Label | [Section 4.3.5](#sec-w5) |
| AI | Label | [Section 6.2.4](#sec-ops-feed) |
| AI + safety check | Label | [Section 6.2.5](#sec-ops-cards) |
| AI plan | Label | [Section 6.2.6](#sec-ops-list) |
| AI plan and quantum plan compared | Spoken name | Spoken name of the comparison. |
| AI solution | Label | [Section 6.2.10](#sec-card3) |
| AI unavailable: simple rule chose the fixes | Label | The greedy plan was used. |
| AI vs Quantum: which answer is better, and why? | Heading | [Section 6.2.12](#sec-card4) |
| All checks passed: sent to a person for approval. | Label | [Section 6.2.13](#sec-card56) |
| Anomaly model · AI unavailable | Label | [Section 6.2.5](#sec-ops-cards) |
| Antenna tilt | Label | [Section 8.5](#sec-actions) |
| approved automatically (low-risk plan) | Label | Decision made by policy. |
| Assigned to | Label | [Section 6.3.4](#sec-work) |
| average of 15 phones | Label | [Section 6.2.8](#sec-card1) |
| Best | Label | [Section 6.2.10](#sec-card3) |
| Best of all 256 | Label | [Section 6.2.10](#sec-card3) |
| best plan | Label | [Section 6.2.10](#sec-card3) |
| Best possible reached | Label | [Section 6.2.10](#sec-card3) |
| Best possible score | Label | [Section 6.2.10](#sec-card3) |
| Better | Column | [Section 6.2.12](#sec-card4) |
| BF-DCQO (2024), used | Label | [Section 6.2.10](#sec-card3) |
| BF-DCQO algorithm on a simulated quantum computer | Label | How the quantum plan was made. |
| Both chose the same fixes. That is expected here. | Label | [Section 6.2.10](#sec-card3) |
| broken KPIs a fix targets | Label | Hint for Problems covered. |
| by rules | Label | Not written by AI. |
| Cause found | Label | [Section 4.2](#sec-stages) |
| Chance of picking the best plan in one try | Label | Heading above the two bars. |
| Chance per run | Column | [Section 6.2.10](#sec-card3) |
| Chosen | Label | [Section 6.2.2](#sec-ops-live) |
| Cleaner sub-band | Label | [Section 8.5](#sec-actions) |
| Comment | Label | [Section 6.2.13](#sec-card56) |
| Compute time | Label | [Section 6.2.12](#sec-card4) |
| Confidence | Label | [Section 6.2.9](#sec-card2) |
| Confidence … | Label | [Section 6.2.9](#sec-card2) |
| Decided by AI | Label | [Section 6.2.5](#sec-ops-cards) |
| Decision | Label | [Section 6.2.13](#sec-card56) |
| Detected | Label | [Section 6.2.14](#sec-card7) |
| Done by | Label | [Section 6.2.10](#sec-card3) |
| Each bad KPI compared with what is normal | Spoken name | Spoken name of the bars. |
| Evidence the AI used and the cause it suggests | Spoken name | Spoken name of the picture. |
| Evidence → likely cause | Label | [Section 6.2.9](#sec-card2) |
| Exact values () | Opens details | [Section 6.2.8](#sec-card1) |
| Extra carrier | Label | [Section 8.5](#sec-actions) |
| fewer = less work | Label | Hint for Fixes in the plan. |
| Fix | Label | [Section 6.2.10](#sec-card3) |
| Fix work | Label | [Section 4.2](#sec-stages) |
| Fixes | Label | [Section 6.2.10](#sec-card3) |
| Fixes in the plan | Label | [Section 6.2.12](#sec-card4) |
| Found the best plan | Label | [Section 6.2.10](#sec-card3) |
| Found the best plan? | Column | [Section 6.2.10](#sec-card3) |
| Full comparison | Spoken name | [Section 6.2.12](#sec-card4) |
| Full comparison table | Opens details | [Section 6.2.12](#sec-card4) |
| Healthy | Label | [Section 6.2.3](#sec-ops-glance) |
| High severity | Label | [Section 6.2.4](#sec-ops-feed) |
| higher is better | Label | [Section 7.3.2](#sec-g-plan) |
| History of this incident () | Opens details | [Section 6.2.13](#sec-card56) |
| How far each value is from normal | Label | Heading of the bars. |
| How the quantum circuit searched the 256 possible plans | Spoken name | Spoken name of the dot picture. |
| Human approval | Label | [Section 6.3](#sec-approvals) |
| Human decision | Label | [Section 6.2.14](#sec-card7) |
| IBM hardware | Label | [Section 1.5](#sec-real) |
| Incident journey from detection to report | Spoken name | Spoken name of the nine-step picture. |
| Incident progress | Heading | [Section 6.2.7](#sec-ops-timeline) |
| Is the plan safe to send to a person? | Heading | [Section 4.2](#sec-stages) |
| Language model chose the fixes | Label | The AI plan is really from the AI. |
| Latest | Label | [Section 6.2.4](#sec-ops-feed) |
| Likely cause | Label | [Section 6.2.9](#sec-card2) |
| Load-balance | Label | [Section 8.5](#sec-actions) |
| Location | Label | [Section 6.2.2](#sec-ops-live) |
| Low · predicted | Label | [Section 6.2.6](#sec-ops-list) |
| lower is better | Label | [Section 6.5.1](#sec-plan-scenarios) |
| may go bad | Label | [Section 6.2.6](#sec-ops-list) |
| Measured | Label | [Section 6.2.8](#sec-card1) |
| Measured result | Column | [Section 6.2.10](#sec-card3) |
| measurements ("shots") | Label | Number of runs of the circuit. |
| Medium severity | Label | [Section 6.2.6](#sec-ops-list) |
| Most likely measured answers | Spoken name | [Section 6.2.10](#sec-card3) |
| Neighbour power | Label | [Section 8.5](#sec-actions) |
| No | Label | [Section 6.2.3](#sec-ops-glance) |
| No fix needed: keep monitoring. | Label | [Section 6.2.10](#sec-card3) |
| No, …% short | Label | [Appendix B](#sec-status-inventory) |
| Noise-free theory | Label | [Section 6.2.11](#sec-qiskit) |
| normal zone | Label | [Section 6.2.8](#sec-card1) |
| not chosen | Spoken name | The plan does not use this fix. |
| now: … (…) | Label | [Section 6.2.2](#sec-ops-live) |
| Open in the Human approval tab | Link | [Section 6.2.13](#sec-card56) |
| other likely answers | Label | [Section 6.2.11](#sec-qiskit) |
| other plans | Label | [Section 6.2.11](#sec-qiskit) |
| Plan score | Label | [Section 6.2.10](#sec-card3) |
| Plan scores compared | Spoken name | Spoken name of the score bars. |
| Problems covered | Label | [Section 6.2.10](#sec-card3) |
| QAOA (2014), baseline | Label | [Section 6.2.10](#sec-card3) |
| Qiskit simulator | Label | [Section 6.2.11](#sec-qiskit) |
| QoS shaping | Label | [Section 8.5](#sec-actions) |
| Quantum | Label | [Section 6.2.6](#sec-ops-list) |
| Quantum circuit | Label | [Section 6.2.11](#sec-qiskit) |
| Quantum method | Column | [Section 7.3.2](#sec-g-plan) |
| Quantum methods compared | Spoken name | Spoken name of the method table. |
| Quantum plan | Label | [Section 6.2.6](#sec-ops-list) |
| Quantum solution | Label | [Section 6.2.10](#sec-card3) |
| Random guess | Label | [Section 6.2.11](#sec-qiskit) |
| Recommended | Label | [Section 6.2.6](#sec-ops-list) |
| Report | Label | [Section 6.2.14](#sec-card7) |
| Reroute backhaul | Label | [Section 8.5](#sec-actions) |
| Result of the latest Qiskit run | Spoken name | Spoken name of the result. |
| Risk | Label | [Section 6.2.3](#sec-ops-glance) |
| rule fallback | Label | The AI side came from rules. |
| Rule-based (AI unavailable) | Label | [Section 6.2.9](#sec-card2) |
| Safety checks | Label | [Section 4.2](#sec-stages) |
| Same answer as the QuantumAgent | Label | [Section 6.2.11](#sec-qiskit) |
| Same circuit as our engine | Label | [Section 6.2.11](#sec-qiskit) |
| Score | Column | [Section 6.2.3](#sec-ops-glance) |
| Severity | Label | [Section 6.2.4](#sec-ops-feed) |
| Share of best plan | Label | [Section 6.2.12](#sec-card4) |
| simulated on this computer | Label | [Section 6.2](#sec-ops) |
| Small cell | Label | [Section 7.3.5](#sec-g-radio) |
| Some checks failed: the approver must read them carefully. | Label | [Section 4.4](#sec-states) |
| Status | Label | [Section 6.2.6](#sec-ops-list) |
| Step-by-step fixes of each plan | Opens details | [Section 6.2.10](#sec-card3) |
| Still bad in | Label | [Section 6.2.8](#sec-card1) |
| Summary report | Heading | [Section 6.2.14](#sec-card7) |
| Technical details | Opens details | [Section 6.2.10](#sec-card3) |
| The 8 possible fixes and who picked which | Label | Heading of the matrix. |
| The agents are still working | Label | Analysis is not finished. |
| The answer the circuit measures most often | Label | Heading above the eight qubits. |
| The incident from start to finish | Label | [Section 4.2](#sec-stages) |
| The report is written after the human decision. | Label | [Section 6.2.14](#sec-card7) |
| Tie | Label | [Section 4.3.7](#sec-w7) |
| Time | Column | [Section 6.2.1](#sec-ops-header) |
| unusual (worst 10%) | Label | [Section 6.2.8](#sec-card1) |
| Unusualness | Label | [Section 6.2.2](#sec-ops-live) |
| VS | Label | [Section 6.2.12](#sec-card4) |
| Waiting for | Label | [Section 6.2.1](#sec-ops-header) |
| Waiting for the previous step… | Label | [Section 4.4](#sec-states) |
| What is compared | Column | [Section 6.2.12](#sec-card4) |
| What should we do? Two answers | Heading | [Section 6.2.10](#sec-card3) |
| What went wrong? | Heading | [Section 6.2.6](#sec-ops-list) |
| Where the | Label | [Section 6.2.11](#sec-qiskit) |
| Which of the 8 possible fixes each plan chose | Spoken name | Spoken name of the matrix. |
| Who decides, and who fixes it? | Heading | [Section 4.2](#sec-stages) |
| Why did it happen? | Heading | [Section 6.2.9](#sec-card2) |
| Why each piece of evidence matters () | Opens details | Opens the reasons. |
| Window | Label | [Section 6.2.1](#sec-ops-header) |
| Winner | Label | [Section 6.2.14](#sec-card7) |
| worst phone | Label | [Section 6.2.8](#sec-card1) |
| Worst phone … | Label | [Section 6.2.8](#sec-card1) |
| Writing the report… | Label | The brief is being written. |
| Written by AI | Label | [Section 6.2.9](#sec-card2) |
| Yes | Label | [Section 7.3.2](#sec-g-plan) |

<a id="tab-52"></a>
**Table 52. Labels: Qiskit card**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| Answer | Label | [Section 6.2.11](#sec-qiskit) |
| Check the quantum answer with Qiskit | Heading | [Section 6.2.11](#sec-qiskit) |
| Circuit | Label | [Section 6.2.11](#sec-qiskit) |
| Compiled circuit | Column | [Section 6.2.11](#sec-qiskit) |
| Details of the latest finished run () | Opens details | [Section 6.2.11](#sec-qiskit) |
| Fixes | Column | [Section 1.6](#sec-not) |
| Found the best plan? | Column | [Section 6.2.11](#sec-qiskit) |
| IBM | Opens details | [Section 6.2.11](#sec-qiskit) |
| IBM quantum computer | Label | [Section 6.2.11](#sec-qiskit) |
| IBM_QUANTUM_TOKEN=… | Label | [Section 6.2.11](#sec-qiskit) |
| Ideal, noise-free; about a second | Field | Text on the simulator choice. |
| least busy device | Field | IBM chooses the machine. |
| Measured result | Column | [Section 6.2.10](#sec-card3) |
| … ms | Label | [Section 7.1](#sec-kpis) |
| Needs IBM_QUANTUM_TOKEN in .env | Field | [Section 6.2.11](#sec-qiskit) |
| No | Label | [Section 6.2.11](#sec-qiskit) |
| Qiskit | Label | [Section 6.2.11](#sec-qiskit) |
| Qiskit is not installed on the server. | Label | [Section 6.2.11](#sec-qiskit) |
| Qiskit simulator | Label | [Section 6.2.11](#sec-qiskit) |
| Real hardware…; waits in IBM's queue | Field | Text on the IBM choice when ready. |
| Run | Button | [Section 6.2.11](#sec-qiskit) |
| Run on | Field group | [Section 6.2.11](#sec-qiskit) |
| s on the QPU | Label | Billed time on IBM hardware. |
| Same circuit as our engine? | Label | [Section 6.2.11](#sec-qiskit) |
| Score | Column | [Section 7.3.1](#sec-g-inc) |
| Share | Column | [Section 6.2.11](#sec-qiskit) |
| Shots | Column | [Section 6.2.11](#sec-qiskit) |
| Shots for 99% sure | Column | [Section 6.2.11](#sec-qiskit) |
| Shots on the best plan | Column | [Section 6.2.11](#sec-qiskit) |
| The same plan the QuantumAgent chose. | Label | Qiskit and the own engine agree. |
| Time | Column | [Section 6.2.11](#sec-qiskit) |
| Where | Column | [Section 6.2.11](#sec-qiskit) |
| Yes | Label | [Section 7.3.2](#sec-g-plan) |

<a id="tab-53"></a>
**Table 53. Labels: Human approval**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| % of best | Field | Share of the best possible score. |
| 2-of-3 approval group | Label | [Section 6.3.3](#sec-decide) |
| Action | Column | [Section 6.3](#sec-approvals) |
| After approval | Heading | Small heading above the work tracker. |
| AI | Label | [Section 6.3.3](#sec-decide) |
| AI solution | Field | [Section 6.3.3](#sec-decide) |
| Approve and assign | Button | [Section 6.3.3](#sec-decide) |
| Approved answer | Column | [Section 6.3.4](#sec-work) |
| Approver code | Spoken name | [Section 6.3.1](#sec-signin) |
| Approver code, e.g. K7QM-2PXD | Example text | Example format, not a real code. |
| Assigned to | Column | [Section 6.3.4](#sec-work) |
| Attack lab | Link | [Section 6.7](#sec-lab) |
| Audit trail | Heading | [Section 7.3.4](#sec-g-sec) |
| By | Column | [Section 6.3.2](#sec-permissions) |
| can decide this one. | Label | [Section 6.3.3](#sec-decide) |
| Checking… | Button | [Section 6.3.1](#sec-signin) |
| Comment | Field | [Section 6.3.3](#sec-decide) |
| Decide on … | Heading | [Section 6.3](#sec-approvals) |
| Deciding as | Label | Your name before you decide alone. |
| Decision history | Spoken name | [Section 6.3.4](#sec-work) |
| Decision history (latest 30) | Heading | Title of the history table. |
| DetectionAgent | Label | [Section 2.3](#sec-datamoves) |
| Dismiss message | Spoken name | [Section 6.3.3](#sec-decide) |
| Done | Label | [Section 6.3.4](#sec-work) |
| e.g. Tilt changed by 2° | Example text | Example of a note. |
| Human approval | Heading | [Section 6.3](#sec-approvals) |
| Human in the loop | Heading | Small heading: people decide. |
| Incident | Column | [Section 6.3.1](#sec-signin) |
| Loading incident… | Label | [Section 6.2.6](#sec-ops-list) |
| Mark resolved | Label | [Section 6.3.2](#sec-permissions) |
| Next step | Column | [Section 6.7.3](#sec-lab-ddos) |
| No action | Field | [Section 7.3.2](#sec-g-plan) |
| No approved work yet. | Label | [Section 6.3.4](#sec-work) |
| No decisions yet. | Label | [Section 6.3.4](#sec-work) |
| not signed yet | Label | [Section 6.3.3](#sec-decide) |
| Note (optional) | Column | Column for a short text. |
| Problem | Column | [Section 6.3.4](#sec-work) |
| Quantum solution | Field | [Section 6.3.3](#sec-decide) |
| quantum-safe audit trail | Link | Link to the signed records. |
| Queue | Heading | [Section 6.3.1](#sec-signin) |
| Recommended | Field | [Section 6.3.3](#sec-decide) |
| Reject | Button | [Section 6.3.2](#sec-permissions) |
| Rejecting… | Button | [Section 6.3.3](#sec-decide) |
| Request changes | Button | [Section 6.3.2](#sec-permissions) |
| (required for “Request changes”) | Field | [Section 6.3.3](#sec-decide) |
| Saving… | Button | [Section 6.3.3](#sec-decide) |
| see the signed audit trail | Link | Link to the signed records. |
| Sending… | Button | [Section 6.3.3](#sec-decide) |
| Severity is | Label | [Section 6.3.2](#sec-permissions) |
| Sign in | Button | [Section 6.3](#sec-approvals) |
| Sign in as | Label | [Section 6.3.4](#sec-work) |
| Sign out | Button | [Section 6.3.1](#sec-signin) |
| Sign vote … of … | Button | [Section 6.3.3](#sec-decide) |
| Sign vote … of …, approve and assign | Button | [Section 6.3.3](#sec-decide) |
| Signed in as | Label | [Section 6.3.3](#sec-decide) |
| Signing and saving… | Button | [Section 6.3.3](#sec-decide) |
| Signing as | Label | Your name before you vote. |
| Solution to carry out | Field group | Choice between the two plans. |
| Start work | Label | [Section 6.3.2](#sec-permissions) |
| Status | Column | [Section 6.3.4](#sec-work) |
| System | Label | [Section 6.3.4](#sec-work) |
| Team member | Spoken name | [Section 6.3.1](#sec-signin) |
| Time | Column | [Section 6.3.1](#sec-signin) |
| To | Button | [Section 6.3.1](#sec-signin) |
| Waiting for approval (…) | Heading | [Section 6.3.1](#sec-signin) |
| Work tracker | Spoken name | [Section 6.3.4](#sec-work) |
| Work tracker: who is fixing what | Heading | Title of the work tracker. |
| You () | Label | [Section 6.3.1](#sec-signin) |
| You are signed in as | Label | [Section 6.3.3](#sec-decide) |
| Your decision | Heading | Small heading above the decision form. |

<a id="tab-54"></a>
**Table 54. Labels: Location data**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| 15-minute capture files | Heading | [Section 6.4.1](#sec-data-csv) |
| All locations | Label | [Section 6.4.2](#sec-data-files) |
| All rows () | Label | [Section 6.4.3](#sec-data-scenarios) |
| All scenario rows | Spoken name | Spoken name of the lower table. |
| Average delay | Label | [Section 6.4.1](#sec-data-csv) |
| Average per location | Spoken name | [Section 6.4.2](#sec-data-files) |
| Average per location · what the agents use | Label | Heading of the averages table. |
| Average per location · what the planners use | Label | Heading of the averages table. |
| Average speed | Label | [Section 6.4.1](#sec-data-csv) |
| Averaged | Label | [Appendix B](#sec-status-inventory) |
| Band | Label | [Section 6.4.2](#sec-data-files) |
| Capture files | Spoken name | [Section 6.4.1](#sec-data-csv) |
| Carrier | Label | [Section 6.4.2](#sec-data-files) |
| Choose a location | Spoken name | [Section 6.7.1](#sec-walk) |
| Choose a scenario | Spoken name | Spoken name of the scenario buttons. |
| Country | Label | [Section 6.4.1](#sec-data-csv) |
| Data | Heading | [Section 6.4](#sec-data) |
| Data view | Spoken name | Spoken name of the three view buttons. |
| Demo time (IST) | Column | Demo schedule time in Indian Standard Time. |
| (each row = the average of 15 workbook measurements) | Label | What one row is. |
| Every measurement | Spoken name | [Section 6.4.2](#sec-data-files) |
| Every measurement () | Label | [Section 6.4.2](#sec-data-files) |
| File | Label | [Section 6.4.1](#sec-data-csv) |
| Filter by location | Spoken name | Spoken name of the location buttons. |
| … is past its learned limit | Label | [Section 6.4.1](#sec-data-csv) |
| … KPI rows | Label | Spoken name of the table. |
| Loading file… | Label | [Section 6.4.3](#sec-data-scenarios) |
| Loading location file… | Label | [Section 6.4.3](#sec-data-scenarios) |
| Location | Column | [Section 6.4](#sec-data) |
| Location CSV files | Heading | [Section 6.4.1](#sec-data-csv) |
| Location data | Heading | [Section 6.4](#sec-data) |
| Mbps | Label | [Section 7.1](#sec-kpis) |
| Measured | Label | [Section 6.4.2](#sec-data-files) |
| Network | Label | [Section 6.4.2](#sec-data-files) |
| Network planning | Link | [Section 6.5](#sec-planning) |
| Next | Button | [Section 6.4.1](#sec-data-csv) |
| of the 15. | Label | [Section 6.4.1](#sec-data-csv) |
| Page | Label | [Section 6.4](#sec-data) |
| Phone | Label | [Section 6.4.2](#sec-data-files) |
| Planning scenarios | Heading | Small heading above the scenario files. |
| Previous | Button | [Section 6.4.1](#sec-data-csv) |
| Problems | Column | [Section 6.4.1](#sec-data-csv) |
| Row | Column | [Section 6.4.1](#sec-data-csv) |
| Rows | Label | [Section 6.4.1](#sec-data-csv) |
| Rows from the CSV () | Label | Heading with the number of rows shown. |
| Rows with a problem | Label | [Section 6.4.1](#sec-data-csv) |
| Samples | Column | [Section 6.2.15](#sec-ops-controls) |
| Scenario average per location | Spoken name | Spoken name of that table. |
| Scenario data | Label | [Appendix B](#sec-status-inventory) |
| Scenario data · averaged | Label | [Appendix B](#sec-status-inventory) |
| Scenario files | Label | [Section 6.4.1](#sec-data-csv) |
| Scenario KPI files | Heading | Title of the scenario view. |
| Show only rows with a problem () | Field | [Section 6.4.1](#sec-data-csv) |
| Source data | Heading | Small heading above the location files. |
| Source rows | Label | [Section 6.4.1](#sec-data-csv) |
| Table pages | Spoken name | Spoken name of the page buttons. |
| Time (IST) | Column | Demo time in Indian Standard Time. |
| …unusual … … | Column | [Section 7.3.1](#sec-g-inc) |
| What the agents read | Heading | Small heading above the capture files. |
| window starting | Heading | Start of the 15-minute window. |
| ✕ down | Label | [Section 6.4.3](#sec-data-scenarios) |

<a id="tab-55"></a>
**Table 55. Labels: Network planning**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| % short of the best | Label | [Appendix B](#sec-status-inventory) |
| 1 (reuse-1) | Choice | No split: all cells use the whole band. |
| 1 sea cable broken | Label | Text on the Sea cable card. |
| 100 MHz (n78) | Choice | [Section 6.5.4](#sec-spectrum) |
| 2 sites without power | Label | Text on the Flood card. |
| 40 MHz | Choice | [Section 6.5.4](#sec-spectrum) |
| 60 MHz | Choice | [Section 6.5.4](#sec-spectrum) |
| 80% (default) | Choice | [Section 6.5.3](#sec-placement) |
| 90% = congested | Label | Legend for the dashed line. |
| …: from … to … full | Label | [Section 6.5.4](#sec-spectrum) |
| …: … → … of … Mbps | Label | [Section 6.5.4](#sec-spectrum) |
| …: …, SINR … dB | Label | [Section 7.3.5](#sec-g-radio) |
| A third of the band is noisy | Label | Text on the Interference card. |
| Add a small cell | Label | Incident action related to placement. |
| After failure → recovered | Measure | Coverage before and after emergency cells. |
| After: with the plan | Label | [Section 6.5.2](#sec-routing) |
| All 8 sites working | Measure | [Section 6.5.1](#sec-plan-scenarios) |
| Assumed | Label | [Section 6.5](#sec-planning) |
| Avg. delay to core | Measure | [Section 6.5.2](#sec-routing) |
| Before | Label | [Section 6.5.2](#sec-routing) |
| Before: all on the full band | Label | [Section 6.5.4](#sec-spectrum) |
| Before: shortest path | Label | [Section 6.5.2](#sec-routing) |
| Best (auto) | Choice | [Section 6.5.4](#sec-spectrum) |
| BF-DCQO (2024) · used for the answer | Label | The method that gives the quantum answer. |
| Big crowd in one place | Label | Text on the Stadium card. |
| Busiest link | Measure | [Section 6.5.1](#sec-plan-scenarios) |
| Busy hour ×1.3 | Choice | [Section 6.5.2](#sec-routing) |
| By sharing the band better. Higher is better | Measure | How to read the card. |
| Cable | Label | [Section 6.5](#sec-planning) |
| Capacity | Column | [Section 6.5.2](#sec-routing) |
| Cell | Column | [Section 6.5](#sec-planning) |
| Cells coloured by assigned channel | Spoken name | Spoken description of the map. |
| Cells that change channel | Heading | [Section 6.5.4](#sec-spectrum) |
| Chance of best answer, per iteration | Label | Small bars, one per learning round. |
| Chance one run gives the best answer | Measure | Probability for one shot. |
| Change sub-band | Label | Incident action related to spectrum. |
| Channel | Column | [Section 6.5.4](#sec-spectrum) |
| Choose a scenario and a tool | Heading | Title of the planning panel. |
| Circuit | Measure | [Section 6.5.5](#sec-quantum-panel) |
| Classical vs quantum | Heading | [Section 6.5.5](#sec-quantum-panel) |
| Comparing with today… | Label | The overview is loading. |
| Congested links (>90%) | Measure | [Section 6.5.2](#sec-routing) |
| Congestion | Label | [Section 6.5](#sec-planning) |
| Congestion control advice | Heading | [Section 6.5.2](#sec-routing) |
| Core | Label | [Section 6.5](#sec-planning) |
| Coverage | Column | [Section 6.5.1](#sec-plan-scenarios) |
| Coverage by location | Heading | [Section 6.5.3](#sec-placement) |
| Coverage target | Field | [Section 6.5.3](#sec-placement) |
| Covered demand | Label | [Section 6.5.3](#sec-placement) |
| Current (last 2 h of KPI data) | Choice | Traffic without a multiplier. |
| … dB | Measure | [Section 7.3.5](#sec-g-radio) |
| … dBm | Label | [Section 7.1](#sec-kpis) |
| Delay to core | Column | [Section 6.5.1](#sec-plan-scenarios) |
| Demand added | Column | Extra share of demand covered. |
| Demand served | Column | [Section 6.5.1](#sec-plan-scenarios) |
| Disaster mode · failed sites | Field group | [Section 6.5.3](#sec-placement) |
| Emergency cell deployment | Heading | Table of mobile cells. |
| emergency cells | Measure | [Section 6.5.1](#sec-plan-scenarios) |
| Emergency cells (COW) | Measure | Number and reach of mobile cells. |
| Event surge ×2 | Choice | [Section 6.5.2](#sec-routing) |
| Event, no plan | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Every cell keeps the full band. | Label | No cell changes channel. |
| Every district is covered. | Label | [Section 6.5.3](#sec-placement) |
| Everyday picture | Label | Text on the Current network card. |
| Faulty equipment | Label | [Section 6.5.4](#sec-spectrum) |
| Follow the traffic of … on the map | Button | Tooltip of a location name. |
| Found the exact best | Label | [Section 6.5.5](#sec-quantum-panel) |
| From your KPI files | Label | Footnote: which inputs are recorded. |
| Full band | Label | [Section 6.5.4](#sec-spectrum) |
| Full-band cells | Column | How many cells use the whole band. |
| How full is each link? | Heading | [Section 6.5.2](#sec-routing) |
| How well did each quantum method do? | Heading | Heading above the two method cards. |
| … … in the plan. Higher is better | Measure | Number of new sites or emergency cells. |
| in this event | Label | Legend for the filled dot. |
| Invented event. KPI file | Label | The event is not real; link to its data. |
| is cut | Label | The cable is broken in this event. |
| KPI changes | Heading | [Section 6.5.1](#sec-plan-scenarios) |
| learned limit | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Line = 90%, congested above it. Lower is better | Measure | How to read the card. |
| Location | Column | [Section 6.5.2](#sec-routing) |
| Max new sites | Field | [Section 6.5.3](#sec-placement) |
| Mbps | Label | [Section 6.5.4](#sec-spectrum) |
| … Mbps | Measure | [Section 6.5.4](#sec-spectrum) |
| Mean SINR | Measure | [Section 6.5.4](#sec-spectrum) |
| Measure | Column | [Section 6.2.12](#sec-card4) |
| Measurements (shots) | Measure | Number of runs of the circuit. |
| MHz | Label | [Section 6.5.4](#sec-spectrum) |
| … ms | Measure | [Section 6.5.1](#sec-plan-scenarios) |
| Network optimisation | Heading | Small heading of the page. |
| Network planning | Heading | [Section 6.5](#sec-planning) |
| Network planning tools | Spoken name | Spoken name of the tool tabs. |
| New macro sites | Measure | [Section 6.5.3](#sec-placement) |
| new sites | Measure | [Section 6.5.1](#sec-plan-scenarios) |
| No action needed at this traffic level. | Label | [Section 6.5.2](#sec-routing) |
| No new sites needed. | Label | The target is already met. |
| Numbers on top are MHz. | Label | How to read the band chart. |
| of total demand | Label | Share of all demand. |
| Past its learned limit | Spoken name | [Section 6.2.2](#sec-ops-live) |
| Paths | Column | [Section 6.5](#sec-planning) |
| Peak ×1.6 | Choice | [Section 6.5.2](#sec-routing) |
| People covered (assumed) | Tooltip | [Section 6.5.1](#sec-plan-scenarios) |
| Plan | Column | [Section 6.5](#sec-planning) |
| Plan comparison | Heading | [Section 6.5.4](#sec-spectrum) |
| Planning tools · use cases 2–4 | Label | Small heading. Use case 1 is incident handling. |
| possible answers | Label | Size of the search. |
| QAOA (2014) · baseline | Label | [Section 6.2.10](#sec-card3) |
| Quantum answer | Heading | [Section 6.5.5](#sec-quantum-panel) |
| Question for the quantum computer | Label | The choice in plain words. |
| Re-run routing | Tooltip | [Section 6.5.2](#sec-routing) |
| Real | Label | [Section 6.5](#sec-planning) |
| Recommended new sites | Heading | Table of new macro sites. |
| Related incident action | Label | [Section 6.5](#sec-planning) |
| Reroute traffic | Label | Incident action related to routing. |
| Restore pre-failure level | Choice | [Section 6.5.3](#sec-placement) |
| Retry | Button | Runs the planner again after an error. |
| Routing & congestion | Label | [Section 6.5](#sec-planning) |
| Run again | Button | [Section 6.5.5](#sec-quantum-panel) |
| Run quantum solver | Button | [Section 6.5.5](#sec-quantum-panel) |
| Running (a few seconds)… | Button | The quantum solver is working. |
| Running the planner… | Label | A plan is being calculated. |
| Running the three planners… | Label | The overview is loading. |
| Scenario | Spoken name | [Section 6.5.1](#sec-plan-scenarios) |
| shortest path only | Label | [Section 6.5.2](#sec-routing) |
| Signal now | Column | Average signal used for the reach. |
| SINR (reuse-1 → plan) | Column | Signal quality before and after. |
| Site | Column | [Section 6.5.1](#sec-plan-scenarios) |
| site down | Label | This site is not working. |
| site has no power | Label | The site fails in this event. |
| Spectrum | Field | [Section 6.5](#sec-planning) |
| Spectrum allocation | Label | [Section 6.5](#sec-planning) |
| Speed it can carry | Label | Capacity of the cell. |
| Stadium | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Still congested | Spoken name | Warning: above 90% also after the plan. |
| Still uncovered | Heading | [Section 6.5.3](#sec-placement) |
| Striped = noise from the faulty equipment. | Label | Legend for the noisy part. |
| Sub-band trade-off | Heading | [Section 6.5.4](#sec-spectrum) |
| Sub-bands | Field | [Section 6.5.4](#sec-spectrum) |
| The | Label | [Section 6.5](#sec-planning) |
| Time on this computer | Measure | Calculation time. |
| Today | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Today → planned | Measure | Coverage before and after new sites. |
| Total | Column | [Section 6.5.4](#sec-spectrum) |
| Total capacity | Measure | [Section 6.5.4](#sec-spectrum) |
| Tower placement | Label | [Section 6.5](#sec-planning) |
| Traffic | Column | [Section 6.5](#sec-planning) |
| Traffic level | Field | [Section 6.5.2](#sec-routing) |
| Traffic routes to the core | Heading | [Section 6.5.2](#sec-routing) |
| Traffic served in … | Measure | Card for the main city. |
| Two-qubit gates | Measure | [Section 6.2.10](#sec-card3) |
| Uncovered demand | Label | People outside every site's reach. |
| Uses | Label | [Section 6.5.4](#sec-spectrum) |
| Wedges = macro sectors · dots = small cells | Label | Map legend. |
| What gets worse | Heading | [Section 6.5.1](#sec-plan-scenarios) |
| What the pictures show | Spoken name | Spoken name of the Before / After buttons. |
| Where (from the monitored site) | Column | Distance and direction from the city's site. |
| Width | Column | [Section 7.3.5](#sec-g-radio) |
| With the plan | Label | [Section 6.5.1](#sec-plan-scenarios) |
| with the plan | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Without a plan | Label | [Section 6.5.1](#sec-plan-scenarios) |
| Worst cell | Column | [Section 6.5.4](#sec-spectrum) |
| Worst cell capacity | Measure | [Section 6.5.4](#sec-spectrum) |
| … · … km radius | Measure | Number of sites and their reach. |

<a id="tab-56"></a>
**Table 56. Labels: Quantum security**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| 1. Tower signs | Label | First protection step. |
| 2. File is locked | Label | Second protection step. |
| 3. NOC opens & checks | Label | Third protection step. |
| 4. Agents & people act | Label | Fourth protection step. |
| 5. Audit chain | Label | Fifth protection step. |
| 5G network | Heading | [Section 6.6.4](#sec-risk) |
| Action | Column | [Section 6.6.1](#sec-audit) |
| AES-GCM tag + signature | Label | Methods of step 3. |
| AI | Label | [Section 7.3.1](#sec-g-inc) |
| Algorithm | Column | [Section 6.6.4](#sec-risk) |
| Also tried | Label | Second tamper test: a deleted record. |
| Approval group | Label | [Section 6.6.2](#sec-quorum) |
| Backhaul and transport (IPsec / IKEv2) | Label | [Section 6.6.4](#sec-risk) |
| Benchmark of today's methods and replacements | Spoken name | Spoken name of the table. |
| By | Column | [Section 6.6](#sec-security) |
| Changed | Label | [Section 6.6](#sec-security) |
| Checking every signature… | Button | Verification is running. |
| Core network interfaces (SBA, N32 between operators) | Label | [Section 6.6.4](#sec-risk) |
| Decrypt + check | Column | [Section 6.6.3](#sec-link) |
| Decrypts tower KPI files | Label | Role of the NOC receiver key. |
| Details | Column | [Section 6.6.1](#sec-audit) |
| Encrypted size | Column | [Section 6.6.3](#sec-link) |
| Encrypted tower link | Heading | [Section 6.6.3](#sec-link) |
| Encrypted tower-link transfers | Spoken name | Spoken name of the table. |
| Extra bytes | Column | [Section 6.6.3](#sec-link) |
| File | Column | [Section 6.6](#sec-security) |
| File size | Column | [Section 6.6.3](#sec-link) |
| for high-severity incidents | Label | [Section 6.6.2](#sec-quorum) |
| How data and decisions are protected | Spoken name | Spoken name of the five steps. |
| IKEv2 with an extra ML-KEM exchange (RFC 9370) | Label | [Section 6.6.4](#sec-risk) |
| In this demo | Column | [Section 6.6.2](#sec-quorum) |
| Incident | Column | [Section 7.1](#sec-kpis) |
| Integrity | Column | [Section 6.6.3](#sec-link) |
| Job | Column | [Section 6.2.11](#sec-qiskit) |
| Key age | Column | [Section 6.6.5](#sec-keys) |
| Latest | Label | [Section 6.6.1](#sec-audit) |
| Measuring on this computer… | Label | The benchmark is running. |
| Method | Column | [Section 6.6.4](#sec-risk) |
| ML-DSA-65 | Label | [Section 6.6.1](#sec-audit) |
| ML-KEM-768 + X25519 | Label | [Section 6.6](#sec-security) |
| ML-KEM-768 + X25519 → AES-256-GCM | Label | [Section 6.6](#sec-security) |
| Name | Column | [Section 6.6](#sec-security) |
| No single key can approve or rewrite history | Heading | [Section 6.6.2](#sec-quorum) |
| NOC | Label | [Section 6.6](#sec-security) |
| NOC receiver | Label | [Section 6.6.5](#sec-keys) |
| … of … windows | Label | [Section 6.6.5](#sec-keys) |
| Part of 5G | Column | [Section 6.6.4](#sec-risk) |
| … plan | Label | [Section 6.6.1](#sec-audit) |
| Plans and decisions are signed by whoever made them. | Label | [Section 6.6](#sec-security) |
| Post-quantum cryptography | Heading | [Section 7.3.4](#sec-g-sec) |
| Post-quantum replacement | Column | The safer method. |
| Protected today by | Column | Method used in 5G today. |
| Public key | Column | [Section 6.6.1](#sec-audit) |
| Public key fingerprint | Column | [Section 6.6.5](#sec-keys) |
| Public key size | Column | Size of the open half of the key. |
| Quantum | Label | [Section 6.6](#sec-security) |
| Quantum risk by part of 5G | Spoken name | Spoken name of the table. |
| Quantum security | Heading | [Section 6.6](#sec-security) |
| Quantum threat | Column | What a quantum computer could do. |
| Quantum-risk check | Heading | [Section 6.6.4](#sec-risk) |
| Quantum-safe | Column | [Section 6.6](#sec-security) |
| Radio encryption and integrity (NEA / NIA) | Label | [Section 6.6.4](#sec-risk) |
| Received | Column | [Section 6.6.3](#sec-link) |
| Record # | Label | [Section 6.6](#sec-security) |
| Risk | Column | [Section 6.6.4](#sec-risk) |
| Role | Column | [Section 7.3.2](#sec-g-plan) |
| Sent each time | Column | [Section 6.6.4](#sec-risk) |
| SHA3-256 chain + signatures | Label | Methods of step 5. |
| Sign + encrypt | Column | [Section 6.6](#sec-security) |
| Signature | Column | [Section 6.6](#sec-security) |
| … signatures since the API started | Label | Tooltip of Key age. |
| Signed audit records | Spoken name | Spoken name of the table. |
| Signed audit trail | Heading | [Section 6.6.1](#sec-audit) |
| Signed by | Column | [Section 6.6](#sec-security) |
| Signed by key | Column | [Section 6.6.1](#sec-audit) |
| Signing keys | Heading | [Section 6.6.5](#sec-keys) |
| Software, configuration and O&M signatures | Label | [Section 6.6.4](#sec-risk) |
| Speed (average of 50 runs) | Column | Time of the two steps. |
| Subscriber authentication (5G-AKA) | Label | [Section 6.6.4](#sec-risk) |
| Subscriber identity (SUCI) | Label | [Section 6.6.4](#sec-risk) |
| Tamper test (on a copy) | Button | [Section 6.6.1](#sec-audit) |
| Testing on a copy… | Button | The tamper test is running. |
| Time | Column | [Section 6.6.3](#sec-link) |
| Today's methods vs their replacements, measured on this computer | Heading | Heading of the benchmark. |
| Verify all signatures | Button | [Section 6.6](#sec-security) |
| Who signs | Heading | Small heading above the keys. |
| With the stolen system key | Label | Third tamper test. |
| Witness checkpoints | Label | [Section 6.6.2](#sec-quorum) |

<a id="tab-57"></a>
**Table 57. Labels: Attack lab**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| $ waiting for traffic… | Label | The log is still empty. |
| + 2-of-3 witness checkpoint | Heading | [Section 6.7](#sec-lab) |
| 0 bits against quantum | Label | Broken by a large quantum computer. |
| 0 opened | Label | No guess worked. |
| 1 signature | Label | [Section 6.7](#sec-lab) |
| 1. Shields off | Button | [Section 6.7.3](#sec-lab-ddos) |
| 100% of cases | Label | A rule that always applies. |
| 128: strong today | Label | [Section 6.7.2](#sec-anatomy) |
| 192: NIST level 3 | Label | Mark on the scale. |
| 2 of 3 different people | Label | One stolen key gives one vote. |
| 2 × ML-DSA-65 (real) | Measure | Two separate signatures. |
| 2-of-3 witness checkpoints (ML-DSA-87) | Label | Shield against a stolen system key. |
| 2. Shields on | Button | [Section 6.7.3](#sec-lab-ddos) |
| (32 bytes, never sent) | Label | Size of the key. |
| 5-minute time window | Label | Shield against old reports. |
| 64 bits: weak | Label | Mark on the scale. |
| 8 characters from 31 | Measure | How codes are made. |
| …: … (… ms) | Label | [Section 6.7.9](#sec-lab-brute) |
| …: … bytes | Label | [Section 6.7.1](#sec-walk) |
| Accepted | Label | [Section 6.7.1](#sec-walk) |
| AES-256 key for this report | Label | Used once. |
| AES-256-GCM | Label | [Section 6.7.1](#sec-walk) |
| AES-256-GCM tag | Label | [Section 6.7](#sec-lab) |
| AES-GCM | Label | [Section 6.7.1](#sec-walk) |
| AES-GCM tag | Label | [Section 6.7.1](#sec-walk) |
| AES-GCM tag wrong | Measure | The seal did not fit. |
| agents read it | Label | Step NOC. |
| Approval today | Measure | Size of two signatures. |
| Approved | Label | [Section 7.3.3](#sec-g-people) |
| Arjun | Label | [Section 6.7.10](#sec-lab-steal) |
| at the edge, no crypto | Measure | Dropped without costly work. |
| at the fastest allowed speed | Measure | Assumption for the years. |
| ATTACK | Label | [Section 6.7](#sec-lab) |
| ATTACK LAB | Label | [Section 6.7](#sec-lab) |
| attack request (sample) | Label | Red dot. Only some are drawn. |
| Attack requests | Measure | Requests sent by the bots. |
| attack requests | Heading | Requests sent by the bots. |
| Attack size | Label | [Section 6.7.3](#sec-lab-ddos) |
| Attacker | Label | [Section 6.7](#sec-lab) |
| attacker wants the NOC to see | Label | [Section 6.7.4](#sec-lab-tamper) |
| Attacker's guesses | Field | [Section 6.7.9](#sec-lab-brute) |
| Attacker's own ML-DSA-65 key | Label | Fingerprint of a key that is not registered. |
| Attacker's value | Spoken name | [Section 6.7.4](#sec-lab-tamper) |
| Attacking… | Button | [Section 6.7.3](#sec-lab-ddos) |
| Attacks | Spoken name | [Section 6.7](#sec-lab) |
| Average wait of a tower report | Label | Delay at the gateway. |
| Back | Button | [Section 6.7.1](#sec-walk) |
| Before (readable) | Label | Text before encryption. |
| Big quantum computer runs Shor's algorithm | Label | What would break X25519. |
| … billion | Label | [Section 6.7.9](#sec-lab-brute) |
| … bits | Label | [Section 6.7.1](#sec-walk) |
| bits changed | Label | How many bits of the fingerprint differ. |
| Blocked | Label | [Appendix B](#sec-status-inventory) |
| Both parts bound into the key | Label | Removing one breaks the seal. |
| Bots | Field | [Section 6.7.2](#sec-anatomy) |
| broken by quantum | Label | [Section 6.7.2](#sec-anatomy) |
| Caught | Label | [Appendix B](#sec-status-inventory) |
| Change a record | Heading | [Section 6.7.11](#sec-lab-audit) |
| Change a value | Label | [Section 6.7.2](#sec-anatomy) |
| Change or delete an audit record | Label | Text on the Rewrite history card. |
| Check it is new | Label | [Section 6.7](#sec-lab) |
| Check the signature | Label | [Section 6.7](#sec-lab) |
| Code length | Label | About 40 bits, the weakest part. |
| DDoS flood | Label | [Section 6.7.2](#sec-anatomy) |
| Delete the newest record | Heading | [Section 6.7.11](#sec-lab-audit) |
| Detected | Label | [Section 6.7.2](#sec-anatomy) |
| Downgrade | Label | [Section 6.7.2](#sec-anatomy) |
| Dropped: server full | Measure | Lost because the queue was full. |
| Duty engineer | Label | [Section 4.3.9](#sec-w9) |
| Ed25519 (used today, for comparison) | Label | 0 bits against a quantum computer. |
| Edit a KPI to hide a problem | Label | Text on the Change a value card. |
| Encrypt | Label | [Section 6.7.1](#sec-walk) |
| Encrypted bytes on the cable | Label | What a listener could read. |
| Encrypted report + signature | Label | Largest part of the envelope. |
| every check and its time | Button | [Section 6.7.2](#sec-anatomy) |
| Every extra bit doubles the work. | Label | How to read the scale. |
| Everything inside is exposed | Label | All 15 values are readable. |
| Fake files believed | Label | Always 0 in both runs. |
| Fake tower | Label | [Section 6.7.2](#sec-anatomy) |
| Fingerprint | Label | [Section 6.7.1](#sec-walk) |
| Fooled | Label | [Section 6.7.11](#sec-lab-audit) |
| Force the weaker, old lock | Label | Text on the Downgrade card. |
| Group list signature | Measure | Size of the root signature. |
| Guess the code | Label | [Section 6.7](#sec-lab) |
| Guesses allowed | Measure | 5 per 60 seconds. |
| Harvest now, decrypt later | Label | [Section 6.7.2](#sec-anatomy) |
| Healthy | Label | [Section 6.7.5](#sec-lab-replay) |
| Hide | Button | [Section 6.7.4](#sec-lab-tamper) |
| HKDF | Label | [Section 6.7.1](#sec-walk) |
| HKDF mixes both | Label | Makes one key. |
| Honest weak point | Label | [Section 6.7.2](#sec-anatomy) |
| How a report is locked, step by step | Heading | [Section 6.7.1](#sec-walk) |
| How strong is each shield? | Heading | Heading of the strength card. |
| Hybrid lock: ML-KEM-768 + X25519 | Heading | The method used by this project. |
| Hybrid-only policy | Label | The old format is refused. |
| Hybrid: both together | Label | Safe while one method holds. |
| junk bytes | Measure | Not a report at all. |
| Kavya | Label | [Section 6.7.10](#sec-lab-steal) |
| Key registered for | Label | [Section 6.7.6](#sec-lab-fake) |
| Key registry | Label | [Appendix J](#sec-notes) |
| Large group, … of …: 1 combined signature | Label | 17 of 25 signers, simulated. |
| Large group, … of …: a list | Label | 17 of 25 signers, from a research note. |
| live data untouched | Label | [Section 6.7](#sec-lab) |
| Lock a new report | Button | [Section 6.7.1](#sec-walk) |
| Lock after 5 wrong codes | Label | 60 seconds. |
| lock, signature, number | Label | Step PQC checks. |
| Locking a report… | Label | A new report is being made. |
| Locks | Label | [Section 6.7](#sec-lab) |
| … lost | Measure | [Section 6.7.2](#sec-anatomy) |
| measures 15 values | Label | Step Tower. |
| Meera | Label | [Section 6.7.10](#sec-lab-steal) |
| ML-DSA-65 | Label | [Section 7.3.4](#sec-g-sec) |
| ML-DSA-65 on every record | Label | Shield of the audit trail. |
| ML-DSA-65 on every vote | Label | Votes cannot be copied or moved. |
| ML-DSA-65 signature | Label | [Section 6.3.3](#sec-decide) |
| ML-DSA-87 root | Measure | [Section 6.7](#sec-lab) |
| ML-DSA-87 root signs the group | Label | Unknown keys are ignored. |
| ML-KEM | Label | [Section 6.7.1](#sec-walk) |
| ML-KEM + AES-GCM | Label | Methods used to open the lock. |
| ML-KEM-768 | Label | [Section 6.7.1](#sec-walk) |
| ML-KEM-768 (new, quantum-safe) | Label | First secret. |
| ML-KEM-768 + X25519 | Label | [Section 6.7](#sec-lab) |
| ML-KEM-768 capsule | Label | 1,088 bytes of the envelope. |
| New rule: 2 of 3 | Heading | Two people must sign. |
| Next | Button | [Section 6.7.1](#sec-walk) |
| Next step: merge the votes into one signature | Heading | Heading of the simulation. |
| no fake file was believed | Label | [Section 6.7.3](#sec-lab-ddos) |
| no rule broken | Label | No problem found by the model. |
| NOC | Label | [Section 6.7](#sec-lab) |
| NOC opens + checks | Label | [Section 6.6](#sec-security) |
| NOC opens it | Label | [Section 6.7.1](#sec-walk) |
| Nonce | Label | [Section 7.3.4](#sec-g-sec) |
| none lost | Measure | Every tower report arrived. |
| Not detected | Label | [Appendix B](#sec-status-inventory) |
| not in the group | Label | [Section 6.7.10](#sec-lab-steal) |
| not reached | Label | An earlier check already failed. |
| number + time | Label | What the last check compares. |
| OF | Label | [Section 6.7](#sec-lab) |
| … of … valid votes | Label | [Section 6.7.10](#sec-lab-steal) |
| Old lock: X25519 only | Heading | The older method. |
| Old rule: 1 approver | Heading | One signature was enough. |
| On the cable (what the spy sees) | Label | Text after encryption. |
| One stolen key tries to approve | Label | Text on the Steal a key card. |
| Only | Label | [Section 6.7](#sec-lab) |
| Open the lock | Label | [Section 6.7](#sec-lab) |
| OPENED in | Label | The old lock failed. |
| Own lane for towers | Label | [Section 6.7](#sec-lab) |
| own ML-DSA-65 key | Label | The attacker's key. |
| partial signature | Label | What one person would add. |
| Pause | Button | [Section 6.7.1](#sec-walk) |
| Pause animation | Button | Stops the picture. |
| … per … s | Measure | [Section 6.7.1](#sec-walk) |
| Plain bytes | Label | [Section 6.7.1](#sec-walk) |
| Play | Button | [Section 6.7.1](#sec-walk) |
| Play all steps | Button | [Section 6.7.1](#sec-walk) |
| Play animation | Button | Starts the picture. |
| Possible codes | Measure | [Section 6.7.9](#sec-lab-brute) |
| PQC | Label | [Section 6.7](#sec-lab) |
| PQC check | Label | [Section 6.7.3](#sec-lab-ddos) |
| PQC check (AES-GCM tag) | Label | Shield: 128 bits. |
| PQC checks | Label | [Section 6.7](#sec-lab) |
| Pretend to be Tokyo | Label | Text on the Fake tower card. |
| … problem | Label | [Section 6.7.4](#sec-lab-tamper) |
| public part 32 B | Label | Sent with the envelope. |
| queue max … | Measure | Longest possible queue. |
| Quick | Label | [Section 6.7](#sec-lab) |
| Quick check | Label | [Section 6.7](#sec-lab) |
| Quick format check | Label | Shield: drops junk. |
| random guesses in | Label | Tries made by the test. |
| Rate | Label | [Section 6.7](#sec-lab) |
| Rate limit | Label | [Section 6.7](#sec-lab) |
| Rate limit per address | Label | Shield: 1 request per second. |
| rate limit, quick check | Label | Step Shields. |
| real crypto checks | Label | [Section 6.7](#sec-lab) |
| real tower report | Label | Green dot. |
| Real value → attacker's value | Label | Old and new value. |
| … really is | Label | The true state of the location. |
| really is “ | Label | The true state of the location. |
| Record now, attack later | Label | Starts the harvest test. |
| Record today, break it with a quantum computer | Label | Text on the Harvest card. |
| Refused | Label | [Section 6.7.1](#sec-walk) |
| Refused by PQC check | Measure | [Section 6.7.3](#sec-lab-ddos) |
| refused: role locked | Label | Legend: not checked any more. |
| Replay | Label | [Section 6.7.2](#sec-anatomy) |
| Report | Label | [Section 6.7](#sec-lab) |
| report lost | Label | Yellow dot. |
| Report refused. | Label | [Section 6.7.1](#sec-walk) |
| requests / second | Label | Unit of the attack size. |
| Requests per bot per second | Field | Slider, 1 to 20. |
| Requests that reached the server | Label | How many needed full checks. |
| Rewrite history | Label | [Section 6.7](#sec-lab) |
| RF engineer | Label | [Section 4.3.9](#sec-w9) |
| right format? | Label | Question asked by the quick check. |
| Role of PQC | Label | [Section 6.7.2](#sec-anatomy) |
| Root key | Label | [Section 6.7.10](#sec-lab-steal) |
| rule, always applied | Label | [Section 6.7.2](#sec-anatomy) |
| Runs on a | Label | [Section 7.3.2](#sec-g-plan) |
| scrypt (slow fingerprint) | Label | Makes each guess slow. |
| See it on the Quantum security page. | Link | Link to the real trail. |
| Send an old, healthy report again | Label | Text on the Replay card. |
| Server busy with fakes | Measure | Requests served for nothing. |
| SHA3-256 | Label | [Section 6.7.1](#sec-walk) |
| SHA3-256 after the change | Label | Fingerprint of the changed report. |
| SHA3-256 chain | Label | [Section 6.7](#sec-lab) |
| SHA3-256 fingerprint | Label | [Section 6.7.1](#sec-walk) |
| SHA3-256 the tower signed | Label | Fingerprint of the real report. |
| Shields | Label | [Section 6.7](#sec-lab) |
| Shields off | Label | [Section 6.7.2](#sec-anatomy) |
| Shields on | Button | [Section 6.7.3](#sec-lab-ddos) |
| Shift manager | Label | [Section 4.3.9](#sec-w9) |
| Show | Button | [Section 6.7.2](#sec-anatomy) |
| Sign | Label | [Section 6.7](#sec-lab) |
| Signature | Label | [Section 6.7](#sec-lab) |
| Signed count only | Heading | [Section 6.6.1](#sec-audit) |
| Signed record count | Label | [Section 6.6.1](#sec-audit) |
| Signed report number | Label | Shield against replay. |
| Signs | Label | [Section 6.7](#sec-lab) |
| (simulated) | Label | [Section 6.7.10](#sec-lab-steal) |
| SIMULATION | Label | [Section 6.7.10](#sec-lab-steal) |
| Some year later | Label | Second moment. |
| Spy records the locked report | Label | First moment. |
| Start attack | Label | [Section 6.7.4](#sec-lab-tamper) |
| Start DDoS attack | Label | [Section 6.7.3](#sec-lab-ddos) |
| Steal an approver's key | Label | [Section 6.7](#sec-lab) |
| STILL LOCKED | Label | The hybrid lock held. |
| Stopped at | Label | [Section 6.7.2](#sec-anatomy) |
| Stopped by quick check | Measure | [Section 6.7.3](#sec-lab-ddos) |
| Stopped by rate limit | Measure | [Section 6.7.3](#sec-lab-ddos) |
| The attack | Label | [Section 6.7.2](#sec-anatomy) |
| The attacker | Label | [Section 6.7.2](#sec-anatomy) |
| The attacker tries to open both files | Label | Third moment. |
| The defence | Label | [Section 6.7.2](#sec-anatomy) |
| The envelope | Label | [Section 6.7.1](#sec-walk) |
| the real person with the right code | Label | Legend: last try. |
| The story | Label | [Section 6.7.2](#sec-anatomy) |
| The values | Label | [Section 6.7.1](#sec-walk) |
| Then | Label | [Section 6.7.2](#sec-anatomy) |
| Thousands of fake requests per second | Label | Text on the DDoS card. |
| Threshold ML-DSA: 1 combined signature | Label | 3,309 bytes, simulated. |
| Time for each step on this computer (milliseconds) | Label | Heading of the time bars. |
| Today | Label | [Section 6.7.1](#sec-walk) |
| Today (real): a list of 2 signatures | Label | 6,618 bytes. |
| Tokyo | Label | [Section 6.4.1](#sec-data-csv) |
| Tower | Field | [Section 6.7](#sec-lab) |
| Tower reports delivered | Measure | [Section 6.7.3](#sec-lab-ddos) |
| Tower signs | Label | [Section 6.7](#sec-lab) |
| Tower's private key | Label | [Section 6.7.1](#sec-walk) |
| Try many approver codes | Label | Text on the Guess the code card. |
| Try to break it. | Heading | [Section 5.2](#sec-routes) |
| Two secrets, one key | Label | [Section 6.7.1](#sec-walk) |
| Value | Label | [Section 6.7.1](#sec-walk) |
| Value to change | Field | [Section 6.7.4](#sec-lab-tamper) |
| Votes needed | Measure | [Section 6.7.10](#sec-lab-steal) |
| wasted work | Measure | Explains the number above. |
| Whose key is stolen? | Field | [Section 6.7.10](#sec-lab-steal) |
| With | Label | [Section 6.7](#sec-lab) |
| with … = … | Label | [Section 6.7](#sec-lab) |
| Write the report | Label | [Section 6.7.1](#sec-walk) |
| wrong code (real scrypt check, ~) | Label | Legend and time of one check. |
| X25519 (today's method) | Label | Second secret. |
| X25519 alone (today) | Label | 0 bits against a quantum computer. |
| X25519 public part | Label | 32 bytes of the envelope. |
| Years to try half | Measure | [Section 6.7.9](#sec-lab-brute) |
| ” was | Label | [Section 6.7](#sec-lab) |
| ” while | Label | [Section 6.7.9](#sec-lab-brute) |

<a id="tab-58"></a>
**Table 58. Labels: Key concepts**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| Advisory only · no real equipment changed | Label | [Section 5.4](#sec-shell-other) |
| All key concepts | Link | [Section 6.8](#sec-help) |
| Back | Spoken name | [Section 6.8](#sec-help) |
| Back to Operations | Link | [Section 6.8](#sec-help) |
| Demo CSV data · 8 locations | Label | [Section 5.4](#sec-shell-other) |
| Key concepts | Heading | [Section 6.8](#sec-help) |
| Key details | Link | [Section 5.3](#sec-helptips) |
| Learn | Label | Small heading above Key concepts. |
| Quantum is simulated on a normal computer | Label | [Section 5.4](#sec-shell-other) |
| Unknown help topic. | Label | [Section 5.2](#sec-routes) |
| What is …? | Button | [Section 6.8](#sec-help) |

<a id="tab-59"></a>
**Table 59. Labels: Project assistant**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| Ask about this project | Spoken name | [Section 6.9](#sec-assistant) |
| Ask anything about this project… | Example text | Example text in the question box. |
| Checking project knowledge… | Label | [Section 6.9](#sec-assistant) |
| Close assistant | Spoken name | [Section 6.9](#sec-assistant) |
| Close project assistant | Spoken name | Spoken name of the dark area beside the drawer. |
| Context | Label | [Section 6.9](#sec-assistant) |
| Explain the use case | Label | [Section 6.9](#sec-assistant) |
| Grounded in project files | Label | [Section 6.9](#sec-assistant) |
| How are incidents detected? | Label | [Section 6.9](#sec-assistant) |
| How do I run the project? | Label | [Section 6.9](#sec-assistant) |
| Is the telemetry live? | Label | [Section 6.9](#sec-assistant) |
| KPI row | Label | Would name a selected row. The page never sends one. |
| Project assistant | Heading | [Section 6.9](#sec-assistant) |
| Project facts only · AI can still make mistakes | Label | Reminder under the box. |
| Project knowledge | Label | [Section 6.9](#sec-assistant) |
| Send question | Spoken name | [Section 6.9](#sec-assistant) |
| Sources () | Opens details | [Section 6.9](#sec-assistant) |
| TRY ASKING | Label | [Section 6.9](#sec-assistant) |
| Where is AI used, and which model powers it? | Label | [Section 6.9](#sec-assistant) |
| Your question | Spoken name | [Section 6.9](#sec-assistant) |

<a id="tab-60"></a>
**Table 60. Labels: KPI names**

| Label | Kind | Meaning, or where it is explained |
|---|---|---|
| Battery | Label | [Section 7.1](#sec-kpis) |
| Congestion | Label | [Section 7.1](#sec-kpis) |
| Connected time | Label | [Section 7.1](#sec-kpis) |
| Data | Label | [Section 7.1](#sec-kpis) |
| Data used | Label | [Section 7.1](#sec-kpis) |
| DataUsed | Label | [Section 7.1](#sec-kpis) |
| Delay | Label | [Section 7.1](#sec-kpis) |
| Download | Label | [Section 7.1](#sec-kpis) |
| Download speed | Label | [Section 7.1](#sec-kpis) |
| Dropped | Label | [Section 7.1](#sec-kpis) |
| Dropped connections | Label | [Section 7.1](#sec-kpis) |
| Duration | Label | [Section 7.1](#sec-kpis) |
| Handovers | Label | [Section 7.1](#sec-kpis) |
| Internet ping | Label | [Section 7.1](#sec-kpis) |
| Jitter | Label | [Section 7.1](#sec-kpis) |
| Latency | Label | [Section 7.1](#sec-kpis) |
| Load | Label | [Section 8.5](#sec-actions) |
| MB | Label | [Section 7.1](#sec-kpis) |
| Mbps | Label | [Section 7.1](#sec-kpis) |
| Phone battery | Label | [Section 7.1](#sec-kpis) |
| Phone temperature | Label | [Section 7.1](#sec-kpis) |
| Ping | Label | [Section 7.1](#sec-kpis) |
| Signal | Label | [Section 7.1](#sec-kpis) |
| Signal strength | Label | [Section 7.1](#sec-kpis) |
| Temperature | Label | [Section 7.1](#sec-kpis) |
| Time | Label | [Section 7.1](#sec-kpis) |
| Upload | Label | [Section 7.1](#sec-kpis) |
| Upload speed | Label | [Section 7.1](#sec-kpis) |
| Video | Label | [Section 7.1](#sec-kpis) |
| Video quality | Label | [Section 7.1](#sec-kpis) |
| Voice over 5G | Label | [Section 7.1](#sec-kpis) |
| VoNR | Label | [Section 7.1](#sec-kpis) |

<a id="sec-status-inventory"></a>

## Appendix B. Status and badge inventory

<a id="tab-61"></a>
**Table 61. Incident status (from the server) and its label**

| Code value | Label | Meaning |
|---|---|---|
| `analyzing` | Analyzing | Agents are working |
| `awaiting_approval` | Awaiting approval | A person must decide |
| `approved` | Approved · assigned | Accepted by a person or by policy |
| `in_progress` | In progress | The engineer has started |
| `resolved` | Resolved | The engineer has finished |
| `rejected` | Rejected | No work will be done |
| `error` | Error | The agent workflow failed |

<a id="tab-62"></a>
**Table 62. Stage status on the progress list**

| Code value | Label |
|---|---|
| `pending` | Not started |
| `running` | Working… |
| `done` | Done |
| `ai_unavailable` | Done (AI unavailable, rule-based used) |
| `waiting` | Waiting for a person |
| `skipped` | Not needed |
| `error` | Error |

<a id="tab-63"></a>
**Table 63. Severity and location state**

| Label | Where | Meaning |
|---|---|---|
| High severity | Incidents | Needs 2 of 3 signed votes |
| Medium severity | Incidents | One approver, or policy for a low-risk plan |
| Low · predicted | Incidents | Only a forecast |
| Healthy | Everywhere | No problem |
| Issue, May get worse, No data yet | Location health | Incident, predicted, nothing processed |
| Issue, At risk, No data | Locations at a glance, secure link | The same three states with shorter words |
| Incident, Waiting | Live home | Incident; predicted or no data |
| Serious, Unusual, Normal | Live telemetry | High, medium and healthy by the anomaly model |
| Critical, Degraded, Event | Alarms & events | High severity or error; other severity or AI unavailable; normal work |

<a id="tab-64"></a>
**Table 64. Badges and result labels**

| Badge | Meaning |
|---|---|
| Decided by AI | The AI's severity was used |
| AI + safety check | The anomaly model raised the AI's answer to high |
| Anomaly model · AI unavailable | The model decided alone |
| Written by AI / Rule-based (AI unavailable) | Who wrote this card |
| Best / Recommended / Best: AI solution / Best: Quantum solution | The recommended plan |
| processed | The file was used by the dashboard |
| Source rows, Averaged, Scenario data, Scenario data · averaged | Kind of table |
| PLAYING, Paused, All files played | Schedule |
| Streaming, Connecting…, Reconnecting…, Paused | Live telemetry |
| Signed & verified, Check failed | Last file |
| intact, refused | One transfer |
| signed, missing, not signed yet | Votes and witnesses |
| quantum-safe, broken by quantum, rule, always applied | Strength card |
| Accepted, Blocked, Stopped at: … | Attack attempt |
| Approved, Refused, Detected, Not detected, Fooled, Caught | Results in the key and history attacks |
| Found the exact best, …% short of the best | Quantum solver |
| reroute, capacity, shaping | Kind of routing advice |
| low, medium, high | Risk of an action, confidence, or 5G risk, depending on the place |

<a id="sec-app-roles"></a>

## Appendix C. Role and permission matrix

<a id="tab-65"></a>
**Table 65. Permissions by role**

| Role | Approve, change or reject: not high | Approve: high | Change or reject: high | Work update | Start over, IBM run |
|---|---|---|---|---|---|
| NOC Shift Manager | yes | 1 vote | yes | any incident | yes |
| Duty Network Engineer | yes | 1 vote | yes | only if assigned | yes |
| RF Optimisation Engineer | no | 1 vote | yes | only if assigned | yes |
| Transport / Backhaul Engineer | no | no | no | only if assigned | yes |
| Capacity Planning Engineer | no | no | no | only if assigned | yes |
| NOC Engineer | no | no | no | only if assigned | yes |
| Field Operations Engineer | no | no | no | only if assigned | yes |
| Not signed in | no | no | no | no | no |

Everyone, also without sign-in, can read all pages, process files, change the schedule, verify, and run planners, lab tests and Qiskit simulator runs.

<a id="sec-app-api"></a>

## Appendix D. API endpoint inventory

This list was made from the route decorators in `api/` and compared with every API path in the frontend.

<a id="tab-66"></a>
**Table 66. Every endpoint in the API**

| Method and path | Defined in | Used by (frontend file and line) |
|---|---|---|
| `GET /api/lab/towers` | `lab_routes.py:41` | `AttackLab.jsx:955` |
| `POST /api/lab/encrypt` | `lab_routes.py:46` | `LabVisuals.jsx:251` |
| `POST /api/lab/ddos` | `lab_routes.py:51` | `AttackLab.jsx:374` |
| `POST /api/lab/tamper` | `lab_routes.py:59` | `AttackLab.jsx:511` |
| `POST /api/lab/replay` | `lab_routes.py:64` | `AttackLab.jsx:582` |
| `POST /api/lab/impersonate` | `lab_routes.py:69` | `AttackLab.jsx:626` |
| `POST /api/lab/harvest` | `lab_routes.py:74` | `AttackLab.jsx:656` |
| `POST /api/lab/downgrade` | `lab_routes.py:79` | `AttackLab.jsx:704` |
| `POST /api/lab/steal-key` | `lab_routes.py:88` | `AttackLab.jsx:818` |
| `POST /api/lab/brute-force` | `lab_routes.py:93` | `AttackLab.jsx:731` |
| `GET /api/kpis` | `live_routes.py:16` | `kpi.js:36` |
| `GET /api/live` | `live_routes.py:26` | `LiveTelemetry.jsx:25` |
| `GET /api/towers` | `main.py:60` | `TowerDataPage.jsx:54`, `TowerDataPage.jsx:178`, `NetworkPlanning.jsx:601` |
| `POST /api/chat` | `main.py:72` | `ProjectAssistant.jsx:39` |
| `GET /api/towers/{id}/snapshot` | `main.py:108` | `TowerDataPage.jsx:58` |
| `GET /api/towers/{id}/forecast` | `main.py:150` | not used by the dashboard |
| `GET /api/network/scenarios` | `network_routes.py:33` | `TowerDataPage.jsx:177`, `NetworkPlanning.jsx:600` |
| `GET /api/network/scenarios/{id}` | `network_routes.py:51` | `TowerDataPage.jsx:183`, `ScenarioVisuals.jsx:130` |
| `GET /api/network/topology` | `network_routes.py:65` | `NetworkPlanning.jsx:153` |
| `GET /api/network/routing` | `network_routes.py:84` | `NetworkPlanning.jsx:156`, `ScenarioVisuals.jsx:129` |
| `GET /api/network/placement` | `network_routes.py:94` | `NetworkPlanning.jsx:310`, `ScenarioVisuals.jsx:129` |
| `GET /api/network/spectrum` | `network_routes.py:113` | `NetworkPlanning.jsx:476`, `ScenarioVisuals.jsx:130` |
| `GET /api/ops/status` | `operations_routes.py:62` | `App.jsx:109` |
| `POST /api/ops/batches/next` | `operations_routes.py:67` | `OperationsDashboard.jsx:116` |
| `POST /api/ops/schedule` | `operations_routes.py:78` | `OperationsDashboard.jsx:37`, `OperationsDashboard.jsx:49`, `OperationsDashboard.jsx:129` |
| `POST /api/ops/reset` | `operations_routes.py:84` | `OperationsDashboard.jsx:119` |
| `GET /api/ops/incidents` | `operations_routes.py:93` | `ApprovalsPage.jsx:228`, `Home.jsx:286`, `OperationsDashboard.jsx:255` |
| `GET /api/ops/incidents/{id}` | `operations_routes.py:102` | `ApprovalsPage.jsx:111`, `ApprovalsPage.jsx:217`, `OperationsDashboard.jsx:247` |
| `POST /api/ops/incidents/{id}/decision` | `operations_routes.py:110` | `ApprovalsPage.jsx:62` |
| `POST /api/ops/incidents/{id}/work` | `operations_routes.py:125` | `ApprovalsPage.jsx:145` |
| `GET /api/ops/team` | `operations_routes.py:138` | `ApprovalsPage.jsx:229` |
| `GET /api/ops/events` | `operations_routes.py:143` | `Home.jsx:287`, `OperationsDashboard.jsx:222`, `OperationsDashboard.jsx:256` |
| `GET /api/ops/agents` | `operations_routes.py:148` | `Home.jsx:288` |
| `GET /api/ops/actions` | `operations_routes.py:153` | not used by the dashboard |
| `GET /api/ops/batches` | `operations_routes.py:169` | `TowerDataPage.jsx:111` |
| `GET /api/ops/batches/{file}` | `operations_routes.py:178` | `TowerDataPage.jsx:115` |
| `GET /api/qiskit/status` | `qiskit_routes.py:22` | `QiskitCard.jsx:64` |
| `GET /api/qiskit/incidents/{id}/runs` | `qiskit_routes.py:34` | `QiskitCard.jsx:65`, `QiskitCard.jsx:78` |
| `POST /api/qiskit/incidents/{id}/runs` | `qiskit_routes.py:41` | `QiskitCard.jsx:65`, `QiskitCard.jsx:78` |
| `POST /api/security/login` | `security_routes.py:21` | `SignIn.jsx:34` |
| `GET /api/security/keys` | `security_routes.py:29` | `SecurityPage.jsx:170` |
| `GET /api/security/quorum` | `security_routes.py:53` | `SecurityPage.jsx:133` |
| `GET /api/security/audit` | `security_routes.py:67` | `SecurityPage.jsx:59` |
| `POST /api/security/audit/verify` | `security_routes.py:73` | `SecurityPage.jsx:66` |
| `POST /api/security/audit/tamper-test` | `security_routes.py:78` | `AttackLab.jsx:884`, `SecurityPage.jsx:66` |
| `GET /api/security/link` | `security_routes.py:83` | `SecurityPage.jsx:194` |
| `GET /api/security/benchmark` | `security_routes.py:94` | `SecurityPage.jsx:223` |

<a id="sec-app-agents"></a>

## Appendix E. Agent and pipeline inventory

<a id="tab-67"></a>
**Table 67. The eleven agents shown on Live home**

| Agent | Uses AI | Part of | Without AI | Source |
|---|---|---|---|---|
| IngestAgent | no | Incident pipeline | same result | `agents/batch_source.py:126` |
| DetectionAgent | yes | Incident pipeline | Anomaly model decides | `agents/detection_agent.py:194` |
| AnalyzerAgent | yes | Incident pipeline | Cause rules by KPI group, low confidence | `agents/analyzer_agent.py:86` |
| OptimizerAgent | yes | Incident pipeline | Greedy plan | `agents/optimizer_agent.py:90` |
| QuantumAgent | no | Incident pipeline | same result | `agents/quantum_agent.py:96` |
| ComparisonAgent | no | Incident pipeline | same result | `agents/comparison_agent.py:178` |
| ReviewerAgent | yes | Incident pipeline | Five rule checks only | `agents/reviewer_agent.py:99` |
| BriefAgent | yes | Incident pipeline | Fixed sentences from the data | `agents/brief_agent.py:129` |
| RoutingAgent | no | Network planning | same result | `agents/routing_agent.py:507` |
| PlacementAgent | no | Network planning | same result | `agents/placement_agent.py:479` |
| SpectrumAgent | no | Network planning | same result | `agents/spectrum_agent.py:562` |

**ForecastAgent** (`agents/forecast_agent.py`) exists as an agent class, but the dashboard uses its forecast function inside DetectionAgent, so it is not in the agent list on **Live home**.

<a id="sec-app-files"></a>

## Appendix F. File and module map

<a id="tab-68"></a>
**Table 68. Modules**

| File | Responsibility |
|---|---|
| `frontend/src/App.jsx` | Shell, menu, addresses |
| `frontend/src/api.js` | API calls, sign-in memory, status and role names |
| `frontend/src/kpi.js` | KPI names, units, limits |
| `frontend/src/theme.jsx` | Light and dark switch |
| `frontend/src/ui.jsx` | Page header, honest labels, scrolling tables |
| `frontend/src/home/Home.jsx` | Live home |
| `frontend/src/home/Tower3D.jsx` | 3D tower drawing |
| `frontend/src/ops/OperationsDashboard.jsx` | Operations page |
| `frontend/src/ops/LiveTelemetry.jsx` | Live tiles and chart |
| `frontend/src/ops/live.jsx` | Glance list, link diagram, events |
| `frontend/src/ops/IncidentParts.jsx` | Incident cards |
| `frontend/src/ops/IncidentVisuals.jsx` | Pictures in the cards |
| `frontend/src/ops/QiskitCard.jsx` | Qiskit runs |
| `frontend/src/approvals/ApprovalsPage.jsx` | Queue, decision, work, history |
| `frontend/src/approvals/SignIn.jsx` | Sign-in |
| `frontend/src/data/TowerDataPage.jsx` | Three data views |
| `frontend/src/network/PlanningIntro.jsx` | Planning introduction |
| `frontend/src/network/NetworkPlanning.jsx` | Three planning tools |
| `frontend/src/network/ScenarioVisuals.jsx` | Scenario cards and charts |
| `frontend/src/network/QuantumPanel.jsx` | Quantum answer for planning |
| `frontend/src/network/planningData.js` | Data loading for planning |
| `frontend/src/security/SecurityPage.jsx` | Quantum security |
| `frontend/src/security/AttackLab.jsx` | Nine attacks |
| `frontend/src/security/LabVisuals.jsx` | Walkthrough and strength cards |
| `frontend/src/help/Help.jsx` | Tooltips and topic pages |
| `frontend/src/help/helpContent.js` | Text of the help topics |
| `frontend/src/ProjectAssistant.jsx` | Chat drawer |
| `api/main.py` | App setup, locations, chat |
| `api/operations_routes.py` | Files, incidents, decisions |
| `api/network_routes.py` | Planning |
| `api/security_routes.py` | Sign-in, audit, keys |
| `api/lab_routes.py` | Attack lab |
| `api/live_routes.py` | Live stream and limits |
| `api/qiskit_routes.py` | Qiskit runs |
| `api/approver_auth.py` | Checks role and code |
| `api/project_assistant.py` | Finds facts and answers |
| `api/data_sources.py` | The 8 locations |
| `agents/operations.py` | Coordinator of the workflow |
| `agents/graph_agent.py` | Order of the incident agents |
| `agents/base.py` | Common agent rules, AI calls |
| `agents/kpi_catalog.py` | KPI definitions |
| `agents/kpi_model.py` | Anomaly model |
| `agents/forecast_agent.py` | Forecasts |
| `agents/live_stream.py` | Simulated readings |
| `agents/action_plan.py` | Actions and score |
| `agents/quantum_engine.py` | BF-DCQO and QAOA |
| `agents/quantum_planning.py` | Shared quantum result for planning |
| `agents/qiskit_backend.py` | Qiskit and IBM runs |
| `agents/network_model.py` | Layout and scenarios |
| `agents/pq_crypto.py` | Keys, signatures, envelope, codes |
| `agents/tower_link.py` | Tower signatures |
| `agents/audit_trail.py` | Signed records |
| `agents/quorum.py` | 2-of-3 votes, witnesses |
| `agents/attack_lab.py` | Attack tests |
| `config/settings.py` | AI provider |
| `config/list_models.py` | Lists models |
| `scripts/import_kpi_workbooks.py` | Builds data files and model |
| `scripts/make_scenarios.py` | Builds scenario files |
| `run.py` | Starts the API |

<a id="sec-app-trace"></a>

## Appendix G. Source traceability matrix

Each item was searched in the source while this manual was built. The build stops if the text is no longer found, so *yes* means that the line exists in the version described here.

<a id="tab-69"></a>
**Table 69. Traceability of items to source, section and figure**

| Item | Source | Manual section | Figure | Verified |
|---|---|---|---|---|
| Route list | `App.jsx:20` | [Section 5.2](#sec-routes) | none | yes |
| Shell, menu and pending count | `App.jsx:65` | [Section 5.1](#sec-frame) | [Figure 8](#fig-shell) | yes |
| API connection states | `App.jsx:59` | [Section 5.1](#sec-frame) | [Figure 108](#fig-state-down) | yes |
| Error banner | `App.jsx:135` | [Section 5.4](#sec-shell-other) | [Figure 108](#fig-state-down) | yes |
| Theme switch | `theme.jsx:35` | [Section 5.1](#sec-frame) | [Figure 8](#fig-shell) | yes |
| Phone menu | `App.jsx:125` | [Section 6.10](#sec-narrow) | [Figure 106](#fig-mob-menu) | yes |
| Help tooltip | `help/Help.jsx:5` | [Section 5.3](#sec-helptips) | [Figure 9](#fig-tooltip) | yes |
| Live home introduction | `home/Home.jsx:330` | [Section 6.1](#sec-home) | [Figure 10](#fig-home-hero) | yes |
| 3D tower | `home/Tower3D.jsx:55` | [Section 6.1](#sec-home) | [Figure 12](#fig-home-tower) | yes |
| Agent and quantum panels | `home/Home.jsx:165` | [Section 6.1](#sec-home) | [Figure 13](#fig-home-minds) | yes |
| Lock panel | `home/Home.jsx:244` | [Section 6.1](#sec-home) | [Figure 14](#fig-home-lock) | yes |
| Automatic Fast demo | `ops/OperationsDashboard.jsx:32` | [Section 3.6](#sec-demo) | none | yes |
| Play / Pause | `ops/OperationsDashboard.jsx:42` | [Section 6.2.1](#sec-ops-header) | [Figure 15](#fig-ops-header) | yes |
| Summary strip | `ops/OperationsDashboard.jsx:81` | [Section 6.2.1](#sec-ops-header) | [Figure 15](#fig-ops-header) | yes |
| Live telemetry | `ops/LiveTelemetry.jsx:125` | [Section 6.2.2](#sec-ops-live) | [Figure 16](#fig-ops-live) | yes |
| Unusualness list | `ops/live.jsx:100` | [Section 6.2.3](#sec-ops-glance) | [Figure 17](#fig-ops-glance) | yes |
| Link diagram | `ops/live.jsx:47` | [Section 6.2.3](#sec-ops-glance) | [Figure 17](#fig-ops-glance) | yes |
| Alarms & events | `ops/live.jsx:128` | [Section 6.2.4](#sec-ops-feed) | [Figure 18](#fig-ops-feed) | yes |
| Location health | `ops/OperationsDashboard.jsx:154` | [Section 6.2.5](#sec-ops-cards) | [Figure 19](#fig-ops-cards) | yes |
| Incident list | `ops/OperationsDashboard.jsx:200` | [Section 6.2.6](#sec-ops-list) | [Figure 20](#fig-ops-list) | yes |
| Progress list | `ops/IncidentParts.jsx:62` | [Section 6.2.7](#sec-ops-timeline) | [Figure 21](#fig-ops-timeline) | yes |
| Card 1 | `ops/IncidentParts.jsx:88` | [Section 6.2.8](#sec-card1) | [Figure 22](#fig-inc-detection) | yes |
| Card 2 | `ops/IncidentParts.jsx:138` | [Section 6.2.9](#sec-card2) | [Figure 23](#fig-inc-cause) | yes |
| Card 3 | `ops/IncidentParts.jsx:212` | [Section 6.2.10](#sec-card3) | [Figure 24](#fig-inc-plans) | yes |
| Card 4 | `ops/IncidentParts.jsx:271` | [Section 6.2.12](#sec-card4) | [Figure 29](#fig-inc-compare) | yes |
| Card 5 | `ops/IncidentParts.jsx:304` | [Section 6.2.13](#sec-card56) | [Figure 31](#fig-inc-review) | yes |
| Card 6 | `ops/IncidentParts.jsx:328` | [Section 6.2.13](#sec-card56) | [Figure 32](#fig-inc-decision) | yes |
| Card 7 | `ops/IncidentParts.jsx:359` | [Section 6.2.14](#sec-card7) | [Figure 33](#fig-inc-brief) | yes |
| Qiskit card | `ops/QiskitCard.jsx:63` | [Section 6.2.11](#sec-qiskit) | [Figure 27](#fig-inc-qiskit) | yes |
| Load network data | `ops/OperationsDashboard.jsx:98` | [Section 6.2.15](#sec-ops-controls) | [Figure 35](#fig-ops-controls) | yes |
| Activity log | `ops/OperationsDashboard.jsx:221` | [Section 6.2.16](#sec-ops-log) | [Figure 36](#fig-ops-log) | yes |
| Sign-in form | `approvals/SignIn.jsx:12` | [Section 6.3.1](#sec-signin) | [Figure 37](#fig-appr-queue) | yes |
| Decision form | `approvals/ApprovalsPage.jsx:41` | [Section 6.3.3](#sec-decide) | [Figure 39](#fig-appr-decide) | yes |
| Vote box | `approvals/ApprovalsPage.jsx:13` | [Section 6.3.3](#sec-decide) | [Figure 40](#fig-appr-vote1) | yes |
| Work tracker | `approvals/ApprovalsPage.jsx:135` | [Section 6.3.4](#sec-work) | [Figure 43](#fig-appr-work) | yes |
| Decision history | `approvals/ApprovalsPage.jsx:192` | [Section 6.3.4](#sec-work) | [Figure 44](#fig-appr-after) | yes |
| Location CSV view | `data/TowerDataPage.jsx:53` | [Section 6.4.1](#sec-data-csv) | [Figure 45](#fig-data-csv) | yes |
| Capture file view | `data/TowerDataPage.jsx:110` | [Section 6.4.2](#sec-data-files) | [Figure 48](#fig-data-files) | yes |
| Scenario file view | `data/TowerDataPage.jsx:176` | [Section 6.4.3](#sec-data-scenarios) | [Figure 49](#fig-data-scenarios) | yes |
| Scenario cards | `network/ScenarioVisuals.jsx:14` | [Section 6.5.1](#sec-plan-scenarios) | [Figure 52](#fig-plan-flood) | yes |
| Results at a glance | `network/ScenarioVisuals.jsx:140` | [Section 6.5.1](#sec-plan-scenarios) | [Figure 52](#fig-plan-flood) | yes |
| Routing tool | `network/NetworkPlanning.jsx:150` | [Section 6.5.2](#sec-routing) | [Figure 57](#fig-plan-routing) | yes |
| Placement tool | `network/NetworkPlanning.jsx:302` | [Section 6.5.3](#sec-placement) | [Figure 60](#fig-plan-placement) | yes |
| Spectrum tool | `network/NetworkPlanning.jsx:467` | [Section 6.5.4](#sec-spectrum) | [Figure 61](#fig-plan-spectrum) | yes |
| Quantum answer | `network/QuantumPanel.jsx:80` | [Section 6.5.5](#sec-quantum-panel) | [Figure 63](#fig-plan-quantum) | yes |
| Audit trail panel | `security/SecurityPage.jsx:58` | [Section 6.6.1](#sec-audit) | [Figure 67](#fig-sec-audit) | yes |
| Group and witnesses | `security/SecurityPage.jsx:132` | [Section 6.6.2](#sec-quorum) | [Figure 71](#fig-sec-group) | yes |
| Tower link table | `security/SecurityPage.jsx:193` | [Section 6.6.3](#sec-link) | [Figure 72](#fig-sec-link) | yes |
| Risk check and benchmark | `security/SecurityPage.jsx:222` | [Section 6.6.4](#sec-risk) | [Figure 73](#fig-sec-risk) | yes |
| Signing keys | `security/SecurityPage.jsx:169` | [Section 6.6.5](#sec-keys) | [Figure 75](#fig-sec-keys) | yes |
| Walkthrough | `security/LabVisuals.jsx:241` | [Section 6.7.1](#sec-walk) | [Figure 78](#fig-lab-walk) | yes |
| Strength cards | `security/LabVisuals.jsx:381` | [Section 6.7.2](#sec-anatomy) | [Figure 87](#fig-lab-anatomy) | yes |
| Attack: DDoS | `agents/attack_lab.py:687` | [Section 6.7.3](#sec-lab-ddos) | [Figure 88](#fig-lab-ddos-off) | yes |
| Attack: change a value | `agents/attack_lab.py:305` | [Section 6.7.4](#sec-lab-tamper) | [Figure 90](#fig-lab-tamper) | yes |
| Attack: replay | `agents/attack_lab.py:353` | [Section 6.7.5](#sec-lab-replay) | [Figure 92](#fig-lab-replay) | yes |
| Attack: fake tower | `agents/attack_lab.py:374` | [Section 6.7.6](#sec-lab-fake) | [Figure 93](#fig-lab-fake) | yes |
| Attack: harvest | `agents/attack_lab.py:390` | [Section 6.7.7](#sec-lab-harvest) | [Figure 94](#fig-lab-harvest) | yes |
| Attack: downgrade | `agents/attack_lab.py:426` | [Section 6.7.8](#sec-lab-downgrade) | [Figure 95](#fig-lab-downgrade) | yes |
| Attack: guess the code | `agents/attack_lab.py:443` | [Section 6.7.9](#sec-lab-brute) | [Figure 96](#fig-lab-brute) | yes |
| Attack: steal a key | `agents/attack_lab.py:484` | [Section 6.7.10](#sec-lab-steal) | [Figure 97](#fig-lab-steal) | yes |
| Attack: rewrite history | `agents/audit_trail.py:210` | [Section 6.7.11](#sec-lab-audit) | [Figure 99](#fig-lab-audit) | yes |
| Flood limits | `agents/attack_lab.py:561` | [Section 6.7.3](#sec-lab-ddos) | none | yes |
| Report age limit | `agents/attack_lab.py:54` | [Section 6.7.5](#sec-lab-replay) | none | yes |
| Help topic: kpi-analysis | `help/helpContent.js:2` | [Section 6.8](#sec-help) | [Figure 100](#fig-help-index) | yes |
| Help topic: ai-and-model | `help/helpContent.js:33` | [Section 6.8](#sec-help) | [Figure 100](#fig-help-index) | yes |
| Help topic: quantum-optimizer | `help/helpContent.js:55` | [Section 6.8](#sec-help) | [Figure 100](#fig-help-index) | yes |
| Help topic: post-quantum-crypto | `help/helpContent.js:80` | [Section 6.8](#sec-help) | [Figure 100](#fig-help-index) | yes |
| Help topic: network-planning | `help/helpContent.js:102` | [Section 6.8](#sec-help) | [Figure 100](#fig-help-index) | yes |
| Assistant drawer | `ProjectAssistant.jsx:55` | [Section 6.9](#sec-assistant) | [Figure 102](#fig-chat-open) | yes |
| Assistant fact search | `api/project_assistant.py:148` | [Section 6.9](#sec-assistant) | [Figure 104](#fig-chat-answer) | yes |
| Nine stages | `agents/operations.py:61` | [Section 4.2](#sec-stages) | none | yes |
| Agent order | `agents/graph_agent.py:92` | [Section 4.2](#sec-stages) | [Figure 3](#fig-pipeline) | yes |
| Schedule times | `agents/operations.py:53` | [Section 6.2.15](#sec-ops-controls) | none | yes |
| Approval route | `agents/optimizer_agent.py:78` | [Section 4.3.9](#sec-w9) | none | yes |
| Owner choice | `agents/optimizer_agent.py:71` | [Section 4.3.11](#sec-w11) | none | yes |
| Permission check | `agents/operations.py:432` | [Section 6.3.2](#sec-permissions) | none | yes |
| Vote rules | `agents/operations.py:534` | [Section 6.3.3](#sec-decide) | [Figure 40](#fig-appr-vote1) | yes |
| Plan still matches | `agents/operations.py:424` | [Section 6.3.3](#sec-decide) | none | yes |
| Work status rules | `agents/operations.py:617` | [Section 6.3.4](#sec-work) | [Figure 5](#fig-lifecycle) | yes |
| Start over | `agents/operations.py:211` | [Section 6.2.15](#sec-ops-controls) | none | yes |
| KPI definitions | `agents/kpi_catalog.py:25` | [Section 7.1](#sec-kpis) | none | yes |
| Learned limit, 80 and 95 rules | `agents/kpi_model.py:29` | [Section 8.3](#sec-detection-rules) | [Figure 4](#fig-detection) | yes |
| AI safety checks | `agents/detection_agent.py:120` | [Section 8.3](#sec-detection-rules) | [Figure 4](#fig-detection) | yes |
| Severity weight | `agents/detection_agent.py:96` | [Section 8.3](#sec-detection-rules) | none | yes |
| Forecast rule | `agents/forecast_agent.py:29` | [Section 8.4](#sec-forecast-rules) | none | yes |
| Action catalog | `agents/action_plan.py:51` | [Section 8.5](#sec-actions) | none | yes |
| Conflicts | `agents/action_plan.py:64` | [Section 8.6](#sec-score) | none | yes |
| Plan score | `agents/action_plan.py:103` | [Section 8.6](#sec-score) | none | yes |
| Tie rule | `agents/comparison_agent.py:19` | [Section 8.7](#sec-compare-rules) | none | yes |
| Reviewer checks | `agents/reviewer_agent.py:57` | [Section 6.2.13](#sec-card56) | none | yes |
| BF-DCQO settings | `agents/quantum_engine.py:51` | [Section 8.8](#sec-quantum-rules) | none | yes |
| Shots for 99% | `agents/qiskit_backend.py:216` | [Section 8.8](#sec-quantum-rules) | none | yes |
| Link delay | `agents/network_model.py:44` | [Section 8.9](#sec-plan-rules) | none | yes |
| Waiting time | `agents/routing_agent.py:371` | [Section 8.9](#sec-plan-rules) | none | yes |
| Site reach | `agents/network_model.py:163` | [Section 8.9](#sec-plan-rules) | none | yes |
| Coverage target 80% | `agents/placement_agent.py:202` | [Section 6.5.3](#sec-placement) | none | yes |
| Cell speed | `agents/spectrum_agent.py:45` | [Section 8.9](#sec-plan-rules) | none | yes |
| File signing by towers | `agents/tower_link.py:59` | [Section 6.6](#sec-security) | [Figure 66](#fig-link) | yes |
| File sealing | `agents/pq_crypto.py:244` | [Section 6.6](#sec-security) | [Figure 66](#fig-link) | yes |
| Code check and lock | `agents/pq_crypto.py:49` | [Section 6.3.1](#sec-signin) | none | yes |
| Audit verification | `agents/audit_trail.py:181` | [Section 6.6.1](#sec-audit) | [Figure 70](#fig-audit) | yes |
| Witness checkpoint | `agents/quorum.py:208` | [Section 6.6.1](#sec-audit) | [Figure 70](#fig-audit) | yes |
| Key age limit | `agents/pq_crypto.py:44` | [Section 6.6.5](#sec-keys) | none | yes |
| Scenario definitions | `data/scenarios/scenarios.json:70` | [Section 8.2](#sec-scenarios) | none | yes |
| Assumed layout note | `data/network_topology.json:2` | [Section 1.5](#sec-real) | [Figure 50](#fig-planning) | yes |
| Team | `data/team.json:4` | [Section 10.1](#sec-roles) | none | yes |
| Old data unused | `api/data_sources.py:6` | [Section 7.2](#sec-oldkpis) | none | yes |
| AI provider choice | `config/settings.py:53` | [Section 3.4](#sec-ai-setup) | none | yes |
| AI time limits | `agents/base.py:282` | [Section 10.2](#sec-saferules) | none | yes |
| "4 registered towers" text | `agents/attack_lab.py:179` | [Appendix J](#sec-notes) | none | yes |
| "11 agents" text | `home/Home.jsx:178` | [Appendix J](#sec-notes) | none | yes |
| Silent schedule stop | `agents/operations.py:671` | [Section 11.2](#sec-t-common) | none | yes |
| NumPy 2 function | `agents/quantum_engine.py:207` | [Appendix J](#sec-notes) | none | yes |
| Unused /run-system | `frontend/vite.config.js:15` | [Appendix J](#sec-notes) | none | yes |

<a id="sec-app-figures"></a>

## Appendix H. Figure index

<a id="tab-70"></a>
**Table 70. Figures**

| No. | Figure | Type |
|---|---|---|
| [1](#fig-architecture) | System architecture: browser, server and optional outside services | Diagram |
| [2](#fig-flow) | End-to-end data and decision flow | Diagram |
| [3](#fig-pipeline) | Agent pipeline: what each stage receives and produces | Diagram |
| [4](#fig-detection) | How a window becomes healthy, predicted or an incident | Diagram |
| [5](#fig-lifecycle) | Human approval and work-tracking lifecycle | Diagram |
| [6](#fig-state-fallback) | The same capture file judged without AI (San Francisco) | Screenshot |
| [7](#fig-state-attention) | A review with a failed check | Screenshot |
| [8](#fig-shell) | The application shell on the Operations page | Screenshot |
| [9](#fig-tooltip) | A help tooltip | Screenshot |
| [10](#fig-home-hero) | Live home: introduction and four numbers | Screenshot |
| [11](#fig-home-ticker) | The strip of locations (moves to the one you look at) | Screenshot |
| [12](#fig-home-tower) | One location with its 3D tower and data card | Screenshot |
| [13](#fig-home-minds) | Two minds, one network: the AI panel and the quantum panel | Screenshot |
| [14](#fig-home-lock) | Post-quantum lock and section cards | Screenshot |
| [15](#fig-ops-header) | Operations header, live tiles and summary strip | Screenshot |
| [16](#fig-ops-live) | Live telemetry panel | Screenshot |
| [17](#fig-ops-glance) | Locations at a glance, and Secure link to the NOC | Screenshot |
| [18](#fig-ops-feed) | Alarms & events | Screenshot |
| [19](#fig-ops-cards) | Location health for the latest 15-minute window (first four of eight) | Screenshot |
| [20](#fig-ops-list) | Incident list and the selected incident | Screenshot |
| [21](#fig-ops-timeline) | Incident progress list | Screenshot |
| [22](#fig-inc-detection) | What went wrong? | Screenshot |
| [23](#fig-inc-cause) | Why did it happen? | Screenshot |
| [24](#fig-inc-plans) | Two answers: scores and chosen fixes | Screenshot |
| [25](#fig-inc-plans-detail) | Step-by-step fixes of each plan (opened) | Screenshot |
| [26](#fig-inc-tech) | Technical details of both plans (opened) | Screenshot |
| [27](#fig-inc-qiskit) | Qiskit card: the search and the run controls | Screenshot |
| [28](#fig-inc-qiskit-result) | Qiskit card: result of a simulator run | Screenshot |
| [29](#fig-inc-compare) | AI vs Quantum: which answer is better, and why? | Screenshot |
| [30](#fig-inc-compare-table) | Full comparison table (opened) | Screenshot |
| [31](#fig-inc-review) | Safety review, and who decides | Screenshot |
| [32](#fig-inc-decision) | Card 6 after the decision | Screenshot |
| [33](#fig-inc-brief) | Summary report: journey and summary | Screenshot |
| [34](#fig-inc-brief-end) | Summary report: the remaining sections | Screenshot |
| [35](#fig-ops-controls) | Load network data | Screenshot |
| [36](#fig-ops-log) | Agent activity log (opened) | Screenshot |
| [37](#fig-appr-queue) | Human approval before sign-in | Screenshot |
| [38](#fig-appr-signed) | After sign-in | Screenshot |
| [39](#fig-appr-decide) | Decision form for a high-severity incident | Screenshot |
| [40](#fig-appr-vote1) | After the first vote | Screenshot |
| [41](#fig-appr-locked) | Form while nobody is signed in | Screenshot |
| [42](#fig-appr-changes) | Message after requesting changes | Screenshot |
| [43](#fig-appr-work) | Work tracker, signed in as the Capacity Planning Engineer | Screenshot |
| [44](#fig-appr-after) | After resolving, and the decision history | Screenshot |
| [45](#fig-data-csv) | Location CSV files | Screenshot |
| [46](#fig-data-csv-right) | The same table, scrolled to the right | Screenshot |
| [47](#fig-data-pager) | Page buttons (25 rows per page) | Screenshot |
| [48](#fig-data-files) | 15-minute capture files | Screenshot |
| [49](#fig-data-scenarios) | Scenario files | Screenshot |
| [50](#fig-planning) | Network planning: inputs, tools and outputs | Diagram |
| [51](#fig-plan-intro) | Network planning introduction | Screenshot |
| [52](#fig-plan-flood) | Scenario cards and overview (Flood) | Screenshot |
| [53](#fig-plan-sc-stadium) | Overview of the stadium event | Screenshot |
| [54](#fig-plan-sc-fiber) | Overview of the sea cable cut | Screenshot |
| [55](#fig-plan-sc-interference) | Overview of the interference event | Screenshot |
| [56](#fig-plan-sc-current) | Overview of the current network | Screenshot |
| [57](#fig-plan-routing) | Routing & congestion (Sea cable cut) | Screenshot |
| [58](#fig-plan-routing-table) | Traffic routes to the core | Screenshot |
| [59](#fig-plan-routing-advice) | Congestion control advice | Screenshot |
| [60](#fig-plan-placement) | Tower placement (Flood) | Screenshot |
| [61](#fig-plan-spectrum) | Spectrum allocation: who uses which part of the band (Interference) | Screenshot |
| [62](#fig-plan-spectrum-map) | Spectrum map and tables | Screenshot |
| [63](#fig-plan-quantum) | Quantum answer for tower placement (Flood) | Screenshot |
| [64](#fig-plan-solvers) | How well each quantum method did | Screenshot |
| [65](#fig-sec-intro) | Quantum security introduction | Screenshot |
| [66](#fig-link) | Tower-to-NOC: sign, encrypt, decrypt and verify | Diagram |
| [67](#fig-sec-audit) | Signed audit trail | Screenshot |
| [68](#fig-sec-verify) | Result of Verify all signatures | Screenshot |
| [69](#fig-sec-tamper) | Result of Tamper test (on a copy) | Screenshot |
| [70](#fig-audit) | How the audit chain is verified | Diagram |
| [71](#fig-sec-group) | Approval group and witness checkpoints | Screenshot |
| [72](#fig-sec-link) | Encrypted tower link: transfer table | Screenshot |
| [73](#fig-sec-risk) | Quantum-risk check of a 5G network | Screenshot |
| [74](#fig-sec-bench) | Today's methods and their replacements, measured on this computer | Screenshot |
| [75](#fig-sec-keys) | Signing keys (test keys made for this manual) | Screenshot |
| [76](#fig-lab-hero) | Attack lab introduction | Screenshot |
| [77](#fig-lab) | Attack lab checks and the attacks they stop | Diagram |
| [78](#fig-lab-walk) | Step 1: The values | Screenshot |
| [79](#fig-lab-step2) | Step 2: Write the report | Screenshot |
| [80](#fig-lab-step3) | Step 3: Fingerprint | Screenshot |
| [81](#fig-lab-step4) | Step 4: Tower signs | Screenshot |
| [82](#fig-lab-step5) | Step 5: Two secrets, one key | Screenshot |
| [83](#fig-lab-step6) | Step 6: Encrypt | Screenshot |
| [84](#fig-lab-step7) | Step 7: The envelope | Screenshot |
| [85](#fig-lab-step8) | Step 8: NOC opens it | Screenshot |
| [86](#fig-lab-picker) | Choose one of nine attacks | Screenshot |
| [87](#fig-lab-anatomy) | Explanation and strength card (DDoS flood) | Screenshot |
| [88](#fig-lab-ddos-off) | DDoS flood with shields off | Screenshot |
| [89](#fig-lab-ddos-on) | The same flood with shields on | Screenshot |
| [90](#fig-lab-tamper) | Change a value: first two attempts | Screenshot |
| [91](#fig-lab-tamper2) | Change a value: third attempt and control | Screenshot |
| [92](#fig-lab-replay) | Replay | Screenshot |
| [93](#fig-lab-fake) | Fake tower | Screenshot |
| [94](#fig-lab-harvest) | Harvest now, decrypt later | Screenshot |
| [95](#fig-lab-downgrade) | Downgrade | Screenshot |
| [96](#fig-lab-brute) | Guess the code | Screenshot |
| [97](#fig-lab-steal) | Steal an approver's key | Screenshot |
| [98](#fig-lab-steal-sim) | Verdict, and a simulated next step | Screenshot |
| [99](#fig-lab-audit) | Rewrite history | Screenshot |
| [100](#fig-help-index) | Key concepts | Screenshot |
| [101](#fig-help-topic) | A topic page: Quantum solution and scoring | Screenshot |
| [102](#fig-chat-open) | Project assistant | Screenshot |
| [103](#fig-chat-question) | A question and its answer | Screenshot |
| [104](#fig-chat-answer) | Sources of the answer | Screenshot |
| [105](#fig-mob-ops) | Operations on a phone (390 pixels wide) | Screenshot |
| [106](#fig-mob-menu) | The menu on a phone | Screenshot |
| [107](#fig-mob-data) | Location data on a phone | Screenshot |
| [108](#fig-state-down) | The page when the API cannot be reached | Screenshot |

<a id="sec-app-terms"></a>

## Appendix I. Term index

<a id="tab-71"></a>
**Table 71. Terms from A to Z**

| Term | Section | Term | Section | Term | Section |
|---|---|---|---|---|---|
| 3GPP | [7.3.6](#sec-g-5g) | Fiber | [7.3.5](#sec-g-radio) | Quorum, 2-of-3 | [7.3.3](#sec-g-people) |
| 5G-AKA | [7.3.6](#sec-g-5g) | Fidelity | [7.3.2](#sec-g-plan) | Recurrence | [7.3.1](#sec-g-inc) |
| Action | [7.3.2](#sec-g-plan) | Fingerprint | [7.3.4](#sec-g-sec) | repeat | [7.3.1](#sec-g-inc) |
| Advisory | [7.3.3](#sec-g-people) | FIPS | [7.3.4](#sec-g-sec) | Replay | [7.3.4](#sec-g-sec) |
| AES-256-GCM | [7.3.4](#sec-g-sec) | fix | [7.3.2](#sec-g-plan) | Request changes | [7.3.3](#sec-g-people) |
| AI fallback | [7.3.1](#sec-g-inc) | Forecast | [7.3.1](#sec-g-inc) | Resolved | [7.3.3](#sec-g-people) |
| Anomaly model | [7.3.1](#sec-g-inc) | Gap | [7.3.2](#sec-g-plan) | Reuse-1 | [7.3.5](#sec-g-radio) |
| Approval | [7.3.3](#sec-g-people) | Grover's algorithm | [7.3.4](#sec-g-sec) | reuse-3 | [7.3.5](#sec-g-radio) |
| Approver | [7.3.3](#sec-g-people) | Handovers | [7.1](#sec-kpis) | Reviewer | [7.3.3](#sec-g-people) |
| Approver code | [7.3.3](#sec-g-people) | Harvest now | [7.3.4](#sec-g-sec) | Risk (of an action) | [7.3.2](#sec-g-plan) |
| Assignee | [7.3.3](#sec-g-people) | Hash | [7.3.4](#sec-g-sec) | risk score | [7.3.1](#sec-g-inc) |
| Audit chain | [7.3.4](#sec-g-sec) | Healthy | [7.3.1](#sec-g-inc) | Root key | [7.3.4](#sec-g-sec) |
| audit trail | [7.3.4](#sec-g-sec) | HKDF | [7.3.4](#sec-g-sec) | RSA | [7.3.6](#sec-g-5g) |
| Auto-approved | [7.3.3](#sec-g-people) | Hybrid | [7.3.4](#sec-g-sec) | RSRP | [7.2](#sec-oldkpis) |
| Average | [7.3.1](#sec-g-inc) | IKEv2 | [7.3.6](#sec-g-5g) | RSRQ | [7.2](#sec-oldkpis) |
| Backhaul | [7.3.5](#sec-g-radio) | Incident | [7.3.1](#sec-g-inc) | Sample | [7.3.1](#sec-g-inc) |
| Baseline | [7.3.2](#sec-g-plan) | Internet ping | [7.1](#sec-kpis) | SBA | [7.3.6](#sec-g-5g) |
| Batch | [7.3.1](#sec-g-inc) | IPsec | [7.3.6](#sec-g-5g) | scrypt | [7.3.4](#sec-g-sec) |
| Battery | [7.1](#sec-kpis) | Jitter | [7.1](#sec-kpis) | sea cable (subsea) | [7.3.5](#sec-g-radio) |
| Beamwidth | [7.3.5](#sec-g-radio) | Learned limit | [7.3.1](#sec-g-inc) | seal | [7.3.4](#sec-g-sec) |
| BF-DCQO | [7.3.2](#sec-g-plan) | Location | [7.3.1](#sec-g-inc) | sector | [7.3.5](#sec-g-radio) |
| Bias field | [7.3.2](#sec-g-plan) | Macro cell | [7.3.5](#sec-g-radio) | Severity | [7.3.1](#sec-g-inc) |
| Breach | [7.3.1](#sec-g-inc) | Mbps | [7.3.5](#sec-g-radio) | SHA3-256 | [7.3.4](#sec-g-sec) |
| breached KPI | [7.3.1](#sec-g-inc) | measurement | [7.3.1](#sec-g-inc) | Shor's algorithm | [7.3.4](#sec-g-sec) |
| Brief | [7.3.3](#sec-g-people) | MHz | [7.3.5](#sec-g-radio) | Shot | [7.3.2](#sec-g-plan) |
| Capacity | [7.3.5](#sec-g-radio) | MILENAGE | [7.3.6](#sec-g-5g) | Signal strength | [7.1](#sec-kpis) |
| Capsule | [7.3.4](#sec-g-sec) | MILP | [7.3.5](#sec-g-radio) | Signature | [7.3.4](#sec-g-sec) |
| capture file | [7.3.1](#sec-g-inc) | ML-DSA-65 | [7.3.4](#sec-g-sec) | Simulator | [7.3.2](#sec-g-plan) |
| checkpoint | [7.3.4](#sec-g-sec) | ML-DSA-87 | [7.3.4](#sec-g-sec) | SINR | [7.3.5](#sec-g-radio) |
| Circuit | [7.3.2](#sec-g-plan) | ML-KEM-768 | [7.3.4](#sec-g-sec) | site | [7.3.1](#sec-g-inc) |
| Classical | [7.3.2](#sec-g-plan) | Model (AI) | [7.3.1](#sec-g-inc) | SLH-DSA | [7.3.4](#sec-g-sec) |
| Confidence | [7.3.1](#sec-g-inc) | ms | [7.3.5](#sec-g-radio) | small cell | [7.3.5](#sec-g-radio) |
| Conflict | [7.3.2](#sec-g-plan) | N32 | [7.3.6](#sec-g-5g) | SNOW 3G | [7.3.6](#sec-g-5g) |
| Congestion | [7.1](#sec-kpis) | n78 | [7.3.5](#sec-g-radio) | Spectrum | [7.3.5](#sec-g-radio) |
| Connected time | [7.1](#sec-kpis) | NEA | [7.3.6](#sec-g-5g) | sub-band | [7.3.5](#sec-g-radio) |
| Core | [7.3.5](#sec-g-radio) | NIA | [7.3.6](#sec-g-5g) | SUCI | [7.3.6](#sec-g-5g) |
| Coverage | [7.3.5](#sec-g-radio) | NIST | [7.3.6](#sec-g-5g) | SUPI | [7.3.6](#sec-g-5g) |
| COW | [7.3.5](#sec-g-radio) | NOC | [7.3.3](#sec-g-people) | Tag | [7.3.4](#sec-g-sec) |
| CQI | [7.2](#sec-oldkpis) | Nonce | [7.3.4](#sec-g-sec) | Threshold signature | [7.3.4](#sec-g-sec) |
| Data used | [7.1](#sec-kpis) | O&M | [7.3.6](#sec-g-5g) | Throughput | [7.2](#sec-oldkpis) |
| dB | [7.3.5](#sec-g-radio) | Overlap | [7.3.2](#sec-g-plan) | TLS | [7.3.6](#sec-g-5g) |
| dBm | [7.3.5](#sec-g-radio) | Owner | [7.3.2](#sec-g-plan) | tower | [7.3.1](#sec-g-inc) |
| DDoS | [7.3.4](#sec-g-sec) | PacketLoss | [7.2](#sec-oldkpis) | Trotter step | [7.3.2](#sec-g-plan) |
| decrypt later | [7.3.4](#sec-g-sec) | Phone temperature | [7.1](#sec-kpis) | TUAK | [7.3.6](#sec-g-5g) |
| Delay (latency) | [7.1](#sec-kpis) | Plan | [7.3.2](#sec-g-plan) | Two-qubit gate | [7.3.2](#sec-g-plan) |
| Demand | [7.3.5](#sec-g-radio) | Plan score | [7.3.2](#sec-g-plan) | Unusualness | [7.3.1](#sec-g-inc) |
| Deviation | [7.3.1](#sec-g-inc) | Policy | [7.3.3](#sec-g-people) | Upload speed | [7.1](#sec-kpis) |
| Downgrade | [7.3.4](#sec-g-sec) | PQC | [7.3.4](#sec-g-sec) | Utilisation | [7.3.5](#sec-g-radio) |
| Download speed | [7.1](#sec-kpis) | Predicted incident | [7.3.1](#sec-g-inc) | Video quality | [7.1](#sec-kpis) |
| Dropped connections | [7.1](#sec-kpis) | Private key | [7.3.4](#sec-g-sec) | Voice over 5G (VoNR) | [7.1](#sec-kpis) |
| ECDSA | [7.3.6](#sec-g-5g) | public key | [7.3.4](#sec-g-sec) | Window | [7.3.1](#sec-g-inc) |
| ECIES | [7.3.6](#sec-g-5g) | QAOA | [7.3.2](#sec-g-plan) | window average | [7.3.1](#sec-g-inc) |
| Ed25519 | [7.3.4](#sec-g-sec) | Qiskit | [7.3.2](#sec-g-plan) | Witness | [7.3.4](#sec-g-sec) |
| Envelope | [7.3.4](#sec-g-sec) | QPU | [7.3.2](#sec-g-plan) | Work in progress | [7.3.3](#sec-g-people) |
| Evidence | [7.3.1](#sec-g-inc) | Qubit | [7.3.2](#sec-g-plan) | Worst phone | [7.3.1](#sec-g-inc) |
| Exact best | [7.3.2](#sec-g-plan) | QUBO | [7.3.2](#sec-g-plan) | X25519 | [7.3.4](#sec-g-sec) |
| Fairness score | [7.3.5](#sec-g-radio) | Queueing | [7.3.5](#sec-g-radio) | ZUC | [7.3.6](#sec-g-5g) |

<a id="sec-notes"></a>

## Appendix J. Documentation notes

This manual follows the source code. These differences were found and checked.

<a id="tab-72"></a>
**Table 72. Differences between documents, screen text and code**

| Source | What it says | What the code does |
|---|---|---|
| Request for this manual, `SIGNAL_WARRIORS_TECHNICAL_GUIDE.md`, `docs/COMPLETE_PROJECT_GUIDE.md`, `docs/Signal-Warriors-Knowledge-Base.md` | Four towers, eight KPIs, seven fixed limits | Eight locations, 15 KPIs, learned limits, AI detection |
| Request for this manual | Tabs *Operations dashboard* and *Tower data* | The labels are *Operations* and *Location data*. *Live home* is an extra first page |
| Older guides | Eight attacks | Nine. *Steal an approver's key* was added |
| `data/team.json` | High severity is approved by the Shift Manager | Two of three people must sign. The Shift Manager is one of them |
| Text on incident cards | *a manager must approve any change* | Same: two of three, and no manager is needed if the other two sign |
| A comment in `agents/attack_lab.py` | A lab report has 8 KPI values | It has 15 |
| Attack lab, *Key registry* card and one error text | *Only the 4 registered towers have a key* | Eight locations have a key |
| Live home | *11 agents read every file* | Eight agents handle files and incidents. The three planners run only on the planning page |
| Live home | *a person always decides* | Low-risk plans that are not high severity are approved by policy |
| `SIGNAL_WARRIORS_TECHNICAL_GUIDE.md` | Demo schedule every 20 seconds, AI limit 20 seconds | 30 seconds; 45 and 90 seconds |
| Technical guide | Test module `agents.test_monitor_agent` | The file does not exist |
| Technical guide | `scripts/make_batches.py`, `agents/monitor_agent.py` | The files do not exist |
| `docs/COMPLETE_PROJECT_GUIDE.md` and the knowledge base file | Default coverage target 95%, microwave links, four towers in planning | 80%, sea cable and land fiber, eight cities |
| `signal_warriors_guide.html` | Another AI provider, a weighted score called quantum, no quantum algorithm | Groq or Claude, and BF-DCQO on a simulator |
| `requirements.txt` | NumPy 1.24 or newer; SciPy is not listed | The code needs NumPy 2 (`bitwise_count`). SciPy is used directly and arrives only through Qiskit |
| `frontend/vite.config.js` | Forwards `/run-system` | No such address exists in the API |

**Other findings**

- If a scheduled file fails for a reason other than "no files left", the schedule stops without a message ([Section 11.2](#sec-t-common)).
- On a phone in light mode the X of the close-menu button is white on a white background (`frontend/src/styles.css`, class `drawer-close`). The button works.
- *Locations with an issue* is counted differently on **Live home** and **Operations** ([Section 6.2.1](#sec-ops-header)).

**Unknown or not verified**

- The workbooks do not say how *Signal strength* was measured. The manual does not claim that it is RSRP.
- The workbooks' origin, and why half of the measurements show a dropped connection, are not documented.
- Runs on real IBM hardware were not made for version 1.0. Version 1.1 has them ([Section 13.5](#sec-xp-ibm)). The older notes about them are reported, not confirmed.
- A *predicted* incident was not seen live. Its behaviour is described from the code.
- Node.js versions other than the installed one were not tested.

**How the screenshots were made.** All are real screens of this project, taken on 25 December 2026 from two separate copies of the app with test keys and test codes, one with AI and one without. Numbered markers were added on top. Diagrams are drawings made from the source. The API-down screen was made by blocking the API answers in the browser. The Network planning screens show the working copy, whose latest visual changes were not yet committed to git.

<a id="sec-xp"></a>

# 13 Quantum experiments

This chapter is new in version 1.1. It describes the page **Quantum experiments** (`#/experiments`), the experiments behind it and their results.

**In short:** Qiskit Aer found the best plan in 214 of 216 runs. “Best” means equal to the exact answer within 0.1% of the score range; 213 runs hit it exactly. This is **not** a quantum advantage: the problems are small, Aer is a simulator, and an ordinary computer finds the same answers at once. The same 216 circuits also ran on a real IBM quantum computer. It found 136 best plans, where pure guessing would find about 96. Noise makes it much weaker than Aer.

**What changed since version 1.0.** The menu has nine pages instead of eight. The API has 53 addresses instead of 47. Chapters 1 to 12 describe everything else and still apply.

<a id="fig-xp-top"></a>

![Figure 109. Quantum experiments: progress and the four goals](manual-images/xp-top.jpg)

The four boxes at the top count finished work. A goal card selects the goal, and *How it works* opens its definition.

<a id="sec-xp-goals"></a>

## 13.1 The four goals

<a id="tab-73"></a>
**Table 73. Goal: 5G/6G KPI optimisation for better prediction and routing**

| Part | Definition |
|---|---|
| Problem | Choose repair actions for the three worst 15-minute windows of a sheet. |
| Input | 10 judged KPIs of every window in the sheet; the learned limits in data/kpi_model.json; the action list in agents/action_plan.py. |
| Decisions and qubits | One qubit = apply one action to one window. 9 = 3 windows x 3 best actions; 12 = 3 windows x 4 best actions. |
| Rules | Two actions that must not run together in one window (for example sub-band and extra carrier) carry a high penalty. |
| Goal score | Highest plan score: KPI benefit minus effort, overlap, conflicts and coordination (the project's existing plan score). |
| Compared with | AI plan (language model) and a greedy rule. |
| Measured | Plan score, share of bad KPIs repaired, conflicts. Forecast MAE, RMSE and alert quality are measured separately. |
| Success | The exact best plan score with no conflict. |
| On the page | Action list per window, plan score and forecast error table. |
| Limits | The forecast is a classical method. The quantum part chooses repairs; it does not predict KPIs. |

<a id="tab-74"></a>
**Table 74. Goal: Network traffic routing and congestion control**

| Part | Definition |
|---|---|
| Problem | Move some traffic groups to a second path so that links are less full. |
| Input | Download speed and data use per carrier, band and network type from the sheet; links and capacities assumed in data/network_topology.json; real city distances. |
| Decisions and qubits | One qubit = one traffic group (location, carrier, band, network type): 0 = main path, 1 = second path. The 9 or 12 largest groups are used. |
| Rules | Every group uses exactly one path (true by design). A link of these paths above 100% counts as a violation. |
| Goal score | Lowest traffic-weighted delay with a queue that grows with load (pairwise form of the project's delay model). |
| Compared with | AI plan, greedy rule and shortest path. |
| Measured | Congested links, busiest and average link use, average delay from the full queue model, load balance. |
| Success | The exact lowest objective; no more congested links than the shortest-path plan. |
| On the page | Path per group and link use before and after. |
| Limits | Traffic is scaled to the page's Peak level (x1.6). Links and capacities are assumed. |

<a id="tab-75"></a>
**Table 75. Goal: Cell tower and base-station placement for maximum coverage with minimal infrastructure (disaster case)**

| Part | Definition |
|---|---|
| Problem | The monitored site has failed. Place the fewest emergency cells that bring coverage back. |
| Input | Signal strength (reach) and data use (demand weight) from the sheet; city districts assumed in data/network_topology.json. |
| Decisions and qubits | One qubit = open an emergency cell at one candidate spot. The 9 or 12 most useful spots are used. |
| Rules | Exactly k cells, where k is the smallest number for which a greedy plan restores the old coverage (at most 5). |
| Goal score | Most covered demand: single gains minus pairwise overlaps. |
| Compared with | AI plan and a greedy rule. |
| Measured | Demand covered before, after the failure and after the plan; number of cells; uncovered hotspots. |
| Success | Exactly k cells and the exact best objective. |
| On the page | Chosen spots and coverage before and after. |
| Limits | Overlaps of three or more cells are counted twice by the objective; true coverage is reported too. |

<a id="tab-76"></a>
**Table 76. Goal: 5G/6G network optimisation and spectrum allocation for high capacity and low interference**

| Part | Definition |
|---|---|
| Problem | Decide which radio cells leave the full band and use their own sub-band. |
| Input | Traffic, signal and congestion from the sheet; neighbour sites and small cells assumed in data/network_topology.json. |
| Decisions and qubits | One qubit = one cell: 0 = full 100 MHz band, 1 = its own third. 9 = all macro sectors; 12 = macro sectors + the 3 busiest small cells. |
| Rules | Every cell has exactly one channel (true by design). |
| Goal score | Highest fairness score (demand-weighted log capacity), expanded to one- and two-cell effects. |
| Compared with | AI plan, greedy rule and full band for all. |
| Measured | Total capacity, weakest cell, average SINR, demand served, channel reuse. |
| Success | The exact best objective; the true fairness score is not lower than full band for all. |
| On the page | Channel per cell and capacity before and after. |
| Limits | Effects of three or more cells at once are left out of the objective; the true score is reported too. |

<a id="sec-xp-data"></a>

## 13.2 Workbooks and sheets

9 workbooks with 9 sheets were read. 9 are used and 0 skipped. The workbooks were not changed.

<a id="tab-77"></a>
**Table 77. Workbook inventory**

| Workbook | Sheet | Rows | Columns | Missing | Invalid | Used for |
|---|---|---|---|---|---|---|
| `5g_network_data.xlsl.xls` | 5g_network_data | 50,000 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Berlin.xlsx` | Berlin | 6,346 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Chennai.xlsx` | Chennai | 6,236 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Delhi.xlsx` | Delhi | 6,213 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Kolkata.xlsx` | Kolkata | 6,219 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Mumbai.xlsx` | Mumbai | 6,248 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_New_York.xlsx` | New York | 6,218 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_San_Francisco.xlsx` | San Francisco | 6,221 | 21 | 0 | 0 | All 4 goals |
| `5g_network_data_Tokyo.xlsx` | Tokyo | 6,299 | 21 | 0 | 0 | All 4 goals |

The old-format workbook holds the same 50,000 rows as the eight city workbooks together. Its results are an extra “all locations” case, not independent evidence.

**Cleaning, the same for every sheet:**

- Sorted by the measurement time of each location.
- Congestion text changed to numbers: Low 1, Medium 2, High 3.
- Yes/no columns (VoNR, dropped connection) shown as percent.
- Grouped into windows of 15 measurements. A few leftover rows at the end of a location are not used in windows.

<a id="sec-xp-protocol"></a>

## 13.3 The experiment protocol

The protocol was written to `results/quantum_benchmarks/protocol.json` before the first run (2026-12-25 14:06 UTC).

<a id="fig-xp-protocol"></a>

![Figure 110. One experiment from sheet to comparison](manual-images/xp-protocol.svg)

- **256, 512 and 1,024 are shot counts:** how often the final circuit is measured. They are not data set sizes.
- **One decision is one qubit.** Problems have exactly 9 or 12 decisions. Nothing is padded or cut off afterwards.
- **Method:** BF-DCQO, the project's own quantum method, with 2 Trotter steps. Eight learning rounds on Aer set the bias fields. Then the final circuit is measured once.
- **Answer:** the measured answer with the best goal score. The most common answer is saved too.
- **Equal** means within 0.1% of the score range. This was fixed before the runs.
- **IBM gets the same final circuit** as Aer. Because the learning stays on Aer, a hardware run tests how well a chip measures a circuit that was prepared by a simulator.
- **The AI gets the same numbers** as the qubits and one try. It never sees the best answer. Limits such as the number of cells reach it only as penalties in these numbers.
- **The same code grades** Aer, IBM, the AI, the simple rule and the exact answer.

<a id="tab-78"></a>
**Table 78. The experiment matrix**

| Part | Values | Count |
|---|---|---|
| Goals | KPI optimisation, Traffic routing, Tower placement, Spectrum allocation | 4 |
| Sheets | All 8 locations, Berlin, Chennai, Delhi, Kolkata, Mumbai, New York, San Francisco, Tokyo | 9 |
| Qubits | 9, 12 | 2 |
| Shots | 256, 512, 1,024 | 3 |
| Quantum runs per backend | 4 x 9 x 2 x 3 | 216 |
| Different problems (AI, simple rule, exact) | 4 x 9 x 2 | 72 |

<a id="fig-xp-matrix"></a>

![Figure 111. The experiment matrix on the page](manual-images/xp-matrix.jpg)

<a id="sec-xp-aer"></a>

## 13.4 Results on Qiskit Aer

All 216 of 216 runs are complete. Aer simulates a perfect, noise-free quantum computer on an ordinary computer.

<a id="tab-79"></a>
**Table 79. Aer results by goal and qubits (all shots and sheets)**

| Goal | Qubits | Best plan found | Worst gap | Best answer per shot | One random guess | Random guessing with the same shots would find |
|---|---|---|---|---|---|---|
| KPI optimisation | 9 | 27 of 27 | 0.0% | 67% | 0.20% | about 17 of 27 |
| KPI optimisation | 12 | 27 of 27 | 0.0% | 54% | 0.02% | about 4 of 27 |
| Traffic routing | 9 | 27 of 27 | 0.0% | 77% | 0.20% | about 18 of 27 |
| Traffic routing | 12 | 27 of 27 | 0.0% | 62% | 0.02% | about 6 of 27 |
| Tower placement | 9 | 25 of 27 | 0.16% | 39% | 0.20% | about 20 of 27 |
| Tower placement | 12 | 27 of 27 | 0.05% | 25% | 0.02% | about 11 of 27 |
| Spectrum allocation | 9 | 27 of 27 | 0.0% | 90% | 0.20% | about 17 of 27 |
| Spectrum allocation | 12 | 27 of 27 | 0.0% | 63% | 0.02% | about 4 of 27 |

<a id="tab-80"></a>
**Table 80. Aer results by shot count**

| Shots | Best plan found | Best answer per shot | Random guessing would find | Median time |
|---|---|---|---|---|
| 256 | 72 of 72 | 59.2% | about 21 of 72 | 112 ms |
| 512 | 71 of 72 | 59.9% | about 32 of 72 | 121 ms |
| 1024 | 71 of 72 | 59.8% | about 44 of 72 | 127 ms |

**How to read this.** More shots did not make the answers better, because 256 shots were already enough. The column on random guessing matters: with 512 possible answers and 1,024 shots, pure luck finds the best one most of the time. The stronger sign is the chance per shot, which is hundreds of times higher than for a guess.

In 23 of 72 problems the best plan is simply “all” or “nothing”. These cases are easy.

<a id="tab-81"></a>
**Table 81. What the exact best 12-decision plan does to the network**

| Sheet | KPI optimisation: bad KPIs repaired | Traffic routing: average delay (ms) | Tower placement: coverage (%) | Spectrum allocation: fairness score |
|---|---|---|---|---|
| All 8 locations | 0 → 11 | 527.07 → 415.54 | 0.0 → 65.8 | 5.5142 → 5.5905 |
| Berlin | 0 → 7 | 528.44 → 406.6 | 0.0 → 78.0 | 5.4874 → 5.6067 |
| Chennai | 0 → 7 | 508.54 → 508.54 | 0.0 → 82.3 | 5.4868 → 5.6075 |
| Delhi | 0 → 11 | 508.0 → 447.47 | 0.0 → 78.1 | 5.4854 → 5.6072 |
| Kolkata | 0 → 11 | 508.0 → 447.64 | 0.0 → 87.8 | 5.4961 → 5.6089 |
| Mumbai | 0 → 10 | 507.47 → 422.16 | 0.0 → 96.1 | 5.5142 → 5.5905 |
| New York | 0 → 10 | 508.0 → 309.8 | 0.0 → 77.9 | 5.4742 → 5.6046 |
| San Francisco | 0 → 9 | 508.0 → 507.73 | 0.0 → 71.5 | 5.4379 → 5.5875 |
| Tokyo | 0 → 9 | 506.65 → 506.65 | 0.0 → 78.4 | 5.4883 → 5.6067 |

In 14 of 18 routing problems even the best plan leaves one of its links above 100%, because traffic is set to the Peak level (x1.6) and one sheet controls only part of the traffic. More capacity is needed there, not a better solver.

Coverage starts at 0% because the monitored site has failed in this goal. Values come from the full network models, which use assumed links, districts and neighbour sites.

<a id="fig-xp-run"></a>

![Figure 112. One experiment: choices, live run and comparison](manual-images/xp-run.jpg)

<a id="fig-xp-measured"></a>

![Figure 113. Measured answers and the effect on the network](manual-images/xp-measured.jpg)

<a id="fig-xp-circuit"></a>

![Figure 114. The circuit with its decisions, and the learning rounds](manual-images/xp-circuit.jpg)

<a id="sec-xp-ibm"></a>

## 13.5 IBM quantum computer

<a id="tab-82"></a>
**Table 82. IBM jobs**

| Job | Chip | Shots | Circuits | Status | Queue (s) | Quantum time (s) |
|---|---|---|---|---|---|---|
| `dcn9oeu3bgfs73dukf0g` | ibm_fez | 1024 | 72 | completed | 1.0 | 28.0 |
| `dcn9ojcs3rfc73bgeif0` | ibm_fez | 512 | 72 | completed | 0.9 | 15.0 |
| `dcn9oo63bgfs73dukfk0` | ibm_fez | 256 | 72 | completed | 1.19 | 9.0 |

All 216 runs together used 52 seconds of quantum time. The chip's error values were measured at 2026-12-25 21:44: median T1 143.9 µs, median T2 104.0 µs, median readout error 0.78% for the qubits used. No run is pending.

<a id="tab-83"></a>
**Table 83. IBM hardware results by goal and qubits (all shots and sheets)**

| Goal | Qubits | Best plan found | Guessing would find | Average gap | Gap when guessing | Best answer per shot: IBM | Aer | One guess |
|---|---|---|---|---|---|---|---|---|
| KPI optimisation | 9 | 26 of 27 | about 17 | 0.123% | 1.332% | 4.62% | 67% | 0.20% |
| KPI optimisation | 12 | 6 of 27 | about 4 | 2.653% | 4.061% | 0.09% | 54% | 0.02% |
| Traffic routing | 9 | 21 of 27 | about 18 | 1.492% | 2.33% | 0.33% | 77% | 0.20% |
| Traffic routing | 12 | 5 of 27 | about 6 | 4.333% | 4.235% | 0.01% | 62% | 0.02% |
| Tower placement | 9 | 23 of 27 | about 20 | 0.062% | 0.083% | 0.38% | 39% | 0.20% |
| Tower placement | 12 | 20 of 27 | about 11 | 0.096% | 0.162% | 0.03% | 25% | 0.02% |
| Spectrum allocation | 9 | 26 of 27 | about 17 | 0.173% | 3.372% | 1.81% | 90% | 0.20% |
| Spectrum allocation | 12 | 9 of 27 | about 4 | 4.692% | 7.391% | 0.08% | 63% | 0.02% |

<a id="tab-84"></a>
**Table 84. IBM hardware results by shot count**

| Shots | Best plan found | Guessing would find | Average gap | Gap when guessing |
|---|---|---|---|---|
| 256 | 37 of 72 | about 21 | 2.382% | 4.266% |
| 512 | 46 of 72 | about 32 | 1.692% | 2.771% |
| 1024 | 53 of 72 | about 44 | 1.035% | 1.575% |

**Do Aer and IBM agree?** Their best measured plans have the same score in 136 of 216 runs. Their full lists of answers are very different: the distance is 0.889 with 9 qubits and 0.977 with 12 (0 = the same, 1 = nothing in common). We did not change or hide any count.

**Why do they differ?** Aer is perfect. On a real chip every gate makes a small error, and the qubits lose their state after about a tenth of a millisecond. Not all qubits are neighbours, so the compiler adds extra gates to connect them. A dense 12-qubit circuit then has more than 2,000 two-qubit gates, and little of the signal is left. The KPI problems have fewer links between decisions, so they survive best.

**What does that mean?** With 9 qubits the chip clearly beats guessing for KPI repair and spectrum. With 12 qubits only a small part of that is left: KPI repair, placement and spectrum are a little better than guessing, and routing is not. Finding a good plan among hundreds of shots is partly luck.

<a id="fig-xp-ibm"></a>

![Figure 115. IBM hardware next to Aer for one 9-qubit case](manual-images/xp-ibm.jpg)

**To repeat it,** run these commands from the project folder. Finished runs are not sent again.

```
python -m scripts.run_quantum_benchmarks ibm-plan
python -m scripts.run_quantum_benchmarks ibm-submit --confirm
python -m scripts.run_quantum_benchmarks ibm-collect
python -m scripts.run_quantum_benchmarks summary
```

The first command sends nothing: it checks the key, the chip and the time. The second uses your IBM minutes. The third collects finished jobs and can be repeated. Jobs are stopped by IBM when the time limit is reached; missing cases stay in the pending list.

**Was the noise predicted?** Before the hardware runs, we repeated some cases with published noise values of an IBM chip, simulated by Aer. **The column “simulated noise” is a simulation, not a hardware result.**

<a id="tab-85"></a>
**Table 85. Rehearsal with simulated chip noise (Tokyo sheet, 1,024 shots)**

| Goal | Qubits | Two-qubit gates on the chip | Best answer per shot, no noise | With simulated noise | On the real IBM chip |
|---|---|---|---|---|---|
| KPI optimisation | 9 | 261 | 65.4% | 28.1% | 9.4% |
| Traffic routing | 9 | 1071 | 92.8% | 5.3% | 0.9% |
| Tower placement | 9 | 1071 | 42.9% | 2.4% | 0.4% |
| Spectrum allocation | 9 | 1097 | 90.5% | 4.6% | 1.5% |
| KPI optimisation | 12 | 733 | 55.6% | 5.9% | 0.4% |
| Traffic routing | 12 | 2278 | 86.9% | 0.3% | 0.1% |
| Tower placement | 12 | 2278 | 28.7% | 0.3% | 0.1% |
| Spectrum allocation | 12 | 2113 | 60.9% | 0.6% | 0.0% |

Noise grows with the number of two-qubit gates. The simulation showed the right direction, but the real chip lost more of the signal than predicted.

<a id="sec-xp-compare"></a>

## 13.6 When is quantum better than AI?

“Better” means a higher goal score on the same problem. The AI answered 72 of 72 problems. Model: `openai/gpt-oss-20b`, with one quick try per problem.

> **Important:** this is the smaller sister of the model that the dashboard normally uses (`openai/gpt-oss-120b`). The free daily limit of the larger model was used up. A stronger model, more thinking time or a second try can change this result.

<a id="tab-86"></a>
**Table 86. Best plans found, by method**

| Goal | Aer runs | IBM runs | Guessing, same shots | AI plans | Simple rule |
|---|---|---|---|---|---|
| KPI optimisation | 54 of 54 | 32 of 54 | about 21 of 54 | 0 of 18 | 17 of 18 |
| Traffic routing | 54 of 54 | 26 of 54 | about 24 of 54 | 8 of 18 | 16 of 18 |
| Tower placement | 52 of 54 | 43 of 54 | about 30 of 54 | 4 of 18 | 17 of 18 |
| Spectrum allocation | 54 of 54 | 35 of 54 | about 21 of 54 | 14 of 18 | 9 of 18 |
| All | 214 of 216 | 136 of 216 | about 96 of 216 | 26 of 72 | 59 of 72 |

<a id="tab-87"></a>
**Table 87. Average distance from the best score**

| Goal | Aer | IBM | Guessing, same shots | AI plan | Simple rule |
|---|---|---|---|---|---|
| KPI optimisation | 0.0% | 1.388% | 2.697% | 32.719% | 0.103% |
| Traffic routing | 0.0% | 2.913% | 3.282% | 39.064% | 0.044% |
| Tower placement | 0.007% | 0.079% | 0.122% | 3.084% | 0.023% |
| Spectrum allocation | 0.0% | 2.433% | 5.382% | 5.839% | 7.959% |
| All | 0.002% | 1.703% | 2.871% | 20.177% | 2.033% |

- **Score:** Aer with 1,024 shots was better than the AI plan 46 times, equal 26 times and worse 0 times, in 72 problems.
- **IBM hardware** with 1,024 shots: against the AI plan better 42, equal 23, worse 7. Against the simple rule better 13, equal 45, worse 14.
- **Many tries against one:** quantum may keep the best of 256 to 1,024 answers, while the AI gave one. That alone is a large help, as the column on guessing shows.
- **Simple rule:** a short classical rule without quantum or AI found 59 of 72 best plans in a few milliseconds.
- **Exact check:** testing all 512 or 4,096 answers takes an ordinary computer only milliseconds.
- **Conclusion:** on a perfect simulator, this quantum method solves these small yes/no problems more reliably than the AI model that was tested. On today's real chip most of that strength is lost. In both cases ordinary computing is better: it is exact, faster and free. A real advantage could only appear in much larger problems, and this project does not show that.
- **Use of the AI:** the AI explains causes, writes steps and reports. This test measures none of that.

<a id="fig-xp-verdict"></a>

![Figure 116. The comparison on the page](manual-images/xp-verdict.jpg)

<a id="sec-xp-forecast"></a>

## 13.7 How good is the KPI prediction?

The forecast is a classical method. No quantum method predicts KPIs in this project, so quantum does not improve prediction. The test predicts the next window for the last 60 windows of a sheet, using only earlier windows. “Always the average” is the simple rule to beat.

<a id="tab-88"></a>
**Table 88. Forecast error on the all-locations sheet**

| KPI | MAE | RMSE | Always the average: MAE | Always the average: RMSE |
|---|---|---|---|---|
| signal strength (dBm) | 2.932 | 3.532 | 2.95 | 3.53 |
| download speed (Mbps) | 56.533 | 72.853 | 56.195 | 73.017 |
| upload speed (Mbps) | 8.136 | 10.64 | 8.169 | 10.698 |
| latency (ms) | 1.218 | 1.547 | 1.21 | 1.533 |
| jitter (ms) | 0.349 | 0.429 | 0.348 | 0.428 |
| internet ping (ms) | 4.723 | 5.946 | 4.642 | 5.888 |
| congestion level (of 3) | 0.188 | 0.223 | 0.188 | 0.221 |
| dropped connections (%) | 9.988 | 12.582 | 9.974 | 12.562 |
| handovers (count) | 0.298 | 0.358 | 0.298 | 0.357 |
| video quality (of 5) | 0.301 | 0.386 | 0.298 | 0.382 |

<a id="tab-89"></a>
**Table 89. Early warnings, one window ahead**

| Sheet | Correct | False | Missed problems | Correctly quiet | Precision | Recall |
|---|---|---|---|---|---|---|
| All 8 locations | 0 | 0 | 48 | 512 | none given | 0% |
| Berlin | 0 | 0 | 47 | 553 | none given | 0% |
| Chennai | 0 | 2 | 50 | 548 | 0% | 0% |
| Delhi | 0 | 0 | 63 | 537 | none given | 0% |
| Kolkata | 0 | 0 | 64 | 536 | none given | 0% |
| Mumbai | 0 | 0 | 51 | 549 | none given | 0% |
| New York | 0 | 0 | 48 | 552 | none given | 0% |
| San Francisco | 0 | 1 | 69 | 530 | 0% | 0% |
| Tokyo | 1 | 1 | 58 | 540 | 50% | 2% |

Over all sheets and KPIs, the forecast is more than 1% better than the average in 2 of 90 cases and the same within 1% in 68. The measurements jump up and down almost independently, so the past says little about the next window.

<a id="sec-xp-pqc"></a>

## 13.8 Post-quantum cryptography, measured

Measured on 2026-12-25 with throw-away keys: Python 3.13.15, `cryptography` 51.0.1, Windows-11-10.0.26300-SP0. Other programs were running, so the median is the fair number.

<a id="tab-90"></a>
**Table 90. Which algorithm does what in the code**

| Algorithm | Job in this project | Where |
|---|---|---|
| ML-KEM-768 | Quantum-safe secret for each sealed file | `agents/pq_crypto.py` |
| X25519 | Second secret of today's kind, in case ML-KEM is ever broken | `agents/pq_crypto.py` |
| HKDF | Mixes both secrets into one key | `agents/pq_crypto.py` |
| AES-256-GCM | Hides the file and detects any changed byte | `agents/pq_crypto.py` |
| ML-DSA-65 | Signatures of towers, agents and people | `agents/tower_link.py`, `agents/audit_trail.py` |
| ML-DSA-87 | Root key of the approval group, and the witnesses | `agents/quorum.py` |
| SHA3-256 | Links audit records and fingerprints plans | `agents/audit_trail.py` |
| scrypt | Stores approver codes as slow hashes | `agents/pq_crypto.py` |

<a id="tab-91"></a>
**Table 91. Times**

| Operation | Algorithm | Samples | Median (ms) | 95% are below (ms) |
|---|---|---|---|---|
| Make a key pair | ML-KEM-768 | 100 | 0.1244 | 0.187 |
| Lock a secret | ML-KEM-768 | 100 | 0.0316 | 0.0323 |
| Open the secret | ML-KEM-768 | 100 | 0.0483 | 0.075 |
| Agree on a secret | X25519 | 100 | 0.0265 | 0.0368 |
| Sign 1 kB | ML-DSA-65 | 100 | 0.2316 | 0.6401 |
| Check a signature | ML-DSA-65 | 100 | 0.0792 | 0.1463 |
| Sign a KPI file (8 towers) | ML-DSA-65 + SHA3-256 | 100 | 2.2508 | 3.4998 |
| Seal a signed file | ML-KEM-768 + X25519 + HKDF + AES-256-GCM | 100 | 0.1156 | 0.2041 |
| Open a sealed file | ML-KEM-768 + X25519 + HKDF + AES-256-GCM | 100 | 0.0981 | 0.1499 |
| Check all 8 tower signatures | ML-DSA-65 + SHA3-256 | 100 | 0.8697 | 1.2661 |
| Check one approver code | scrypt | 10 | 48.7504 | 51.6748 |

<a id="tab-92"></a>
**Table 92. Sizes in bytes**

| Item | Bytes |
|---|---|
| KPI file | 19,749 |
| File with 8 tower signatures | 46,291 |
| Sealed envelope | 47,443 |
| ML-KEM-768 public key / capsule | 1,184 / 1,088 |
| X25519 public key | 32 |
| ML-DSA-65 public key / signature | 1,952 / 3,309 |
| AES-GCM tag | 16 |

<a id="tab-93"></a>
**Table 93. Integrity tests**

| Test | Expected | Result |
|---|---|---|
| Real file: seal, open, check signatures | accepted | passed |
| One bit of the sealed file changed | refused | passed |
| Sealed file renamed | refused | passed |
| Signature block damaged | refused | passed |
| One KPI value changed after signing | refused | passed |
| Signed text changed | refused | passed |

<a id="fig-xp-pqc"></a>

![Figure 117. Cryptography times and sizes on the page](manual-images/xp-pqc.jpg)

**Why this matters for 5G and 6G**

- **KPI reports stay private and unchanged** on the way from a tower to the operations centre.
- **The sender is proven:** only a registered tower can sign.
- **Harvest now, decrypt later:** data recorded today stays closed even if a future quantum computer breaks X25519.
- **What it does not do:** it does not improve signal, speed, routing, coverage, spectrum or the quantum results. It also cannot help if a tower itself is hacked.
- **Real and simulated:** the cryptography is real. The link between tower and centre is simulated inside one program.

<a id="sec-xp-attacks"></a>

## 13.9 The attacks, measured

All eight requested attacks were run, and the ninth attack of the lab as an extra. They ran on copies with throw-away keys. No network or real system was attacked.

<a id="tab-94"></a>
**Table 94. Attack results**

| Attack | Setup | Stopped | What happened | Defence | Limit |
|---|---|---|---|---|---|
| DDoS flood | bots 500, rate 10 | yes | Tower reports delivered: 12% without shields, 100% with shields. | Rate limits, quick format check, own lane for towers; PQC checks what is left | A flood bigger than the network link must be stopped by the internet provider. Time is simulated; the crypto checks are real. |
| KPI tampering | tower_id tokyo, parameter Download, value 700 | yes | 3 of 3 changed reports refused; the real report was accepted. | AES-256-GCM tag, ML-DSA-65 signature | A tower that is itself hacked can sign false values. |
| Replay | tower_id tokyo | yes | The old report was refused; both real reports were accepted. | Signed report number and 5-minute time window | The last report number is kept in memory only. |
| Fake tower | tower_id tokyo | yes | 2 of 2 fake towers refused. | ML-DSA-65 signature against the registered tower key | All private keys are on one computer in this demo. |
| Harvest now, decrypt later | tower_id tokyo, guesses 2000 | yes | X25519-only lock: opened. Hybrid lock: still closed after 2000 guesses with the X25519 secret known. | ML-KEM-768 next to X25519, mixed by HKDF | No quantum computer is used: the lab hands the X25519 secret to the attacker. ML-KEM is young, so X25519 stays as a second lock. |
| Downgrade | tower_id tokyo | yes | 2 of 2 weakened envelopes refused; the normal one was accepted. | Hybrid-only rule and the AES-256-GCM tag | Every tower must be updated before the old format can be switched off. |
| Approver-code guessing | guesses 20 | yes | 5 wrong guesses, then the role was locked for 60 s. | scrypt code hashes and a lock after 5 wrong codes | The lock also keeps the real person out for a minute. |
| Audit-trail rewriting | records a small test trail | yes | 3 of 3 changes found: edited record, deleted record, deletion with a stolen system key. | ML-DSA-65 signatures, SHA3-256 chain, signed count, 2-of-3 witnesses (ML-DSA-87) | Records after the newest witness checkpoint have weaker protection. |
| Steal an approver's key (extra) | stolen duty_engineer | yes | 5 of 5 attempts with one stolen key refused. The old one-person rule would have accepted it. | 2 of 3 different people must sign | Two stolen keys would be enough. |

<a id="sec-xp-video"></a>

## 13.10 Demo on a phone, and the recording checklist

The page works on a phone. **Recording view** hides everything except the experiment. No phone video exists yet: recording it is your task.

<a id="fig-mob-xp"></a>

![Figure 118. The recording view on a phone](manual-images/mob-xp.jpg)

**Checklist for the video:**

1. Close `.env` and every window with keys or approver codes. Sign out if you are signed in.
2. Open **Quantum experiments** and press **Recording view**.
3. Show the run number, goal, sheet, qubits, shots and backend above the result.
4. Press **Run it live** and film the eight learning rounds and the result.
5. For IBM, show the job number. Film the start and the result separately, because the queue can be long.
6. Show the comparison table and say that Aer is a simulator.

<a id="sec-xp-repeat"></a>

## 13.11 Repeat the experiments

```
python -m scripts.run_quantum_benchmarks inventory
python -m scripts.run_quantum_benchmarks references
python -m scripts.run_quantum_benchmarks aer
python -m scripts.run_quantum_benchmarks ai
python -m scripts.run_quantum_benchmarks forecast
python -m scripts.run_quantum_benchmarks summary
python -m experiments.noise_rehearsal
python -m scripts.run_pqc_benchmarks
python -m unittest experiments.test_experiments
```

Finished runs are skipped, and files are never overwritten: a repeated run gets the ending `_r2`. Aer uses fixed random seeds, so it gives the same counts again. To ask another AI model, set `SW_GROQ_MODEL` or `SW_CLAUDE_MODEL` and repeat the `ai` step; earlier answers are kept.

Aer is pinned to version 0.17.2, because Windows Smart App Control blocks 0.18 on this computer.

<a id="tab-95"></a>
**Table 95. Code and result files**

| File | Content |
|---|---|
| `experiments/workbooks.py` | Reads and checks every sheet |
| `experiments/problems.py` | The four goals as 9- and 12-decision problems |
| `experiments/quantum.py` | Learning, final circuit, Aer run, grading |
| `experiments/ibm.py` | Compile, send and collect IBM jobs |
| `experiments/ai_plan.py` | The AI plan for the same problem |
| `experiments/forecast_check.py` | Forecast errors and warnings |
| `experiments/compare.py` | The comparison |
| `experiments/test_experiments.py` | Offline tests |
| `api/experiment_routes.py` | The page's API and live runs |
| `frontend/src/experiments/` | The page |
| `results/quantum_benchmarks/shots_256`, `shots_512`, `shots_1024` | Every run as JSON and CSV, by goal, sheet, backend and qubits, with `run_manifest.json` |
| `results/quantum_benchmarks/references` | Problems, exact answers, simple rule and AI plans |
| `results/quantum_benchmarks/summary.csv` | All runs in one table |
| `results/pqc` | Cryptography and full attack output |

<a id="tab-96"></a>
**Table 96. New API addresses**

| Method and path | What it gives | Sign-in |
|---|---|---|
| `GET /api/experiments/overview` | Goals, inventory, summary, forecast, cryptography | no |
| `GET /api/experiments/matrix` | One row per planned run | no |
| `GET /api/experiments/case` | One case with all methods | no |
| `GET /api/experiments/export` | All results as CSV | no |
| `POST /api/experiments/live` | Starts a live run | only for IBM |
| `GET /api/experiments/live/{run_id}` | Progress and result of a live run | no |

<a id="sec-xp-open"></a>

## 13.12 Requirements and open work

<a id="tab-97"></a>
**Table 97. Requirements matrix**

| Requirement | KPI optimisation | Traffic routing | Tower placement | Spectrum allocation |
|---|---|---|---|---|
| Defined as a 9- and 12-qubit problem | done | done | done | done |
| Aer, 54 runs each | done | done | done | done |
| AI plan, 18 problems each | 18 of 18 | 18 of 18 | 18 of 18 | 18 of 18 |
| IBM hardware, 54 runs each | 54 of 54 | 54 of 54 | 54 of 54 | 54 of 54 |
| Exact and simple reference | done | done | done | done |
| Shown on the page | done | done | done | done |

- **Phone video:** not recorded. This needs you and your phone.
- **AI model:** repeat the test with the dashboard's usual larger model when its daily limit allows it.
- **Assumed data:** links, capacities, districts, neighbour sites and small cells are not in the workbooks. Results for routing, placement and spectrum show how the method works; they are not a plan for a real network.
- **Two approximations:** placement counts overlaps of three or more cells twice, and spectrum leaves out effects of three or more cells. The true value is always shown next to the goal score.
