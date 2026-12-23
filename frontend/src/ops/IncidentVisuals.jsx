// Visual explanations for each step of an incident. Every number comes from the incident or Qiskit run data.
import {
  AlertOctagon, Atom, Bot, Brain, Check, CheckCircle2, Clock, Cpu, FileText, Gauge, Radio, ShieldCheck,
  Trophy, UserCheck, Wrench, X,
} from "lucide-react";
import { num } from "../api.js";
import { fmt, KPI_BY_KEY } from "../kpi.js";

// The 8 candidate fixes, in qubit order (qubit 0 = first bit of the bitstring).
const FIXES = [
  ["tilt", "Antenna tilt"], ["power", "Neighbour power"], ["subband", "Cleaner sub-band"], ["loadbalance", "Load-balance"],
  ["reroute", "Reroute backhaul"], ["qos", "QoS shaping"], ["carrier", "Extra carrier"], ["smallcell", "Small cell"],
];

// Display ranges for the bullet bars (only for drawing; the limit comes from kpi.js).
const RANGE = {
  RSRP: [-130, -60], RSRQ: [-25, -3], SINR: [-10, 30], Latency: [0, 250], PacketLoss: [0, 20],
  Throughput: [0, 300], CQI: [0, 15], Congestion: [0, 5],
};
const clamp = (v) => Math.max(0, Math.min(100, v));
const pos = (key, value) => {
  const [lo, hi] = RANGE[key] || [0, 100];
  return clamp(((value - lo) / (hi - lo)) * 100);
};
const pct1 = (v) => `${(v * 100).toFixed(1)}%`;

/* ---------- 1. What went wrong: value vs limit ---------- */
function BreachBars({ incident }) {
  const breaches = incident.detection.breaches;
  if (!breaches.length) return null;
  return (
    <figure className="viz breach-viz" aria-label="Each broken KPI compared with its limit">
      <figcaption><Gauge size={14} aria-hidden="true" /> How far each value is past its limit</figcaption>
      {breaches.map((b) => {
        const kpi = KPI_BY_KEY[b.metric];
        const limitAt = pos(b.metric, b.threshold);
        const below = b.operator === "<";
        const valueAt = pos(b.metric, b.value);
        const worst = incident.worst?.[b.metric];
        return (
          <div className="bb-row" key={b.label}>
            <div className="bb-name"><b>{kpi.name}</b><small>{kpi.short}</small></div>
            <div className="bb-track" role="img"
              aria-label={`${kpi.name}: ${fmt(b.metric, b.value)} ${kpi.unit}, limit ${b.threshold}`}>
              <span className="bb-zone bb-bad" style={below ? { left: 0, width: `${limitAt}%` } : { left: `${limitAt}%`, right: 0 }} />
              <span className="bb-zone bb-ok" style={below ? { left: `${limitAt}%`, right: 0 } : { left: 0, width: `${limitAt}%` }} />
              <span className="bb-limit" style={{ left: `${limitAt}%` }}><em>limit {b.threshold}</em></span>
              {Number.isFinite(worst) && <span className="bb-worst" style={{ left: `${pos(b.metric, worst)}%` }} title={`Worst minute ${fmt(b.metric, worst)}`} />}
              <span className="bb-value" style={{ left: `${valueAt}%` }} />
            </div>
            <div className="bb-num bad">{fmt(b.metric, b.value)} <small>{kpi.unit}</small></div>
          </div>
        );
      })}
      <div className="viz-legend">
        <span><i className="lg-dot lg-value" /> 15-minute average</span>
        <span><i className="lg-dot lg-worst" /> worst minute</span>
        <span><i className="lg-bar lg-bad" /> bad zone</span>
        <span><i className="lg-bar lg-ok" /> healthy zone</span>
      </div>
    </figure>
  );
}

