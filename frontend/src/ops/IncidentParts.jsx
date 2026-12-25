import {
  AlertOctagon, AlertTriangle, ArrowRight, Atom, Ban, Bot, Check, CheckCircle2, CircleCheck, Clock, Equal, FileText, Loader2,
  Minus, ShieldCheck, Trophy, UserCheck, Wrench, X,
} from "lucide-react";
import { TableScroll } from "../ui.jsx";
import { HelpTip } from "../help/Help.jsx";
import { clock, num, ROLE_LABELS, STATUS_LABELS, windowTime } from "../api.js";
import { fmt, KPI_BY_KEY, ruleText } from "../kpi.js";
import { QiskitCard } from "./QiskitCard.jsx";
import { BreachBars, CauseMap, FixMatrix, ReportJourney, VersusPanel } from "./IncidentVisuals.jsx";

const WHO = {
  detection: "AI", analyzer: "AI", optimizer: "AI", quantum: "Quantum computer (simulated)",
  comparison: "Calculation", reviewer: "Rules + AI", approval: "Person (approver)", work: "Person (engineer)", brief: "AI",
};
const STAGE_STATUS = {
  pending: "Not started", running: "Working…", done: "Done", ai_unavailable: "Done (AI unavailable, rule-based used)",
  waiting: "Waiting for a person", skipped: "Not needed", error: "Error",
};

const STATUS_ICONS = { analyzing: Loader2, awaiting_approval: UserCheck, approved: Wrench, in_progress: Wrench, resolved: CheckCircle2, rejected: Ban, error: X };
const SEVERITY = {
  high: ["High severity", AlertOctagon], medium: ["Medium severity", AlertTriangle], low: ["Low · predicted", Clock], healthy: ["Healthy", CheckCircle2],
};

function StatusPill({ status }) {
  const Icon = STATUS_ICONS[status];
  return <span className={`pill pill-${status}`}>{Icon && <Icon size={12} aria-hidden="true" className={status === "analyzing" ? "spin" : ""} />}{STATUS_LABELS[status] || status}</span>;
}

function SeverityPill({ severity }) {
  const [label, Icon] = SEVERITY[severity] || [severity, null];
  return <span className={`pill sev-${severity}`}>{Icon && <Icon size={12} aria-hidden="true" />}{label}</span>;
}

function Step({ number, question, explain, topic, icon: Icon, badge, children, className = "" }) {
  return (
    <section className={`card step-card ${className}`}>
      <header className="step-head">
        <span className="step-number">{number}</span>
        <div className="step-titles">
          <h3>{Icon && <Icon size={15} />} {question} <HelpTip topic={topic} label={question} /></h3>
          {explain && <p>{explain}</p>}
        </div>
        {badge && <div className="step-badge">{badge}</div>}
      </header>
      <div className="step-body">{children}</div>
    </section>
  );
}

function SourceBadge({ generation, message }) {
  if (generation === "ai") return <span className="badge badge-ai">Written by AI</span>;
  return <span className="badge badge-fallback" title={message || ""}>Rule-based (AI unavailable)</span>;
}

function Waiting() {
  return <p className="note"><Minus size={12} /> Waiting for the previous step…</p>;
}

