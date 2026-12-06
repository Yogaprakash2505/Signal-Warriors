import { useEffect, useMemo, useState } from "react";
import { Check, Lock, MessageSquare, RotateCcw, ShieldCheck, Wrench, X } from "lucide-react";
import { SectionTitle } from "../help/Help.jsx";
import { api, clock, useApprover, usePolling, windowTime } from "../api.js";
import { canActAs, SignIn } from "./SignIn.jsx";
import { QiskitCard } from "../ops/QiskitCard.jsx";
import {
  AnalysisCard, ComparisonCard, DetectionCard, IncidentDetail, incidentTitle, ReviewCard, SeverityPill, SolutionsCard, StatusPill,
} from "../ops/IncidentParts.jsx";

function DecisionForm({ incident, team, onDone }) {
  const recommended = incident.comparison?.recommended || "ai";
  const [solution, setSolution] = useState(recommended);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const approver = useApprover();
  useEffect(() => { setSolution(recommended); setComment(""); setError(""); }, [incident.id, recommended]);
  const role = team?.[incident.approver_role]?.title || "";
  const allowed = canActAs(approver, incident.approver_role);
  const who = incident.approver_role === "noc_shift_manager"
    ? `${incident.approver_name} (NOC Shift Manager)` : `${incident.approver_name} or the NOC Shift Manager`;
  const submit = async (decision) => {
    setBusy(true); setError("");
    try {
      await api(`/api/ops/incidents/${incident.id}/decision`, { method: "POST", body: { decision, solution, comment }, signed: true });
      onDone();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <section className="panel decision-form">
      <SectionTitle eyebrow="YOUR DECISION" title={`Approve ${incident.id}?`} topic="approval" />
      <p className="lead">Routed to <b>{incident.approver_name}</b> ({role}) because severity is <b>{incident.severity}</b>. {incident.approval_reason}</p>
      <fieldset className="choice">
        <legend>Solution to carry out</legend>
        {["ai", "quantum"].map((kind) => {
          const plan = kind === "ai" ? incident.ai : incident.quantum;
          return (
            <label key={kind} className={solution === kind ? "chosen" : ""}>
              <input type="radio" name="solution" checked={solution === kind} onChange={() => setSolution(kind)} />
              <span>
                <span className="choice-title"><b>{kind === "ai" ? "AI solution" : "Quantum solution"}</b>{recommended === kind && <span className="badge badge-win">Recommended</span>}</span>
                <small>{plan.actions.map((a) => a.title).join(", ") || "No action"} · score {plan.evaluation.score} ({plan.evaluation.pct_of_best}% of best)</small>
              </span>
            </label>
          );
        })}
      </fieldset>
      <p className={allowed ? "small ok" : "small bad"}>
        {allowed ? <><ShieldCheck size={13} /> Deciding as <b>{approver.name}</b>; your decision will be signed with ML-DSA-65.</>
          : approver ? <><Lock size={13} /> You are signed in as {approver.name}. Only {who} can decide this one.</>
            : <><Lock size={13} /> Sign in at the top of the page as {who} to decide.</>}
      </p>
      <label className="field">Comment <small>(required for “Request changes”)</small>
        <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000}
          placeholder="e.g. Approved for tonight's maintenance window. Inform the field team before the tilt change." />
      </label>
      {error && <p className="error">{error}</p>}
      <div className="button-row">
        <button type="button" className="primary" disabled={busy || !allowed} onClick={() => submit("approve")}><Check size={14} /> Approve and assign</button>
        <button type="button" className="ghost" disabled={busy || !allowed} onClick={() => submit("request_changes")}><RotateCcw size={13} /> Request changes</button>
        <button type="button" className="danger" disabled={busy || !allowed} onClick={() => submit("reject")}><X size={14} /> Reject</button>
      </div>
    </section>
  );
}