/* ---------- 2. Why did it happen: evidence -> cause ---------- */
function CauseMap({ analysis }) {
  const evidence = analysis.evidence || [];
  if (!evidence.length) return null;
  const rowH = 58;
  const h = evidence.length * rowH;
  const levels = ["low", "medium", "high"];
  const level = Math.max(0, levels.indexOf(String(analysis.confidence).toLowerCase()));
  return (
    <figure className="viz cause-viz" aria-label="Evidence the AI used and the cause it suggests">
      <figcaption><Brain size={14} aria-hidden="true" /> Evidence → likely cause</figcaption>
      <div className="cm-grid">
        <ul className="cm-evidence">
          {evidence.map((e) => {
            const kpi = KPI_BY_KEY[e.kpi];
            return (
              <li key={e.kpi} style={{ height: rowH }} title={e.reason}>
                <span className="cm-kpi">{kpi?.name || e.kpi}</span>
                <b>{num(e.value, 2)} {kpi?.unit}</b>
              </li>
            );
          })}
        </ul>
        <svg className="cm-links" viewBox={`0 0 100 ${h}`} preserveAspectRatio="none" style={{ height: h }} aria-hidden="true">
          {evidence.map((e, i) => {
            const y = rowH * (i + 0.5);
            return <path key={e.kpi} d={`M0 ${y} C 50 ${y}, 50 ${h / 2}, 100 ${h / 2}`} />;
          })}
        </svg>
        <div className="cm-cause" style={{ minHeight: Math.min(h, 200) }}>
          <span className="cm-icon"><Bot size={18} aria-hidden="true" /></span>
          <small>Likely cause</small>
          <p>{analysis.likely_cause}</p>
          <div className="cm-conf" aria-label={`Confidence ${analysis.confidence}`}>
            <span>Confidence</span>
            {levels.map((l, i) => <i key={l} className={i <= level ? "on" : ""} />)}
            <b>{analysis.confidence}</b>
          </div>
        </div>
      </div>
    </figure>
  );
}

/* ---------- 3. Two answers: which fixes each plan picked ---------- */
function FixMatrix({ ai, quantum, best }) {
  const pick = (plan) => new Set(plan.actions.map((a) => a.id));
  const cols = [
    ["ai", "AI", Bot, pick(ai)],
    ["q", "Quantum", Atom, pick(quantum)],
    ["best", "Best of all 256", Trophy, new Set(best || [])],
  ];
  const helps = Object.fromEntries([...ai.actions, ...quantum.actions].map((a) => [a.id, a.helps]));
  return (
    <figure className="viz fix-viz" aria-label="Which of the 8 possible fixes each plan chose">
      <figcaption><Wrench size={14} aria-hidden="true" /> The 8 possible fixes and who picked which</figcaption>
      <div className="fm-table" role="table">
        <div className="fm-row fm-head" role="row">
          <span role="columnheader">Fix</span>
          {cols.map(([k, label, Icon]) => <span key={k} role="columnheader" className={`fm-col-${k}`}><Icon size={13} aria-hidden="true" /> {label}</span>)}
        </div>
        {FIXES.map(([id, label], i) => (
          <div className="fm-row" role="row" key={id}>
            <span role="cell" className="fm-fix"><code>q{i}</code> {label}{helps[id] && <small>fixes {helps[id].join(", ")}</small>}</span>
            {cols.map(([k, , , set]) => (
              <span role="cell" key={k} className={`fm-cell fm-col-${k}`}>
                {set.has(id) ? <i className="fm-on" aria-label="chosen"><Check size={13} /></i> : <i className="fm-off" aria-label="not chosen" />}
              </span>
            ))}
          </div>
        ))}
      </div>
      <p className="viz-note">A tick means the plan uses that fix. The last column is the best plan, found by checking all 256 combinations on a normal computer.</p>
    </figure>
  );
}

