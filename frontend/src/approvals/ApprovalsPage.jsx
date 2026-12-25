import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Check, CheckCircle2, Inbox, Lock, RotateCcw, ShieldCheck, Users, Wrench, X } from "lucide-react";
import { PageHeader, TableScroll } from "../ui.jsx";
import { SectionTitle } from "../help/Help.jsx";
import { api, clock, useApprover, usePolling, windowTime } from "../api.js";
import { canActAs, SignIn } from "./SignIn.jsx";
import { QiskitCard } from "../ops/QiskitCard.jsx";
import {
  AnalysisCard, ComparisonCard, DetectionCard, IncidentDetail, incidentTitle, ReviewCard, SeverityPill, SolutionsCard, StatusPill,
} from "../ops/IncidentParts.jsx";

// High-severity incidents: any 2 of 3 people must each sign the same plan.
function QuorumBox({ quorum, team, approver }) {
  const signed = Object.fromEntries(quorum.votes.map((vote) => [vote.role, vote]));
  const count = quorum.votes.length;
  return (
    <div className="qbox">
      <div className="qbox-head">
        <span><Users size={15} /> <b>2-of-3 approval group</b> · {count} of {quorum.threshold} signed votes</span>
        <span className={`vm ${count >= quorum.threshold ? "vm-ok" : "vm-bad"}`} aria-hidden="true">
          {Array.from({ length: quorum.threshold }, (_, i) => <i key={i} className={i < count ? "on" : ""} />)}
        </span>
      </div>
      <div className="qbox-people">
        {quorum.members.map((role) => {
          const vote = signed[role];
          return (
            <span key={role} className={`qbox-person ${vote ? "signed" : ""} ${approver?.role === role ? "me" : ""}`}>
              <b>{quorum.names[role]}</b>
              <small>{team?.[role]?.title || role}</small>
              <em>{vote ? <><Check size={11} /> signed the {vote.solution === "ai" ? "AI" : "quantum"} plan · {vote.signature_bytes ?? 3309} B ML-DSA-65</> : "not signed yet"}</em>
            </span>
          );
        })}
      </div>
      <p>One stolen code or key gives only one vote. Each vote is an ML-DSA-65 signature tied to this incident and the exact plan; the group list is signed by an ML-DSA-87 root key. Try it in the <a href="#/lab/steal">Attack lab</a>.</p>
    </div>
  );
}