/* ---------- progress timeline ---------- */
function ProgressTimeline({ incident }) {
  return (
    <section className="card">
      <header className="card-head"><h3>Incident progress</h3></header>
      <ol className="timeline">
        {incident.stages.map((stage, index) => (
          <li key={stage.key} className={`tl tl-${stage.status}`}>
            <span className="tl-dot">{stage.status === "done" || stage.status === "ai_unavailable" ? <Check size={12} /> : index + 1}</span>
            <div className="tl-body">
              <div className="tl-line"><strong>{stage.label}</strong><span className="tl-who">{WHO[stage.key]}</span><span className={`tl-status tls-${stage.status}`}>{STAGE_STATUS[stage.status]}</span>{stage.duration_ms ? <span className="muted small">{num(stage.duration_ms)} ms</span> : null}</div>
              {stage.summary && <p>{stage.summary}</p>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

/* ---------- step 1 ---------- */
function DetectedBy({ detection }) {
  return detection.generation === "ai"
    ? <span className="badge badge-ai">{detection.safety_raised ? "AI + safety check" : "Decided by AI"}</span>
    : <span className="badge" title="The AI could not be reached, so the anomaly model decided">Anomaly model · AI unavailable</span>;
}

function DetectionCard({ incident }) {
  const d = incident.detection;
  return (
    <Step number={1} question="What went wrong?" topic="kpi-analysis" badge={<DetectedBy detection={d} />}
      explain="The AI compares every KPI with what is normal and decides. A forecast can add early warnings.">
      <p className="detect-reason">{d.reason}</p>
      <div className="facts">
        <span>Location <b>{incident.tower_name}</b></span>
        <span>Window <b>{windowTime(incident.window_start)}</b></span>
        <span><SeverityPill severity={d.severity} /></span>
        <span>Unusualness <b>{d.risk_score}/100</b></span>
        {incident.recurrences.length > 0 && <span>Still bad in <b>{incident.recurrences.length} later window(s)</b></span>}
      </div>
      <BreachBars incident={incident} />
      {d.breaches.length > 0 && (
        <details><summary>Exact values ({d.breaches.length})</summary>
        <ul className="problem-list">
          {d.breaches.map((b) => {
            const kpi = KPI_BY_KEY[b.metric];
            return (
              <li key={b.label}>
                <span className="problem-name">{kpi.name} <small>({kpi.short})</small></span>
                <span className="problem-value bad">{fmt(b.metric, b.value)} {kpi.unit}</span>
                <span className="problem-rule">{ruleText(b.metric)}</span>
                <span className="problem-worst">worst phone: {fmt(b.metric, incident.worst[b.metric])} {kpi.unit}</span>
              </li>
            );
          })}
        </ul>
        </details>
      )}
      {d.predicted.length > 0 && (
        <ul className="problem-list predicted">
          {d.predicted.map((p) => (
            <li key={p.label}>
              <span className="problem-name">{KPI_BY_KEY[p.metric].name} may go bad</span>
              <span className="problem-value">{Math.round(p.probability * 100)}% chance</span>
              <span className="problem-rule">within {p.minutes_ahead} minutes</span>
            </li>
          ))}
        </ul>
      )}
      {d.forecast_status === "insufficient_history" && (
        <p className="note">The next-hour forecast starts once 12 windows (3 hours) of data are collected; {d.history_points} so far.</p>
      )}
    </Step>
  );
}

/* ---------- step 2 ---------- */
function AnalysisCard({ analysis }) {
  return (
    <Step number={2} question="Why did it happen?" topic="ai-and-model" icon={Bot}
      badge={analysis && <SourceBadge {...analysis} />}
      explain="The Analyzer uses KPI evidence to suggest a likely cause; it does not search the web.">
      {!analysis ? <Waiting /> : (
        <>
          {analysis.evidence.length > 0 ? <CauseMap analysis={analysis} /> : (
            <><p className="answer">{analysis.likely_cause}</p><div className="facts"><span>Confidence <b>{analysis.confidence}</b></span></div></>
          )}
          {analysis.evidence.length > 0 && (
            <details><summary>Why each piece of evidence matters ({analysis.evidence.length})</summary>
              <ul className="plain-list">{analysis.evidence.map((e) => <li key={e.kpi}><b>{KPI_BY_KEY[e.kpi]?.name || e.kpi} = {num(e.value, 2)}</b>: {e.reason}</li>)}</ul>
            </details>
          )}
          {analysis.message && <p className="note">{analysis.message}</p>}
        </>
      )}
    </Step>
  );
}

/* ---------- step 3 ---------- */
function PlanColumn({ kind, plan, recommended }) {
  const isAI = kind === "ai";
  return (
    <div className={`plan ${recommended ? "plan-best" : ""}`}>
      <div className="plan-head">
        <span className={`plan-icon ${isAI ? "plan-ai" : "plan-q"}`}>{isAI ? <Bot size={16} /> : <Atom size={16} />}</span>
        <div>
          <strong>{isAI ? "AI solution" : "Quantum solution"} <HelpTip topic={isAI ? "ai-and-model" : "quantum-optimizer"} /></strong>
          <small>{isAI ? (plan.generation === "ai" ? "Language model chose the fixes" : "AI unavailable: simple rule chose the fixes") : "BF-DCQO algorithm on a simulated quantum computer"}</small>
        </div>
        {recommended && <span className="badge badge-win"><Trophy size={11} /> Best</span>}
      </div>
      {plan.actions.length === 0 ? <p className="note">No fix needed: keep monitoring.</p> : (
        <ol className="fix-list">
          {plan.actions.map((a) => (
            <li key={a.id}>
              <strong>{a.title}</strong>
              <span>{a.description}</span>
              <small>Fixes: {a.helps.join(", ")} · Done by: {ROLE_LABELS[a.owner_role] || a.owner_role} · Risk: <b className={`risk-${a.risk}`}>{a.risk}</b></small>
            </li>
          ))}
        </ol>
      )}
      <div className="plan-score">
        <span>Plan score <b>{plan.evaluation.score}</b></span>
        <span>Best possible reached <b>{plan.evaluation.pct_of_best}%</b></span>
        <span>Problems covered <b>{plan.evaluation.kpis_addressed.length}/{plan.evaluation.kpis_addressed.length + plan.evaluation.kpis_unaddressed.length}</b></span>
      </div>
    </div>
  );
}

// Both plans are scored by the same objective; the bar is "% of the best possible plan".
function ScoreCompare({ ai, quantum }) {
  const rows = [["ai", "AI plan", Bot, ai], ["q", "Quantum plan", Atom, quantum]];
  return (
    <figure className="score-compare" aria-label="Plan scores compared">
      {rows.map(([key, name, Icon, plan]) => (
        <div key={key} className={`sc-line sc-${key}`}>
          <span><Icon size={15} aria-hidden="true" /> {name}</span>
          <span className="sc-track" role="img" aria-label={`${name}: ${plan.evaluation.pct_of_best}% of the best possible plan`}>
            <i style={{ width: `${Math.max(0, Math.min(100, plan.evaluation.pct_of_best))}%` }} />
          </span>
          <b>{plan.evaluation.pct_of_best}% · {plan.evaluation.score}</b>
        </div>
      ))}
      <p>Bar = share of the best possible plan's score (same scoring for both). Right: % of best · plan score.</p>
    </figure>
  );
}

function SolutionsCard({ incident }) {
  const { ai, quantum, comparison } = incident;
  const same = ai && quantum && ai.actions.map((a) => a.id).join() === quantum.actions.map((a) => a.id).join();
  return (
    <Step number={3} question="What should we do? Two answers" topic="quantum-optimizer"
      explain="AI proposes from the action catalog; quantum scores combinations using the same objective.">
      {!ai || !quantum ? <Waiting /> : (
        <>
          {ai.issue_summary && <p className="answer">{ai.issue_summary}</p>}
          <ScoreCompare ai={ai} quantum={quantum} />
          <FixMatrix ai={ai} quantum={quantum} best={comparison?.best_possible_actions} />
          <details><summary>Step-by-step fixes of each plan</summary>
          <div className="plans">
            <PlanColumn kind="ai" plan={ai} recommended={comparison?.recommended === "ai"} />
            <PlanColumn kind="quantum" plan={quantum} recommended={comparison?.recommended === "quantum"} />
          </div>
          </details>
          {same && (
            <div className="info-box">
              <Equal size={15} />
              <div>
                <b>Both chose the same fixes. That is expected here.</b> With 8 possible fixes there are only 256 possible plans,
                and the dashboard checks all 256 to find the best one. Both methods found that best plan, and no method can beat the best.
                Quantum computing could only help on far bigger problems (millions of combinations), which is not proven on today's hardware.
              </div>
            </div>
          )}
          <div className={`approval-flag ${ai.human_approval_required ? "approval-yes" : "approval-no"}`}>
            <UserCheck size={14} /> Human approval {ai.human_approval_required ? "needed" : "not needed"}: {ai.approval_reason}
          </div>
          <details>
            <summary>Technical details</summary>
            <div className="tech">
              <p><b>AI:</b> {ai.method}. {ai.rationale} ({num(ai.runtime_ms)} ms)</p>
              {ai.message && <p className="note">{ai.message}</p>}
              <p><b>Quantum:</b> {quantum.rationale}</p>
              <p>{quantum.details.qubits} qubits · {quantum.details.report.bfdcqo.circuit} · {quantum.details.two_qubit_gates} two-qubit gates · {quantum.details.shots} measurements ("shots") · {num(quantum.runtime_ms)} ms. {quantum.details.backend}.</p>
              <TableScroll label="Quantum methods compared"><table className="table">
                <thead><tr><th>Quantum method</th><th>Found the best plan?</th><th>Chance per run</th><th>Time</th></tr></thead>
                <tbody>
                  {[["BF-DCQO (2024), used", quantum.details.report.bfdcqo], ["QAOA (2014), baseline", quantum.details.report.qaoa]].filter(([, run]) => run).map(([label, run]) => (
                    <tr key={label}><td>{label}</td><td>{run.optimal ? "Yes" : `No, ${run.gap_pct}% short`}</td><td>{(run.probability_of_best * 100).toFixed(1)}%</td><td>{num(run.runtime_ms)} ms</td></tr>
                  ))}
                </tbody>
              </table></TableScroll>
              <p className="small muted">Random guessing finds the best plan {(quantum.details.report.random_guess_probability * 100).toFixed(1)}% of the time. Most likely answers of the final BF-DCQO circuit:</p>
              <TableScroll label="Most likely measured answers"><table className="table">
                <thead><tr><th>Measured result</th><th>Fixes</th><th>Chance per run</th><th>Score</th></tr></thead>
                <tbody>{quantum.details.top_states.map((s) => <tr key={s.bitstring}><td><code>{s.bitstring}</code></td><td>{s.actions.join(", ") || "none"}</td><td>{(s.probability * 100).toFixed(1)}%</td><td>{s.score}</td></tr>)}</tbody>
              </table></TableScroll>
            </div>
          </details>
        </>
      )}
    </Step>
  );
}

/* ---------- step 4 ---------- */
function ComparisonCard({ comparison, ai, quantum }) {
  return (
    <Step number={4} question="AI vs Quantum: which answer is better, and why?" topic="quantum-optimizer" icon={Trophy}
      badge={comparison && <span className="badge badge-win">Best: {comparison.recommended === "ai" ? "AI solution" : "Quantum solution"}</span>}
      explain="Both plans use the same score; quantum is not guaranteed to beat AI.">
      {!comparison ? <Waiting /> : (
        <>
          <p className="verdict">{comparison.headline}</p>
          {ai && quantum && <VersusPanel ai={ai} quantum={quantum} comparison={comparison} />}
          <ul className="plain-list">{comparison.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <details>
            <summary>Full comparison table</summary>
            <TableScroll label="Full comparison"><table className="table compare-table">
              <thead><tr><th>What is compared</th><th>AI solution</th><th>Quantum solution</th><th>Better</th></tr></thead>
              <tbody>
                {comparison.rows.map((row) => (
                  <tr key={row.criterion}>
                    <td><strong>{row.criterion}</strong><small>{row.explanation}</small></td>
                    <td>{row.better === "ai" && <CircleCheck size={13} className="win" />} {row.ai}</td>
                    <td>{row.better === "quantum" && <CircleCheck size={13} className="win" />} {row.quantum}</td>
                    <td>{{ ai: "AI", quantum: "Quantum", equal: "Equal", info: "—" }[row.better]}</td>
                  </tr>
                ))}
              </tbody>
            </table></TableScroll>
          </details>
        </>
      )}
    </Step>
  );
}

/* ---------- step 5 ---------- */
function ReviewCard({ reviewer }) {
  return (
    <Step number={5} question="Is the plan safe to send to a person?" icon={ShieldCheck}
      badge={reviewer && <SourceBadge {...reviewer} />}>
      {!reviewer ? <Waiting /> : (
        <>
          <p className={`verdict ${reviewer.verdict === "ready_for_approval" ? "" : "warn"}`}>
            {reviewer.verdict === "ready_for_approval" ? "All checks passed: sent to a person for approval." : "Some checks failed: the approver must read them carefully."}
          </p>
          <ul className="check-list">
            {reviewer.checks.map((c) => (
              <li key={c.name} className={c.passed ? "pass" : "fail"}>
                {c.passed ? <Check size={14} /> : <X size={14} />} <b>{c.name}</b> <span>{c.detail}</span>
              </li>
            ))}
          </ul>
          {reviewer.notes.length > 0 && <ul className="plain-list">{reviewer.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
        </>
      )}
    </Step>
  );
}

/* ---------- step 6 ---------- */
function ApprovalCard({ incident }) {
  const decision = incident.decision;
  return (
    <Step number={6} question="Who decides, and who fixes it?" icon={UserCheck} badge={<StatusPill status={incident.status} />}>
      {incident.status === "analyzing" && <p className="note">The agents are still working{incident.rework_count ? " on the requested changes" : ""}…</p>}
      {!decision && incident.status === "awaiting_approval" && (
        <div className="info-box warn-box">
          <UserCheck size={15} />
          <div>Waiting for <b>{incident.approver_name}</b> to decide. {incident.approval_reason}{" "}
            <a href={`#/approvals/${incident.id}`}>Open in the Human approval tab <ArrowRight size={12} /></a></div>
        </div>
      )}
      {decision && (
        <ul className="plain-list">
          <li><b>Decision:</b> {decision.decision === "auto_approved" ? "approved automatically (low-risk plan)" : decision.decision} by {decision.approver} ({decision.approver_role}) at {clock(decision.decided_at)}</li>
          {decision.solution && <li><b>Chosen:</b> {decision.solution === "ai" ? "AI solution" : "Quantum solution"}</li>}
          {decision.comment && <li><b>Comment:</b> “{decision.comment}”</li>}
          {decision.assignee && <li><Wrench size={12} /> <b>Assigned to:</b> {decision.assignee} ({decision.assignee_role}) · work status: <StatusPill status={incident.status} /></li>}
        </ul>
      )}
      {incident.log.length > 0 && (
        <details>
          <summary>History of this incident ({incident.log.length})</summary>
          <ul className="plain-list log">{incident.log.map((entry, i) => <li key={i}><time>{clock(entry.at)}</time> <b>{entry.actor}</b>: {entry.action}{entry.note ? ` (${entry.note})` : ""}</li>)}</ul>
        </details>
      )}
    </Step>
  );
}

/* ---------- step 7 ---------- */
function BriefCard({ brief, incident }) {
  return (
    <Step number={7} question="Summary report" icon={FileText} className="brief"
      badge={brief && <SourceBadge {...brief} />}>
      <ReportJourney incident={incident} />
      {!brief ? (
        <p className="note">{incident.status === "awaiting_approval" || incident.status === "analyzing"
          ? "The report is written after the human decision." : "Writing the report…"}</p>
      ) : (
        <>
          <h4 className="brief-title">{brief.title}</h4>
          <p className="answer">{brief.plain_summary}</p>
          {brief.sections.map((section) => (
            <div className="brief-section" key={section.heading}>
              <h5>{section.heading}</h5>
              <p>{section.body}</p>
              {section.bullets.length > 0 && <ul>{section.bullets.map((b, i) => <li key={i}>{b}</li>)}</ul>}
            </div>
          ))}
          <ul className="disclaimers">{brief.disclaimers.map((d) => <li key={d}>{d}</li>)}</ul>
        </>
      )}
    </Step>
  );
}

function incidentTitle(incident) {
  const d = incident.detection;
  const names = d.breaches.map((b) => KPI_BY_KEY[b.metric].name.toLowerCase());
  if (names.length) return `${incident.tower_name}: ${names.slice(0, 3).join(", ")}${names.length > 3 ? ` and ${names.length - 3} more` : ""} judged bad`;
  return `${incident.tower_name}: ${d.predicted[0] ? KPI_BY_KEY[d.predicted[0].metric].name.toLowerCase() : "a KPI"} may go bad`;
}

function StageStrip({ stages }) {
  const finished = stages.filter((s) => ["done", "ai_unavailable", "skipped"].includes(s.status)).length;
  const now = stages.find((s) => ["running", "waiting", "error"].includes(s.status));
  return (
    <div className="stage-strip">
      <ol style={{ "--n": stages.length }} aria-hidden="true">
        {stages.map((stage) => <li key={stage.key} className={`s-${stage.status}`} title={`${stage.label}: ${STAGE_STATUS[stage.status]}`} />)}
      </ol>
      <p>{finished} of {stages.length} steps finished{now ? ` · now: ${now.label} (${STAGE_STATUS[now.status].toLowerCase()})` : ""}</p>
    </div>
  );
}

function IncidentDetail({ incident, showApproval = true }) {
  return (
    <div className="incident-detail">
      <div className="detail-head">
        <div>
          <div>
            <div className="eyebrow">{incident.id} · window {windowTime(incident.window_start)}</div>
            <h2>{incidentTitle(incident)}</h2>
          </div>
          <div className="badge-group"><SeverityPill severity={incident.severity} /><StatusPill status={incident.status} /></div>
        </div>
        <StageStrip stages={incident.stages} />
      </div>
      {incident.error && <p className="error" role="alert"><AlertTriangle size={16} /> {incident.error}</p>}
      <ProgressTimeline incident={incident} />
      <DetectionCard incident={incident} />
      <AnalysisCard analysis={incident.analysis} />
      <SolutionsCard incident={incident} />
      <QiskitCard incident={incident} />
      <ComparisonCard comparison={incident.comparison} ai={incident.ai} quantum={incident.quantum} />
      <ReviewCard reviewer={incident.reviewer} />
      {showApproval && <ApprovalCard incident={incident} />}
      <BriefCard brief={incident.brief} incident={incident} />
    </div>
  );
}

export {
  DetectedBy,
  AnalysisCard, BriefCard, ComparisonCard, DetectionCard, IncidentDetail, incidentTitle,
  ReviewCard, SeverityPill, SolutionsCard, StatusPill,
};