/* ---------- 4. AI vs Quantum head to head ---------- */
function VersusPanel({ ai, quantum, comparison }) {
  const breached = (p) => p.evaluation.kpis_addressed.length + p.evaluation.kpis_unaddressed.length;
  const maxScore = Math.max(ai.evaluation.score, quantum.evaluation.score, comparison?.best_possible_score || 0) || 1;
  const maxTime = Math.max(ai.runtime_ms || 0, quantum.runtime_ms || 0) || 1;
  const rows = [
    { label: "Plan score", hint: "higher is better", a: ai.evaluation.score, q: quantum.evaluation.score, w: (v) => (v / maxScore) * 100, show: (v) => v, better: "high" },
    { label: "Share of best plan", hint: "100% = best possible", a: ai.evaluation.pct_of_best, q: quantum.evaluation.pct_of_best, w: (v) => v, show: (v) => `${v}%`, better: "high" },
    { label: "Problems covered", hint: "broken KPIs a fix targets", a: ai.evaluation.kpis_addressed.length, q: quantum.evaluation.kpis_addressed.length, w: (v, p) => (v / (breached(p) || 1)) * 100, show: (v, p) => `${v} of ${breached(p)}`, better: "high" },
    { label: "Compute time", hint: "lower is better", a: ai.runtime_ms, q: quantum.runtime_ms, w: (v) => (v / maxTime) * 100, show: (v) => `${num(v)} ms`, better: "low" },
    { label: "Fixes in the plan", hint: "fewer = less work", a: ai.actions.length, q: quantum.actions.length, w: (v) => (v / 8) * 100, show: (v) => v, better: "none" },
  ];
  const win = (r) => (r.better === "none" || r.a === r.q ? "" : (r.better === "high") === (r.a > r.q) ? "a" : "q");
  const winner = comparison?.recommended;
  return (
    <figure className="viz vs-viz" aria-label="AI plan and quantum plan compared">
      <div className="vs-top">
        <div className={`vs-side vs-ai ${winner === "ai" ? "won" : ""}`}>
          <span className="vs-icon"><Bot size={22} aria-hidden="true" /></span>
          <b>AI solution</b><small>{ai.generation === "ai" ? "language model" : "rule fallback"}</small>
          {winner === "ai" && <span className="badge badge-win"><Trophy size={11} /> Recommended</span>}
        </div>
        <span className="vs-mark">VS</span>
        <div className={`vs-side vs-q ${winner === "quantum" ? "won" : ""}`}>
          <span className="vs-icon"><Atom size={22} aria-hidden="true" /></span>
          <b>Quantum solution</b><small>simulated on this computer</small>
          {winner === "quantum" && <span className="badge badge-win"><Trophy size={11} /> Recommended</span>}
        </div>
      </div>
      {rows.map((r) => {
        const w = win(r);
        return (
          <div className="vs-row" key={r.label}>
            <div className={`vs-bar left ${w === "a" ? "win" : ""}`}>
              <b>{r.show(r.a, ai)}</b><span><i style={{ width: `${clamp(r.w(r.a, ai))}%` }} /></span>
            </div>
            <div className="vs-label"><b>{r.label}</b><small>{r.hint}</small></div>
            <div className={`vs-bar right ${w === "q" ? "win" : ""}`}>
              <span><i style={{ width: `${clamp(r.w(r.q, quantum))}%` }} /></span><b>{r.show(r.q, quantum)}</b>
            </div>
          </div>
        );
      })}
      <p className="viz-note">Both plans are scored with the same formula. A brighter bar marks the better side in that row.</p>
    </figure>
  );
}

/* ---------- Qiskit: how the quantum search works ---------- */
function QubitRow({ bits }) {
  return (
    <div className="qubits" aria-label={`Answer bits ${bits}`}>
      {FIXES.map(([id, label], i) => {
        const on = bits?.[i] === "1";
        return (
          <div key={id} className={`qubit ${on ? "on" : ""}`}>
            <span className="qb-ball">{on ? 1 : 0}</span>
            <small>q{i}</small>
            <em>{label}</em>
          </div>
        );
      })}
    </div>
  );
}

