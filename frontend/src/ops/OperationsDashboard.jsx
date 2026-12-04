import { useEffect, useState } from "react";
import { ArrowRight, Atom, Bot, Calculator, ChevronRight, FileSpreadsheet, Pause, Play, RotateCcw, SkipForward, User } from "lucide-react";
import { HelpTip, SectionTitle } from "../help/Help.jsx";
import { api, clock, num, usePolling, windowTime } from "../api.js";
import { fmt, isBad, KPIS, ruleText } from "../kpi.js";
import { IncidentDetail, SeverityPill, StatusPill } from "./IncidentParts.jsx";

const FLOW = [
  { label: "Read the 15-minute file", who: "Calculation", icon: FileSpreadsheet },
  { label: "Find what went wrong", who: "Calculation", icon: Calculator },
  { label: "Explain why", who: "AI", icon: Bot },
  { label: "AI answer + Quantum answer", who: "AI · Quantum", icon: Atom },
  { label: "Pick the better answer", who: "Calculation", icon: Calculator },
  { label: "Safety check", who: "AI + rules", icon: Bot },
  { label: "Person approves", who: "Human", icon: User },
  { label: "Engineer fixes it", who: "Human", icon: User },
  { label: "Summary report", who: "AI", icon: Bot },
];

const MODES = [
  { mode: "off", title: "Manual", text: "Nothing happens until you press “Process next file”." },
  { mode: "demo", title: "Fast demo", text: "Processes one file every 20 seconds, so you can watch an hour of network data in about a minute." },
  { mode: "real", title: "Real time", text: "Processes one file every 15 minutes, like a real network where a new file arrives every 15 minutes." },
];