function PendingReview({ id, team, onDone }) {
  const { data, reload } = usePolling(id ? `/api/ops/incidents/${id}` : null, 3000);
  if (!data) return <section className="panel"><p className="note">Loading…</p></section>;
  if (data.status !== "awaiting_approval") {
    return <IncidentDetail incident={data} />;
  }
  return (
    <div className="incident-detail">
      <section className="panel">
        <div className="eyebrow">{data.id} · {windowTime(data.window_start)}</div>
        <h2>{incidentTitle(data)}</h2>
        <p className="small">Read the steps below, then decide in the orange box.</p>
      </section>
      <DecisionForm incident={data} team={team} onDone={() => { reload(); onDone(); }} />
      <DetectionCard incident={data} />
      <AnalysisCard analysis={data.analysis} />
      <SolutionsCard incident={data} />
      <QiskitCard incident={data} />
      <ComparisonCard comparison={data.comparison} />
      <ReviewCard reviewer={data.reviewer} />
    </div>
  );
}

function WorkTracker({ items, onChange }) {
  const [notes, setNotes] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);
  const [local, setLocal] = useState({}); // status shown right after a click, before the next refresh
  const approver = useApprover();
  const update = async (id, status) => {
    setError(""); setBusy(id);
    try {
      await api(`/api/ops/incidents/${id}/work`, { method: "POST", body: { status, note: notes[id] || "" }, signed: true });
      setLocal({ ...local, [id]: status });
      setNotes({ ...notes, [id]: "" });
      onChange();
    } catch (err) { setError(err.message); } finally { setBusy(null); }
  };
  const rows = items.map((item) => {
    const order = { approved: 0, in_progress: 1, resolved: 2 };
    const shown = local[item.id] && order[local[item.id]] > order[item.status] ? local[item.id] : item.status;
    return { ...item, status: shown };
  });
  return (
    <section className="panel">
      <SectionTitle eyebrow="AFTER APPROVAL" title="Work tracker: who is fixing what" topic="work-tracker" />
      <p className="small muted">The assigned engineer signs in and presses <b>Start work</b> when they begin and <b>Mark resolved</b> when the fix is done. Each update is signed.</p>
      {error && <p className="error">{error}</p>}
      {rows.length === 0 ? <p className="note">No approved work yet.</p> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Problem</th><th>Approved answer</th><th>Assigned to</th><th>Status</th><th>Note (optional)</th><th>Next step</th></tr></thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.id}>
                  <td><a href={`#/ops/${item.id}`}><b>{item.id}</b></a><small>{item.tower_name}</small></td>
                  <td>{item.solution === "ai" ? "AI solution" : "Quantum solution"}<small>{item.actions}</small></td>
                  <td>{item.assignee}<small>{item.assignee_role}</small></td>
                  <td><StatusPill status={item.status} /></td>
                  <td><input className="note-input" value={notes[item.id] || ""} onChange={(e) => setNotes({ ...notes, [item.id]: e.target.value })} placeholder="e.g. Tilt changed by 2°" disabled={item.status === "resolved"} /></td>
                  <td>
                    {item.status !== "resolved" && !canActAs(approver, item.assignee_key) ? <small className="muted"><Lock size={11} /> Sign in as {item.assignee}</small> : <>
                      {item.status === "approved" && <button type="button" className="primary small-btn" disabled={busy === item.id} onClick={() => update(item.id, "in_progress")}><Wrench size={12} /> Start work</button>}
                      {item.status === "in_progress" && <button type="button" className="primary small-btn" disabled={busy === item.id} onClick={() => update(item.id, "resolved")}><Check size={12} /> Mark resolved</button>}
                    </>}
                    {item.status === "resolved" && <span className="ok"><Check size={12} /> Done</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function DecisionHistory({ details }) {
  const rows = details.flatMap((incident) => incident.log
    .filter((entry) => !["DetectionAgent", "System"].includes(entry.actor) || entry.action === "Assigned")
    .map((entry) => ({ ...entry, id: incident.id })))
    .sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 30);
  return (
    <section className="panel">
      <SectionTitle eyebrow="AUDIT TRAIL" title="Decision history" topic="decision-history" />
      <p className="small muted"><ShieldCheck size={12} /> Every entry here is also signed in the <a href="#/security">quantum-safe audit trail</a>, where you can verify it.</p>
      {rows.length === 0 ? <p className="note">No decisions yet.</p> : (
        <table className="table">
          <thead><tr><th>Time</th><th>Incident</th><th>By</th><th>Action</th><th>Comment</th></tr></thead>
          <tbody>{rows.map((row, i) => <tr key={i}><td>{clock(row.at)}</td><td><a href={`#/ops/${row.id}`}>{row.id}</a></td><td>{row.actor}</td><td>{row.action}</td><td>{row.note}</td></tr>)}</tbody>
        </table>
      )}
    </section>
  );
}

function useIncidentDetails(ids) {
  const [details, setDetails] = useState([]);
  const key = ids.join(",");
  useEffect(() => {
    let alive = true;
    const load = async () => {
      const results = await Promise.all(ids.map((id) => api(`/api/ops/incidents/${id}`).catch(() => null)));
      if (alive) setDetails(results.filter(Boolean));
    };
    load();
    const timer = setInterval(load, 2500);
    return () => { alive = false; clearInterval(timer); };
  }, [key]);
  return details;
}

function ApprovalsPage({ incidentId, onChange }) {
  const { data: incidents, reload } = usePolling("/api/ops/incidents", 2500);
  const { data: team } = usePolling("/api/ops/team", 60000);
  const pending = (incidents || []).filter((item) => item.status === "awaiting_approval");
  const decidedIds = (incidents || []).filter((item) => item.status !== "analyzing" && item.status !== "awaiting_approval").map((item) => item.id);
  const details = useIncidentDetails(decidedIds);
  const [selected, setSelected] = useState(incidentId || null);
  useEffect(() => { if (incidentId) setSelected(incidentId); }, [incidentId]);
  useEffect(() => { if (!selected && pending.length) setSelected(pending[0].id); }, [pending.length, selected]);
  const work = useMemo(() => details
    .filter((item) => item.decision && item.decision.decision !== "rejected")
    .map((item) => {
      const plan = item.decision.solution === "ai" ? item.ai : item.quantum;
      return {
        id: item.id, tower_name: item.tower_name, status: item.status, solution: item.decision.solution,
        actions: plan.actions.map((a) => a.title).join(", ") || "No action",
        assignee: item.decision.assignee, assignee_role: item.decision.assignee_role, assignee_key: item.assignee_key,
      };
    }), [details]);
  const refresh = () => { reload(); onChange(); };
  return (
    <div className="page">
      <SignIn team={team} />
      <div className="split">
        <section className="panel incident-list">
          <SectionTitle eyebrow="HUMAN IN THE LOOP" title={`Waiting for approval (${pending.length})`} topic="approvals-queue" />
          {pending.length === 0 ? <p className="note"><MessageSquare size={13} /> Nothing waits for a decision. New incidents appear here after the reviewer step.</p> : (
            <ul>
              {pending.map((item) => (
                <li key={item.id}>
                  <button type="button" className={selected === item.id ? "selected" : ""} onClick={() => setSelected(item.id)}>
                    <span className="row1"><b>{item.id}</b> {item.tower_name}<SeverityPill severity={item.severity} /></span>
                    <span className="row2">{item.flags.join(", ") || item.summary}</span>
                    <span className="row3"><span className="muted">To: {item.approver_name}</span><span className="muted">since {clock(item.updated_at)}</span></span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <div className="split-main">
          {selected ? <PendingReview id={selected} team={team} onDone={refresh} /> : (
            <section className="panel"><p className="note">Select an incident on the left to review the AI and quantum solutions and decide.</p></section>
          )}
        </div>
      </div>
      <WorkTracker items={work} onChange={refresh} />
      <DecisionHistory details={details} />
    </div>
  );
}

export { ApprovalsPage };