function PlanSpace({ quantum, run }) {
  const report = quantum.details.report;
  const states = run?.top_states?.map((s) => ({ bits: s.bits, p: s.share, optimal: s.optimal }))
    || quantum.details.top_states.map((s) => ({ bits: s.bitstring, p: s.probability, optimal: s.bitstring === report.exact_bits }));
  const byIndex = new Map(states.map((s) => [parseInt(s.bits, 2), s]));
  const bestIdx = parseInt(report.exact_bits, 2);
  const learning = run?.learning?.map((l) => l.best_share) || report.bfdcqo.history || [];
  const bestShare = run ? run.measured_best_share : report.bfdcqo.probability_of_best;
  return (
    <figure className="viz space-viz" aria-label="How the quantum circuit searched the 256 possible plans">
      <figcaption><Atom size={14} aria-hidden="true" /> 8 fixes = 8 qubits = 256 possible plans</figcaption>
      <div className="sp-grid">
        <div>
          <div className="dots256" role="img" aria-label={`256 plans; the best is number ${bestIdx}`}>
            {Array.from({ length: 256 }, (_, i) => {
              const s = byIndex.get(i);
              return <i key={i} className={i === bestIdx ? "best" : s ? "likely" : ""} style={s && i !== bestIdx ? { opacity: 0.35 + s.p * 4 } : undefined} />;
            })}
          </div>
          <div className="viz-legend">
            <span><i className="lg-dot lg-best" /> best plan</span>
            <span><i className="lg-dot lg-likely" /> other likely answers</span>
            <span><i className="lg-dot lg-plain" /> other plans</span>
          </div>
        </div>
        <div className="sp-side">
          <p className="sp-head">The answer the circuit measures most often</p>
          <QubitRow bits={report.exact_bits} />
          <p className="sp-head">Chance of picking the best plan in one try</p>
          <div className="odds">
            <div><span>Random guess</span><span className="odds-track"><i style={{ width: `${Math.max(0.6, report.random_guess_probability * 100)}%` }} /></span><b>{pct1(report.random_guess_probability)}</b></div>
            <div className="q"><span>Quantum circuit</span><span className="odds-track"><i style={{ width: `${bestShare * 100}%` }} /></span><b>{pct1(bestShare)}</b></div>
          </div>
          {learning.length > 1 && (
            <>
              <p className="sp-head">It learns: share of shots on the best plan per round</p>
              <div className="learn" role="img" aria-label={learning.map((v) => pct1(v)).join(", ")}>
                {learning.map((v, i) => (
                  <div key={i}><span><i style={{ height: `${Math.max(3, v * 100)}%` }} /></span><b>{pct1(v)}</b><small>round {i + 1}</small></div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </figure>
  );
}

function QiskitResultViz({ run }) {
  const max = Math.max(...run.top_states.map((s) => s.share), 0.01);
  const checks = [
    ["Same circuit as our engine", run.fidelity_with_engine >= 0.9999, `fidelity ${run.fidelity_with_engine?.toFixed(4)}`],
    ["Found the best plan", run.found_optimum, run.best_bits],
    ["Same answer as the QuantumAgent", run.agrees_with_engine, run.engine_bits],
  ];
  return (
    <figure className="viz qres-viz" aria-label="Result of the latest Qiskit run">
      <figcaption><Cpu size={14} aria-hidden="true" /> Latest {run.target === "ibm" ? "IBM hardware" : "Qiskit simulator"} run · {run.shots.toLocaleString()} shots</figcaption>
      <div className="qres-checks">
        {checks.map(([label, ok, sub]) => (
          <div key={label} className={ok ? "ok" : "bad"}>
            {ok ? <CheckCircle2 size={18} aria-hidden="true" /> : <X size={18} aria-hidden="true" />}
            <span><b>{label}</b><small>{ok ? "Yes" : "No"} · <code>{sub}</code></small></span>
          </div>
        ))}
      </div>
      <p className="sp-head">Where the {run.shots.toLocaleString()} measurements landed</p>
      <div className="qres-bars">
        {run.top_states.map((s) => (
          <div key={s.bits} className={s.optimal ? "best" : ""}>
            <code>{s.bits}</code>
            <span><i style={{ width: `${(s.share / max) * 100}%` }} /></span>
            <b>{s.shots} <small>({pct1(s.share)})</small></b>
            <small className="qres-acts">{s.actions.map((a) => FIXES.find(([id]) => id === a)?.[1] || a).join(" + ") || "no fix"}{s.optimal ? " · best" : ""}</small>
          </div>
        ))}
      </div>
      <div className="odds compact">
        <div><span>Measured</span><span className="odds-track"><i style={{ width: `${run.measured_best_share * 100}%` }} /></span><b>{pct1(run.measured_best_share)}</b></div>
        <div className="q"><span>Noise-free theory</span><span className="odds-track"><i style={{ width: `${run.ideal_best_share * 100}%` }} /></span><b>{pct1(run.ideal_best_share)}</b></div>
      </div>
      <p className="viz-note">{run.shots_for_99 ? `About ${run.shots_for_99} shots are enough to see the best plan with 99% certainty. ` : ""}On real IBM hardware, noise spreads the shots over more wrong answers.</p>
    </figure>
  );
}

/* ---------- Summary report: the incident's journey ---------- */
function ReportJourney({ incident }) {
  const { detection: d, analysis, ai, quantum, comparison, reviewer, decision, brief } = incident;
  const passed = reviewer?.checks?.filter((c) => c.passed).length;
  const steps = [
    { icon: Radio, label: "Detected", done: true, value: `${d.breaches.length} KPI${d.breaches.length === 1 ? "" : "s"} broken`, sub: `urgency ${d.risk_score}/100`, tone: "bad" },
    { icon: Brain, label: "Cause found", done: !!analysis, value: analysis ? `${analysis.confidence} confidence` : "waiting", sub: analysis ? (analysis.generation === "ai" ? "by AI" : "by rules") : "" },
    { icon: Bot, label: "AI plan", done: !!ai, value: ai ? `score ${ai.evaluation.score}` : "waiting", sub: ai ? `${ai.evaluation.pct_of_best}% of best` : "" },
    { icon: Atom, label: "Quantum plan", done: !!quantum, value: quantum ? `score ${quantum.evaluation.score}` : "waiting", sub: quantum ? `${quantum.evaluation.pct_of_best}% of best` : "" },
    { icon: Trophy, label: "Recommended", done: !!comparison, value: comparison ? (comparison.recommended === "ai" ? "AI plan" : "Quantum plan") : "waiting", sub: "", tone: "win" },
    { icon: ShieldCheck, label: "Safety checks", done: !!reviewer, value: reviewer ? `${passed} of ${reviewer.checks.length} passed` : "waiting", sub: "" },
    { icon: UserCheck, label: "Human decision", done: !!decision, value: decision ? decision.decision.replace("_", " ") : "waiting", sub: decision ? decision.approver : incident.approver_name || "" },
    { icon: Wrench, label: "Fix work", done: ["in_progress", "resolved"].includes(incident.status), value: incident.status === "resolved" ? "resolved" : decision?.assignee ? "assigned" : "not started", sub: decision?.assignee || "" },
    { icon: FileText, label: "Report", done: !!brief, value: brief ? "written" : "after decision", sub: brief ? (brief.generation === "ai" ? "by AI" : "by rules") : "" },
  ];
  const current = steps.findIndex((s) => !s.done);
  return (
    <figure className="viz journey-viz" aria-label="Incident journey from detection to report">
      <figcaption><Clock size={14} aria-hidden="true" /> The incident from start to finish</figcaption>
      <ol className="journey">
        {steps.map((s, i) => {
          const Icon = s.icon;
          const state = s.done ? "done" : i === current ? "now" : "todo";
          return (
            <li key={s.label} className={`j-${state} ${s.tone ? `j-${s.tone}` : ""}`}>
              <span className="j-node"><Icon size={15} aria-hidden="true" /></span>
              <b>{s.label}</b>
              <span className="j-val">{s.value}</span>
              {s.sub && <small>{s.sub}</small>}
            </li>
          );
        })}
      </ol>
      <div className="journey-tiles">
        <div><AlertOctagon size={16} aria-hidden="true" /><span>Severity</span><b>{incident.severity}</b></div>
        <div><Gauge size={16} aria-hidden="true" /><span>Best possible score</span><b>{comparison?.best_possible_score ?? "—"}</b></div>
        <div><Trophy size={16} aria-hidden="true" /><span>Winner</span><b>{comparison ? (comparison.winner === "ai" ? "AI" : comparison.winner === "quantum" ? "Quantum" : "Tie") : "—"}</b></div>
        <div><UserCheck size={16} aria-hidden="true" /><span>Status</span><b>{incident.status.replace("_", " ")}</b></div>
      </div>
    </figure>
  );
}

export { BreachBars, CauseMap, FixMatrix, PlanSpace, QiskitResultViz, ReportJourney, VersusPanel };
