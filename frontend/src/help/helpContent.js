const HELP_TOPICS = {
  "kpi-analysis": {
    title: "How KPI issues are analyzed",
    short: "Threshold rules detect breaches; an optional forecast flags likely breaches. The Analyzer explains the KPI pattern.",
    sections: [
      {
        title: "Detection",
        body: "Each demo window contains 15 per-minute samples per tower. The system averages each KPI, then applies these strict rules:",
        bullets: [
          "RSRQ < -15, SINR < 5, CQI < 5",
          "Latency > 100 ms, packet loss > 5%",
          "Throughput < 20 Mbps, congestion > 1",
          "RSRP is displayed but has no detection threshold in this demo.",
        ],
      },
      {
        title: "Cause analysis",
        body: "The Analyzer receives the breached and forecast KPIs as evidence. Related symptoms help suggest causes—for example, low SINR/RSRQ/CQI can suggest interference; high latency and packet loss can suggest backhaul problems. These are hypotheses, not proof.",
      },
      {
        title: "Forecast and limits",
        body: "After enough history, a statistical forecast can flag a KPI with at least a 40% chance of breaching within the next hour. The supplied data is static demo data, not live telemetry.",
      },
    ],
  },
  "ai-and-model": {
    title: "What the AI uses—and does not use",
    short: "The API key authorizes calls to the selected model. Incident agents send KPI evidence and the action catalog; they do not search the web.",
    sections: [
      {
        title: "API key and model",
        body: "GROQ_API_KEY (free, model openai/gpt-oss-120b) or ANTHROPIC_API_KEY (Claude, model claude-opus-5-5) authenticates the app with that provider. The key is a credential; it does not contain model knowledge or make the model search online.",
      },
      {
        title: "Incident agents",
        body: "The Analyzer receives the incident's KPI readings, breaches, forecast warnings, and recent windows. The Optimizer receives the incident and the catalog of eight permitted actions. It is instructed to return a structured plan. There is no web-search tool or RAG retrieval in this incident workflow.",
      },
      {
        title: "Where model knowledge comes from",
        body: "The model uses its training and the information included in each request. It does not look up current network conditions or verify a fix online. Plans are advisory, scored by the app, reviewed, and require human approval where policy says so.",
      },
      {
        title: "Project chatbot distinction",
        body: "The separate project chatbot uses simple keyword retrieval from project knowledge and local CSV summaries (a lightweight RAG pattern). It also does not browse the internet.",
      },
    ],
  },
  "quantum-optimizer": {
    title: "Quantum solution and scoring",
    short: "The AI and quantum plans use the same score. Quantum is not guaranteed to beat AI; exact enumeration checks the best plan for this small demo.",
    formula: "score(x) = sum_i((benefit_i - cost_i) * x_i)\n          - sum_{i<j}((overlap_ij + conflict_ij + 0.6) * x_i * x_j)\nbenefit_i = 10 * sum_k(effect_i,k * weight_k)",
    sections: [
      {
        title: "What the formula means",
        bullets: [
          "xᵢ is 1 if action i is selected, otherwise 0.",
          "weightₖ is larger for more serious KPI breaches; forecast-only risks receive a smaller weight.",
          "Each action earns benefit for the KPIs it helps and pays its fixed cost.",
          "Pair penalties reduce the score for duplicated benefits, conflicting actions, and the 0.6 coordination cost.",
          "A higher score is better. The quantum solver minimizes the equivalent energy, −score(x).",
        ],
      },
      {
        title: "Small example",
        body: "Suppose SINR is the only breached KPI and its weight is 0.8. Reducing neighbour power has SINR effect 0.7 and cost 1.5: benefit = 10 × 0.7 × 0.8 = 5.6, so its score alone is 4.1. Antenna tilt has SINR effect 0.5 and cost 1.5: its score alone is 2.5. Together they overlap on SINR: overlap = 10 × 0.5 × 0.5 × 0.8 = 2.0, plus 0.6 coordination cost. Together score 4.1 + 2.5 − 2.0 − 0.6 = 4.0, so power alone scores slightly higher.",
      },
      {
        title: "How the quantum answer is checked",
        body: "Each of the eight actions is one simulated qubit, giving 256 possible plans. BF-DCQO samples plans on an ideal state-vector simulator; the app also scores all 256 plans to know the exact optimum. It compares AI's and quantum's scores against that optimum. This verifies which plan scores best under this model—it does not prove quantum is better than AI or faster than classical computing.",
      },
    ],
  },
  "post-quantum-crypto": {
    title: "Post-quantum cryptography in this demo",
    short: "Classical software uses NIST-standardized algorithms intended to resist attacks from future large-scale quantum computers.",
    sections: [
      {
        title: "Signed plans and decisions",
        body: "ML-DSA-65 (FIPS 204) signs agent plans and human actions. The audit trail also chains records with SHA3-256; a signed record count shows if the newest records were deleted. Verification detects changed, deleted or reordered records. Approver codes authenticate a person and are stored as scrypt hashes.",
      },
      {
        title: "KPI file protection",
        body: "For the simulated tower-to-NOC transfer, each tower first signs its own samples with ML-DSA-65. Then ML-KEM-768 (FIPS 203) is combined with X25519 to derive a shared key. HKDF-SHA-256 derives the AES-256-GCM key; AES-GCM encrypts the file and checks its integrity before ingestion.",
      },
      {
        title: "Important limitation",
        body: "These cryptographic algorithms run on ordinary computers; no quantum computer is involved. The tower-to-NOC transfer is simulated locally, not a real network link.",
      },
      {
        title: "Try to break it: the Attack lab",
        body: "The Attack lab tab runs eight attacks on a copy of the link: a DDoS flood, changing a KPI value, replaying an old report, a fake tower, harvest now decrypt later, a downgrade, guessing an approver code and rewriting the audit trail. Each shows which check stopped it. PQC does not stop a flood by itself: rate limits and a quick format check do, and PQC makes sure no fake file is ever believed.",
      },
    ],
  },
  "network-planning": {
    title: "Network planning",
    short: "Three advisory tools use KPI data and a synthetic network layout to plan routing, tower coverage, and spectrum.",
    sections: [
      {
        title: "Routing and congestion",
        body: "Splits tower traffic across fiber and microwave paths to reduce overloaded links and estimated delay.",
      },
      {
        title: "Tower placement",
        body: "Suggests candidate sites to cover modeled demand; disaster scenarios can remove failed towers and plan emergency coverage.",
      },
      {
        title: "Spectrum allocation",
        body: "Assigns channels or sub-bands to reduce interference while estimating capacity.",
      },
      {
        title: "Data and limits",
        body: "The planners combine recent demo KPI readings with a synthetic topology. Their recommendations are advisory; they do not configure real network equipment. Quantum planning is optional and is also simulated.",
      },
    ],
  },
};

const HELP_ORDER = Object.keys(HELP_TOPICS);

export { HELP_ORDER, HELP_TOPICS };