function DecisionForm({ incident, team, onDone }) {
  const recommended = incident.comparison?.recommended || "ai";
  const [solution, setSolution] = useState(recommended);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const approver = useApprover();
  useEffect(() => { setSolution(recommended); setComment(""); setError(""); }, [incident.id, recommended]);
  const role = team?.[incident.approver_role]?.title || "";
  const quorum = incident.quorum;
  const voted = quorum?.votes.find((vote) => vote.role === approver?.role);
  const firstVote = quorum?.votes[0];
  useEffect(() => { if (firstVote) setSolution(firstVote.solution); }, [firstVote?.solution]); // eslint-disable-line react-hooks/exhaustive-deps
  const allowed = quorum ? Boolean(approver && quorum.members.includes(approver.role)) : canActAs(approver, incident.approver_role);
  const who = quorum ? `one of ${quorum.members.map((role) => quorum.names[role]).join(", ")}`
    : incident.approver_role === "noc_shift_manager"
      ? `${incident.approver_name} (NOC Shift Manager)` : `${incident.approver_name} or the NOC Shift Manager`;
  const voteNumber = (quorum?.votes.length || 0) + 1;
  const submit = async (decision) => {
    setBusy(decision); setError("");
    try {
      await api(`/api/ops/incidents/${incident.id}/decision`, { method: "POST", body: { decision, solution, comment }, signed: true });
      onDone({ id: incident.id, decision, solution });
    } catch (err) { setError(err.message); } finally { setBusy(""); }
  };
  return (
    <section className="panel decision-form">
      <SectionTitle eyebrow="Your decision" title={`Decide on ${incident.id}`} />
      {quorum
        ? <p className="lead">Severity is <b>high</b>, so <b>{incident.approver_name}</b> must each sign. {incident.approval_reason}</p>
        : <p className="lead">Routed to <b>{incident.approver_name}</b> ({role}) because severity is <b>{incident.severity}</b>. {incident.approval_reason}</p>}
      {quorum && <QuorumBox quorum={quorum} team={team} approver={approver} />}
      <fieldset className="choice">
        <legend>Solution to carry out</legend>
        {["ai", "quantum"].map((kind) => {
          const plan = kind === "ai" ? incident.ai : incident.quantum;
          return (
            <label key={kind} className={solution === kind ? "chosen" : ""}>
              <input type="radio" name="solution" checked={solution === kind} disabled={Boolean(firstVote) && firstVote.solution !== kind} onChange={() => setSolution(kind)} />
              <span>
                <span className="choice-title"><b>{kind === "ai" ? "AI solution" : "Quantum solution"}</b>{recommended === kind && <span className="badge badge-win">Recommended</span>}</span>
                <small>{plan.actions.map((a) => a.title).join(", ") || "No action"} · score {plan.evaluation.score} ({plan.evaluation.pct_of_best}% of best)</small>
              </span>
            </label>
          );
        })}
      </fieldset>
      <p className={allowed ? "small ok" : "small bad"}>
        {allowed && voted ? <><Check size={13} /> You (<b>{approver.name}</b>) already signed. Another member of the group must add the next vote.</>
          : allowed && quorum ? <><ShieldCheck size={13} /> Signing as <b>{approver.name}</b>: this is vote {voteNumber} of {quorum.threshold}{firstVote ? ` (same plan as ${firstVote.name})` : ""}, signed with ML-DSA-65.</>
          : allowed ? <><ShieldCheck size={13} /> Deciding as <b>{approver.name}</b>; your decision will be signed with ML-DSA-65.</>
          : approver ? <><Lock size={13} /> You are signed in as {approver.name}. Only {who} can decide this one.</>
            : <><Lock size={13} /> Sign in at the top of the page as {who} to decide.</>}
      </p>
      <label className="field">Comment <small>(required for “Request changes”)</small>
        <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000}
          placeholder="e.g. Approved for tonight's maintenance window. Inform the field team before the tilt change." />
      </label>
      {error && <p className="error" role="alert"><AlertTriangle size={16} /> {error}</p>}
      <div className="button-row">
        <button type="button" className="primary" disabled={Boolean(busy) || !allowed || Boolean(voted)} onClick={() => submit("approve")}><Check size={15} /> {busy === "approve" ? "Signing and saving…"
          : quorum ? (voteNumber >= quorum.threshold ? `Sign vote ${voteNumber} of ${quorum.threshold}, approve and assign` : `Sign vote ${voteNumber} of ${quorum.threshold}`) : "Approve and assign"}</button>
        <button type="button" className="ghost" disabled={Boolean(busy) || !allowed} onClick={() => submit("request_changes")}><RotateCcw size={14} /> {busy === "request_changes" ? "Sending…" : "Request changes"}</button>
        <button type="button" className="danger" disabled={Boolean(busy) || !allowed} onClick={() => submit("reject")}><X size={15} /> {busy === "reject" ? "Rejecting…" : "Reject"}</button>
      </div>
    </section>
  );
}

function PendingReview({ id, team, onDone }) {
  const { data, reload } = usePolling(id ? `/api/ops/incidents/${id}` : null, 3000);
  if (!data) return <section className="panel"><p className="note" role="status">Loading incident…</p></section>;
  if (data.status !== "awaiting_approval") {
    return <IncidentDetail incident={data} />;
  }
  return (
    <div className="incident-detail">
      <section className="panel review-head">
        <div className="eyebrow">{data.id} · window {windowTime(data.window_start)}</div>
        <h2>{incidentTitle(data)}</h2>
        <div className="badge-group"><SeverityPill severity={data.severity} /><StatusPill status={data.status} /></div>
        <p className="small muted">Your decision box is just below. The evidence and both plans follow it.</p>
      </section>
      <DecisionForm incident={data} team={team} onDone={(result) => { reload(); onDone(result); }} />
      <DetectionCard incident={data} />
      <AnalysisCard analysis={data.analysis} />
      <SolutionsCard incident={data} />
      <QiskitCard incident={data} />
      <ComparisonCard comparison={data.comparison} ai={data.ai} quantum={data.quantum} />
      <ReviewCard reviewer={data.reviewer} />
    </div>
  );
}

