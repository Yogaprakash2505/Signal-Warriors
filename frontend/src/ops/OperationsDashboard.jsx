import { useEffect, useState } from "react";
import {
  AlertOctagon, AlertTriangle, ArrowRight, CheckCircle2, CircleDashed, Clock, FileSpreadsheet, Lock, Pause, Play,
  RotateCcw, SkipForward, UserCheck, Wrench,
} from "lucide-react";
import { SectionTitle } from "../help/Help.jsx";
import { api, clock, num, useApprover, usePolling, windowTime } from "../api.js";
import { fmt, isBad, KPIS, ruleText } from "../kpi.js";
import { PageHeader, TableScroll } from "../ui.jsx";
import { IncidentDetail, SeverityPill, StatusPill } from "./IncidentParts.jsx";

const MODES = [
  { mode: "off", title: "Manual", text: "Nothing happens until you press “Process next file”." },
  { mode: "demo", title: "Fast demo", text: "Processes one file every 20 seconds, so an hour of demo data plays in about a minute." },
  { mode: "real", title: "Real time", text: "Processes one file every 15 minutes, the same pace as the 15-minute windows. Still demo data, not live radio telemetry." },
];

function useCountdown(target) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  if (!target) return null;
  const seconds = Math.max(0, Math.round((new Date(target).getTime() - now) / 1000));
  return seconds >= 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds} s`;
}

function Overview({ status }) {
  const open = status.towers.filter((t) => t.open_incident).length;
  const working = (status.incident_counts.approved || 0) + (status.incident_counts.in_progress || 0);
  const share = status.files_total ? Math.round((status.files_processed / status.files_total) * 100) : 0;
  return (
    <>
      <PageHeader eyebrow="Network operations centre" title="Operations" topic="kpi-analysis" labels={["demo", "window", "quantum"]}>
        When a tower's KPIs break a limit, AI and a simulated quantum optimizer each propose a fix, the better plan is
        recommended, and a person approves it before any work starts.
      </PageHeader>
      <section className="stat-tiles" aria-label="Summary">
        <div className="stat-tile">
          <FileSpreadsheet aria-hidden="true" /><span>Files processed</span>
          <b>{status.files_processed}<small> / {status.files_total}</small></b>
          <div className="meter" role="img" aria-label={`${share}% of demo files processed`}><i style={{ width: `${share}%` }} /></div>
        </div>
        <div className="stat-tile stat-red">
          <AlertTriangle aria-hidden="true" /><span>Towers with an issue</span><b>{open}<small> / {status.towers.length}</small></b>
        </div>
        <div className={`stat-tile stat-amber ${status.pending_approvals ? "has-work" : ""}`}>
          <UserCheck aria-hidden="true" /><span>Waiting for approval</span><b>{status.pending_approvals}</b>
          {status.pending_approvals > 0 ? <a href="#/approvals">Review now <ArrowRight size={13} /></a> : <span className="stat-sub">Nothing to decide</span>}
        </div>
        <div className="stat-tile stat-blue"><Wrench aria-hidden="true" /><span>Work in progress</span><b>{working}</b></div>
        <div className="stat-tile stat-teal"><CheckCircle2 aria-hidden="true" /><span>Resolved</span><b>{status.incident_counts.resolved || 0}</b></div>
      </section>
      <ol className="how-strip" aria-label="How to use this page">
        <li><span>1</span><div><b>Load a file</b><small>Press “Process next file”, or choose Fast demo.</small></div></li>
        <li><span>2</span><div><b>Read the incident</b><small>What broke, why, and the AI and quantum plans.</small></div></li>
        <li><span>3</span><div><b>Decide</b><small>Approve or reject in <a href="#/approvals">Human approval</a>.</small></div></li>
      </ol>
    </>
  );
}

function DataPanel({ status, onChange }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const countdown = useCountdown(status.next_run_at);
  const approver = useApprover();
  const call = async (key, path, body, signed = false) => {
    setBusy(key); setError("");
    try { await api(path, { method: "POST", body, signed }); onChange(); } catch (err) { setError(err.message); } finally { setBusy(""); }
  };
  const done = status.files_processed >= status.files_total;
  const last = status.processed[0];
  return (
    <section className="panel">
      <SectionTitle eyebrow="Step 1" title="Load network data" topic="kpi-analysis" />
      <p className="small muted">Each demo file holds 15 minutes of samples from all 4 towers (one per minute). Browse them in <a href="#/data">Tower data</a>.</p>
      <div className="data-row">
        <div className="data-now">
          <span>Next file</span><b>{status.next_file || "All files processed"}</b>
          <button type="button" className="primary big" disabled={Boolean(busy) || done} onClick={() => call("next", "/api/ops/batches/next")}>
            <SkipForward size={17} /> {busy === "next" ? "Processing…" : "Process next file"}
          </button>
          <button type="button" className="ghost" disabled={Boolean(busy) || !approver} onClick={() => call("reset", "/api/ops/reset", undefined, true)}>
            <RotateCcw size={14} /> {busy === "reset" ? "Starting over…" : "Start over"}
          </button>
          {!approver && <small className="muted"><Lock size={12} /> <a href="#/approvals">Sign in</a> to start over.</small>}
        </div>
        <fieldset className="modes" disabled={Boolean(busy)}>
          <legend>Automatic processing</legend>
          {MODES.map((item) => (
            <label key={item.mode} className={status.schedule_mode === item.mode ? "chosen" : ""}>
              <input type="radio" name="mode" checked={status.schedule_mode === item.mode}
                onChange={() => call("mode", "/api/ops/schedule", { mode: item.mode })} />
              <span><b>{item.mode === "off" ? <Pause size={14} /> : <Play size={14} />} {item.title}</b><small>{item.text}</small></span>
            </label>
          ))}
          {status.schedule_mode !== "off" && countdown && (
            <p className="countdown"><Clock size={15} /> Next file in <b>{countdown}</b></p>
          )}
        </fieldset>
      </div>
      {error && <p className="error" role="alert"><AlertTriangle size={16} /> {error}</p>}
      {last && (
        <p className="small last-file">Last file: <code>{last.file}</code> · window {windowTime(last.window_start)} · {last.rows} samples.
          {last.new_incidents.length ? ` New incidents: ${last.new_incidents.join(", ")}.` : " No new incidents."}</p>
      )}
    </section>
  );
}

const TOWER_STATE = {
  incident: { label: "Issue", icon: AlertOctagon },
  predicted: { label: "May get worse", icon: AlertTriangle },
  healthy: { label: "Healthy", icon: CheckCircle2 },
  nodata: { label: "No data yet", icon: CircleDashed },
};

function TowerCards({ towers, onOpen }) {
  return (
    <section className="panel">
      <SectionTitle eyebrow="Step 2" title="Tower health · latest 15-minute window" topic="kpi-analysis" />
      <div className="tower-cards">
        {towers.map((tower) => {
          const d = tower.detection;
          const kpis = tower.window?.reading.kpis;
          const state = d?.status || "nodata";
          const { label, icon: StateIcon } = TOWER_STATE[state];
          return (
            <article key={tower.tower_id} className={`tower-card tc-${state}`} aria-label={`${tower.tower_name}: ${label}`}>
              <header>
                <div><strong>{tower.tower_name}</strong><small>{tower.area}</small></div>
                <span className="tc-state"><StateIcon size={13} aria-hidden="true" /> {label}</span>
              </header>
              {!kpis ? <p className="note">Process a file to see this tower.</p> : (
                <>
                  <div className="tc-urgency"><span>Urgency</span>
                    <div className="bar" role="img" aria-label={`Urgency ${d.risk_score} out of 100`}><i style={{ width: `${d.risk_score}%` }} /></div>
                    <b>{d.risk_score}<small className="muted">/100</small></b></div>
                  <ul className="tc-kpis">
                    {KPIS.filter((k) => k.rule).map((k) => {
                      const bad = isBad(k.key, kpis[k.key]);
                      return (
                        <li key={k.key} className={bad ? "bad-row" : ""} title={k.meaning}>
                          {bad ? <AlertTriangle size={14} aria-label="Out of limit" /> : <CheckCircle2 size={14} aria-label="Within limit" />}
                          <span>{k.name}</span><b>{fmt(k.key, kpis[k.key])} <small>{k.unit}</small></b>
                          <em>{ruleText(k.key)}</em>
                        </li>
                      );
                    })}
                  </ul>
                  {d.predicted.length > 0 && <p className="small warn-text"><AlertTriangle size={13} /> Next-hour forecast: {d.predicted.map((p) => `${p.label} ${Math.round(p.probability * 100)}%`).join(", ")}</p>}
                  {tower.open_incident && <button type="button" className="ghost full" onClick={() => onOpen(tower.open_incident)}>Open {tower.open_incident} <ArrowRight size={14} /></button>}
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
      <SectionTitle eyebrow="Step 3" title={`Incidents (${items.length})`} />
      {items.length === 0 ? <p className="note"><CircleDashed size={15} /> No incidents yet. Process a file first.</p> : (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <button type="button" className={selected === item.id ? "selected" : ""} aria-pressed={selected === item.id} onClick={() => onSelect(item.id)}>
                <span className="row1"><b>{item.id}</b> {item.tower_name}<SeverityPill severity={item.severity} /></span>
                <span className="row2">{item.flags.join(", ") || item.summary}</span>
                <span className="row3"><StatusPill status={item.status} />{item.recommended && <span className="muted">Recommended: {item.recommended === "ai" ? "AI plan" : "Quantum plan"}</span>}</span>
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
    <details className="panel activity">
      <summary>Agent activity log (latest 25)</summary>
      {!data?.length ? <p className="note">No agent activity yet.</p> : (
        <TableScroll label="Agent activity log">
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
        </TableScroll>
      )}
    </details>
  );
}

function SelectedIncident({ id }) {
  const { data, error } = usePolling(id ? `/api/ops/incidents/${id}` : null, 2000);
  if (!id) return <section className="panel"><p className="note">Choose an incident to see what went wrong, why, the AI and quantum plans, and the decision.</p></section>;
  if (error) return <section className="panel"><p className="error" role="alert"><AlertTriangle size={16} /> {error}</p></section>;
  if (!data) return <section className="panel"><p className="note" role="status">Loading incident…</p></section>;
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
  if (!status) return <div className="page"><PageHeader eyebrow="Network operations centre" title="Operations" /><p className="note" role="status">Connecting to the API…</p></div>;
  const refresh = () => { reloadStatus(); reloadIncidents(); };
  const open = (id) => { setSelected(id); document.getElementById("problems")?.scrollIntoView({ behavior: "smooth" }); };
  return (
    <div className="page">
      <Overview status={status} />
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