function useCountdown(target) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (!target) return null;
  const seconds = Math.max(0, Math.round((new Date(target).getTime() - now) / 1000));
  return seconds >= 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds} s`;
}

function StartHere({ status }) {
  const open = status.towers.filter((t) => t.open_incident).length;
  return (
    <section className="panel start-here">
      <div className="start-intro">
        <h1>Network operations: AI vs quantum</h1>
        <p>Every 15 minutes the 4 towers send their measurements (KPIs) in one file. The system finds problems,
          asks <b>AI</b> and a <b>quantum algorithm</b> how to fix them, picks the better answer, and a <b>person approves</b> before anything is done.
          <HelpTip topic="overview" label="this dashboard" /></p>
      </div>
      <ol className="start-steps">
        <li><span>1</span><div><b>Load data</b><small>Press “Process next file” below, or start Fast demo.</small></div></li>
        <li><span>2</span><div><b>Open an incident</b><small>Read what went wrong, why, and the two answers.</small></div></li>
        <li><span>3</span><div><b>Decide</b><small>Go to <a href="#/approvals">Human approval</a> to approve or reject.</small></div></li>
      </ol>
      <div className="tiles">
        <div className="tile"><span>Files processed</span><b>{status.files_processed}<small> / {status.files_total}</small></b></div>
        <div className="tile tile-red"><span>Towers with a problem</span><b>{open}<small> / 4</small></b></div>
        <div className="tile tile-amber"><span>Waiting for your approval</span><b>{status.pending_approvals}</b>{status.pending_approvals > 0 && <a href="#/approvals">Decide now <ArrowRight size={11} /></a>}</div>
        <div className="tile tile-purple"><span>Being fixed</span><b>{(status.incident_counts.approved || 0) + (status.incident_counts.in_progress || 0)}</b></div>
        <div className="tile tile-green"><span>Resolved</span><b>{status.incident_counts.resolved || 0}</b></div>
      </div>
    </section>
  );
}

function FlowStrip() {
  return (
    <details className="panel flow-panel">
      <summary><b>How it works:</b> the 9 steps every problem goes through <HelpTip topic="flow" /></summary>
      <ol className="flow">
        {FLOW.map((step, index) => {
          const Icon = step.icon;
          return (
            <li key={step.label} className="flow-step">
              <span className="flow-num">{index + 1}</span><Icon size={15} /><strong>{step.label}</strong><small>{step.who}</small>
              {index < FLOW.length - 1 && <ChevronRight className="flow-arrow" size={14} />}
            </li>
          );
        })}
      </ol>
    </details>
  );
}

function DataPanel({ status, onChange }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const countdown = useCountdown(status.next_run_at);
  const call = async (path, body) => {
    setBusy(true); setError("");
    try { await api(path, { method: "POST", body }); onChange(); } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  const done = status.files_processed >= status.files_total;
  const last = status.processed[0];
  return (
    <section className="panel">
      <SectionTitle eyebrow="STEP 1" title="Load network data (15-minute files)" topic="ingestion" />
      <p className="small muted">Each file holds 15 minutes of measurements from all 4 towers (one sample per minute). You can see the files in the <a href="#/data">Tower data</a> tab.</p>
      <div className="data-row">
        <div className="data-now">
          <span>Next file</span><b>{status.next_file || "All files processed"}</b>
          <button type="button" className="primary big" disabled={busy || done} onClick={() => call("/api/ops/batches/next")}>
            <SkipForward size={15} /> Process next file
          </button>
          <button type="button" className="ghost" disabled={busy} onClick={() => call("/api/ops/reset")}><RotateCcw size={13} /> Start over</button>
        </div>
        <fieldset className="modes">
          <legend>Automatic processing</legend>
          {MODES.map((item) => (
            <label key={item.mode} className={status.schedule_mode === item.mode ? "chosen" : ""}>
              <input type="radio" name="mode" checked={status.schedule_mode === item.mode} disabled={busy}
                onChange={() => call("/api/ops/schedule", { mode: item.mode })} />
              <span><b>{item.mode === "off" ? <Pause size={12} /> : <Play size={12} />} {item.title}</b><small>{item.text}</small></span>
            </label>
          ))}
          {status.schedule_mode !== "off" && countdown && <p className="countdown">Next file in <b>{countdown}</b></p>}
        </fieldset>
      </div>
      {error && <p className="error">{error}</p>}
      {last && (
        <p className="small last-file">Last file: <code>{last.file}</code> ({windowTime(last.window_start)}, {last.rows} samples).
          {last.new_incidents.length ? ` New problems: ${last.new_incidents.join(", ")}.` : " No new problems."}</p>
      )}
    </section>
  );
}

function TowerCards({ towers, onOpen }) {
  return (
    <section className="panel">
      <SectionTitle eyebrow="STEP 2" title="How is each tower doing? (latest 15 minutes)" topic="tower-status" />
      <div className="tower-cards">
        {towers.map((tower) => {
          const d = tower.detection;
          const kpis = tower.window?.reading.kpis;
          const state = d?.status || "nodata";
          const label = { incident: "Problem", predicted: "May get worse", healthy: "Healthy", nodata: "No data yet" }[state];
          return (
            <article key={tower.tower_id} className={`tower-card tc-${state}`}>
              <header>
                <div><strong>{tower.tower_name}</strong><small>{tower.area}</small></div>
                <span className={`tc-state`}>{label}</span>
              </header>
              {!kpis ? <p className="note">Process a file to see this tower.</p> : (
                <>
                  <div className="tc-urgency"><span>Urgency</span><div className="bar"><i style={{ width: `${d.risk_score}%` }} /></div><b>{d.risk_score}</b></div>
                  <ul className="tc-kpis">
                    {KPIS.filter((k) => k.rule).map((k) => {
                      const bad = isBad(k.key, kpis[k.key]);
                      return (
                        <li key={k.key} className={bad ? "bad-row" : ""} title={`${k.meaning}`}>
                          <span>{k.name}</span><b>{fmt(k.key, kpis[k.key])} <small>{k.unit}</small></b><em>{bad ? ruleText(k.key) : "OK"}</em>
                        </li>
                      );
                    })}
                  </ul>
                  {d.predicted.length > 0 && <p className="small warn-text">Next hour: {d.predicted.map((p) => `${p.label} ${Math.round(p.probability * 100)}%`).join(", ")}</p>}
                  {tower.open_incident && <button type="button" className="ghost full" onClick={() => onOpen(tower.open_incident)}>Open {tower.open_incident} <ArrowRight size={12} /></button>}
                </>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}

function IncidentList({ items, selected, onSelect }) {
  return (
    <section className="panel incident-list">
      <SectionTitle eyebrow="STEP 3" title="Problems found" topic="incidents" />
      {items.length === 0 ? <p className="note">No problems yet. Process a file first.</p> : (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <button type="button" className={selected === item.id ? "selected" : ""} onClick={() => onSelect(item.id)}>
                <span className="row1"><b>{item.id}</b> {item.tower_name}<SeverityPill severity={item.severity} /></span>
                <span className="row2">{item.flags.join(", ") || item.summary}</span>
                <span className="row3"><StatusPill status={item.status} />{item.recommended && <span className="muted">Best answer: {item.recommended === "ai" ? "AI" : "Quantum"}</span>}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function ActivityLog() {
  const { data } = usePolling("/api/ops/events?limit=25", 3000);
  return (
    <details className="panel">
      <summary><b>Agent activity log</b> (for checking what each agent did) <HelpTip topic="activity-log" /></summary>
      {!data?.length ? <p className="note">No agent activity yet.</p> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Time</th><th>Agent</th><th>For</th><th>Result</th><th>Took</th></tr></thead>
            <tbody>
              {data.filter((event) => event.status !== "running").map((event, i) => (
                <tr key={i} className={`event-${event.status}`}>
                  <td>{clock(event.finished_at || event.started_at)}</td><td>{event.agent}</td>
                  <td>{event.run_id.replace("batch:", "")}</td><td className="small">{event.output_summary || event.error}</td>
                  <td>{event.duration_ms != null ? `${num(event.duration_ms)} ms` : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}

function SelectedIncident({ id }) {
  const { data, error } = usePolling(id ? `/api/ops/incidents/${id}` : null, 2000);
  if (!id) return <section className="panel"><p className="note">Choose a problem on the left to see what went wrong, why, the AI and quantum answers, and the decision.</p></section>;
  if (error) return <section className="panel"><p className="error">{error}</p></section>;
  if (!data) return <section className="panel"><p className="note">Loading…</p></section>;
  return <IncidentDetail incident={data} />;
}

function OperationsDashboard({ status, reloadStatus, incidentId }) {
  const { data: incidents, reload: reloadIncidents } = usePolling("/api/ops/incidents", 2500);
  const [selected, setSelected] = useState(incidentId || null);
  useEffect(() => { if (incidentId) setSelected(incidentId); }, [incidentId]);
  useEffect(() => {
    if (!selected && incidents?.length) setSelected(incidents[incidents.length - 1].id);
    if (selected && incidents && !incidents.some((item) => item.id === selected)) setSelected(incidents[0]?.id || null);
  }, [incidents, selected]);
  if (!status) return <div className="page"><p className="note">Connecting to the API…</p></div>;
  const refresh = () => { reloadStatus(); reloadIncidents(); };
  const open = (id) => { setSelected(id); document.getElementById("problems")?.scrollIntoView({ behavior: "smooth" }); };
  return (
    <div className="page">
      <StartHere status={status} />
      <FlowStrip />
      <DataPanel status={status} onChange={refresh} />
      <TowerCards towers={status.towers} onOpen={open} />
      <div className="split" id="problems">
        <IncidentList items={incidents || []} selected={selected} onSelect={setSelected} />
        <div className="split-main"><SelectedIncident id={selected} /></div>
      </div>
      <ActivityLog />
    </div>
  );
}

export { OperationsDashboard };