function WorkTracker({ items, onChange }) {
  const [notes, setNotes] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);
  const [local, setLocal] = useState({}); // status shown after the server accepted it, before the next refresh
  const [saved, setSaved] = useState("");
  const approver = useApprover();
  const update = async (id, status) => {
    setError(""); setSaved(""); setBusy(id);
    try {
      await api(`/api/ops/incidents/${id}/work`, { method: "POST", body: { status, note: notes[id] || "" }, signed: true });
      setLocal({ ...local, [id]: status });
      setSaved(`${id}: ${status === "resolved" ? "marked resolved" : "work started"}. The update is signed.`);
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
      <SectionTitle eyebrow="After approval" title="Work tracker: who is fixing what" />
      <p className="small muted">The assigned engineer signs in and presses <b>Start work</b> when they begin and <b>Mark resolved</b> when the fix is done. Each update is signed.</p>
      {error && <p className="error" role="alert"><AlertTriangle size={16} /> {error}</p>}
      {saved && <p className="success" role="status"><CheckCircle2 size={17} /> {saved}</p>}
      {rows.length === 0 ? <p className="note"><Inbox size={15} /> No approved work yet.</p> : (
        <TableScroll label="Work tracker">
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
                      {item.status === "approved" && <button type="button" className="primary small-btn" disabled={busy === item.id} onClick={() => update(item.id, "in_progress")}><Wrench size={13} /> {busy === item.id ? "Saving…" : "Start work"}</button>}
                      {item.status === "in_progress" && <button type="button" className="primary small-btn" disabled={busy === item.id} onClick={() => update(item.id, "resolved")}><Check size={13} /> {busy === item.id ? "Saving…" : "Mark resolved"}</button>}
                    </>}
                    {item.status === "resolved" && <span className="ok"><Check size={12} /> Done</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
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
      <SectionTitle eyebrow="Audit trail" title="Decision history (latest 30)" />
      <p className="small muted"><ShieldCheck size={12} /> Every entry here is also signed in the <a href="#/security">quantum-safe audit trail</a>, where you can verify it.</p>
      {rows.length === 0 ? <p className="note"><Inbox size={15} /> No decisions yet.</p> : (
        <TableScroll label="Decision history"><table className="table">
          <thead><tr><th>Time</th><th>Incident</th><th>By</th><th>Action</th><th>Comment</th></tr></thead>
          <tbody>{rows.map((row, i) => <tr key={i}><td>{clock(row.at)}</td><td><a href={`#/ops/${row.id}`}>{row.id}</a></td><td>{row.actor}</td><td>{row.action}</td><td>{row.note}</td></tr>)}</tbody>
        </table></TableScroll>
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
  const [flash, setFlash] = useState(null);
  const refresh = (result) => { reload(); onChange(); if (result?.decision) setFlash(result); };
  const flashText = flash && {
    approve: `${flash.id} approved (${flash.solution === "ai" ? "AI" : "quantum"} plan) and assigned. The signed decision is in the audit trail.`,
    request_changes: `Changes requested for ${flash.id}. The agents are reworking the plan.`,
    reject: `${flash.id} rejected. The signed decision is in the audit trail.`,
  }[flash.decision];
  return (
    <div className="page">
      <PageHeader eyebrow="Human in the loop" title="Human approval" labels={["quantum"]}>
        Review the evidence, choose the AI or quantum plan, and approve, request changes or reject. Every decision is
        checked against your approver code and signed with your post-quantum key.
      </PageHeader>
      <SignIn team={team} />
      {flashText && <p className="success" role="status"><CheckCircle2 size={18} /> <span>{flashText}</span><button type="button" onClick={() => setFlash(null)} aria-label="Dismiss message"><X size={16} /></button></p>}
      <div className="split">
        <section className="panel incident-list">
          <SectionTitle eyebrow="Queue" title={`Waiting for approval (${pending.length})`} />
          {pending.length === 0 ? <p className="note"><Inbox size={15} /> Nothing is waiting. New incidents appear here after the reviewer step.</p> : (
            <ul>
              {pending.map((item) => (
                <li key={item.id}>
                  <button type="button" className={selected === item.id ? "selected" : ""} aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}>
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
