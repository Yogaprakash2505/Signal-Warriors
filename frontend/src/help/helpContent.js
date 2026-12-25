const HELP_TOPICS = {
  "kpi-analysis": {
    title: "How KPI issues are analyzed",
    short: "AI compares each location's KPIs with what is normal and decides if there is a problem. A forecast looks one hour ahead.",
    sections: [
      {
        title: "Learning what is normal",
        body: "There are no hand-written limits. An anomaly model learned from 2,512 older windows of your KPI data: the average of each KPI, how much it varies, and the point that only the worst 10% of windows go past (the learned limit).",
        bullets: [
          "Bad when low: signal strength, download speed, upload speed, video quality",
          "Bad when high: delay, jitter, internet ping, congestion, dropped connections, handovers",
          "For information only: voice over 5G, phone temperature, battery, data used, connected time",
        ],
      },
      {
        title: "The AI decides",
        body: "For every 15-minute file the AI gets the evidence for all 8 locations in one call. It returns healthy, medium or high, which KPIs are bad, and why. Two checks keep it honest: it can only name KPIs that really are worse than normal, and it cannot lower a window that the anomaly model rates high. If the AI cannot be reached, the anomaly model decides and the page says so.",
      },
      {
        title: "Unusualness score",
        body: "A score of 90 means this window is worse than 90% of the past windows. It is not a percentage of broken equipment.",
      },
      {
        title: "Cause analysis",
        body: "The Analyzer receives the bad KPIs as evidence. Weak signal with dropped connections suggests poor coverage; high delay, jitter and ping suggest a slow transport link; congestion with slow speed suggests too many users. These are hypotheses, not proof.",
      },
      {
        title: "Recorded data and the live feed",
        body: "The 15-minute files hold unchanged rows from your KPI workbooks, played on a demo schedule. The live telemetry panel is simulated around the same averages. It is not radio telemetry, it is checked by the anomaly model only, and it does not open incidents.",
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
        body: "The DetectionAgent receives how far each KPI is from normal and decides which locations have a problem. The Analyzer receives the incident's KPI readings, bad KPIs, forecast warnings, and recent windows. The Optimizer receives the incident and the catalog of eight permitted actions. It is instructed to return a structured plan. There is no web-search tool or RAG retrieval in this incident workflow.",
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
          "weightₖ is larger for KPIs that are further from normal; forecast-only risks receive a smaller weight.",
          "Each action earns benefit for the KPIs it helps and pays its fixed cost.",
          "Pair penalties reduce the score for duplicated benefits, conflicting actions, and the 0.6 coordination cost.",
          "A higher score is better. The quantum solver minimizes the equivalent energy, −score(x).",
        ],
      },
      {
        title: "Small example",
        body: "Suppose dropped connections is the only bad KPI and its weight is 0.8. Reducing neighbour power has effect 0.6 on it and cost 1.5: benefit = 10 × 0.6 × 0.8 = 4.8, so its score alone is 3.3. Antenna tilt has effect 0.4 and cost 1.5: benefit 3.2, score alone 1.7. Together they overlap: 10 × 0.5 × 0.4 × 0.8 = 1.6, plus 0.6 coordination cost. Together they score 3.3 + 1.7 − 1.6 − 0.6 = 2.8, so power alone is the better plan.",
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
        body: "The Attack lab tab runs nine attacks on a copy of the link: a DDoS flood, changing a KPI value, replaying an old report, a fake tower, harvest now decrypt later, a downgrade, guessing an approver code, stealing one approver's key (blocked by the 2-of-3 approval group) and rewriting the audit trail. Each shows which check stopped it. PQC does not stop a flood by itself: rate limits and a quick format check do, and PQC makes sure no fake file is ever believed.",
      },
    ],
  },
  "network-planning": {
    title: "Network planning",
    short: "Three advisory tools use the current KPI values of the 8 locations to plan routing, tower coverage, and spectrum.",
    sections: [
      {
        title: "Routing and congestion",
        body: "Splits each location's traffic across land fiber and sea cable paths to the core, to avoid overloaded links. The delay of a link comes from the real distance between the cities, plus waiting time when the link is busy.",
      },
      {
        title: "Tower placement",
        body: "Plans all 8 cities together and shows which one needs a new site most. A weaker measured signal means the site reaches less far. Disaster scenarios switch off sites and plan emergency cells.",
      },
      {
        title: "Spectrum allocation",
        body: "Cells only disturb each other inside one city, so you pick a location. The plan gives each cell the full band or a part of it, using that location's download speed, signal and congestion.",
      },
      {
        title: "Data and limits",
        body: "From your KPI files: traffic (download speed), congestion, signal and data used, averaged over the last 2 hours. Assumed: the core in Singapore, the links and their capacity, the city districts, neighbour sites and small cells, because the KPI files do not have them. Their recommendations are advisory; they do not configure real network equipment. Quantum planning is optional and is also simulated.",
      },
    ],
  },
};

const HELP_ORDER = Object.keys(HELP_TOPICS);

export { HELP_ORDER, HELP_TOPICS };
