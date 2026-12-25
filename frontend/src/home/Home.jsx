import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Activity, Atom, BookOpen, Bot, Database, FileLock2, LayoutDashboard, Pause, Play, Share2, ShieldCheck, Swords, UserCheck } from "lucide-react";
import { usePolling } from "../api.js";
import { fmt, JUDGED } from "../kpi.js";
import { Tower3D } from "./Tower3D.jsx";
import "./home.css";

// Live home: each tower is a 3D model you can turn, next to its live KPIs.
// The strip of tower names slides to the tower you are looking at, and the bar
// at the bottom always says what is on screen.

const FALLBACK_TOWERS = ["Chennai", "Delhi", "Kolkata", "Mumbai", "Berlin", "New York", "San Francisco", "Tokyo"]
  .map((name) => ({ tower_id: name.toLowerCase().replace(" ", "-"), tower_name: name, area: "" }));

const SECTION_CARDS = [
  { href: "#/ops", title: "Operations", text: "Live telemetry and the AI check of every location", icon: LayoutDashboard },
  { href: "#/approvals", title: "Human approval", text: "AI vs Quantum answers waiting for a person", icon: UserCheck, pending: true },
  { href: "#/data", title: "Location data", text: "Every KPI, file by file", icon: Database },
  { href: "#/planning", title: "Network planning", text: "Routing, new sites and spectrum", icon: Share2 },
  { href: "#/security", title: "Quantum security", text: "ML-KEM and ML-DSA locks, explained", icon: ShieldCheck },
  { href: "#/lab", title: "Attack lab", text: "Nine attacks, and how each is stopped", icon: Swords },
  { href: "#/help", title: "Key concepts", text: "Plain-English guide to every idea", icon: BookOpen },
];

const reducedMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

function towerView(row) {
  const detection = row.detection || {};
  return {
    id: row.tower_id,
    name: row.tower_name,
    area: row.area,
    kpis: row.window?.reading?.kpis || null,
    risk: detection.risk_score ?? null,
    status: detection.status || "waiting",
    severity: detection.severity || null,
    flags: detection.flags || [],
    bad: (detection.breaches || []).map((item) => item.metric),
    reason: detection.reason,
    byAi: detection.generation === "ai",
    predicted: detection.predicted || [],
  };
}

// The three antenna panels group the KPIs the detector judged bad.
function panelsFor(bad) {
  const any = (...keys) => keys.some((key) => bad.includes(key));
  return [
    { label: "Coverage", bad: any("Signal", "Dropped", "Handovers") },
    { label: "Delay", bad: any("Latency", "Jitter", "Ping") },
    { label: "Speed", bad: any("Download", "Upload", "Congestion", "Video") },
  ];
}

function useNow(ms = 1000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(id);
  }, [ms]);
  return now;
}

function timeOf(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleTimeString("en-IN", { hour12: false });
}

/* ---------------- tower name strip ---------------- */

function Ticker({ items, activeId, onPick }) {
  const trackRef = useRef(null);
  const [x, setX] = useState(0);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const onResize = () => setWidth(window.innerWidth);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  useLayoutEffect(() => {
    const track = trackRef.current;
    const el = track?.querySelector(`[data-key="${activeId}"]`);
    if (!el) return;
    setX(track.parentElement.clientWidth / 2 - (el.offsetLeft + el.offsetWidth / 2));
  }, [activeId, items, width]);
  return (
    <nav className="ticker" aria-label="Jump to a tower">
      <div className="ticker-track" ref={trackRef} style={{ transform: `translateX(${x}px)` }}>
        {items.map((item) => (
          <button type="button" key={item.id} data-key={item.id} className={`tk ${item.id === activeId ? "on" : ""}`} onClick={() => onPick(item.id)} aria-current={item.id === activeId ? "true" : undefined}>
            <i className={`tk-dot ${item.status}`} aria-hidden="true" />{item.title}<small>{item.tag}</small>
          </button>
        ))}
      </div>
    </nav>
  );
}

/* ---------------- one tower ---------------- */

function DataCard({ tower, incident }) {
  const live = tower.kpis;
  const next = tower.predicted[0];
  const incidentHref = incident ? (incident.status === "awaiting_approval" ? `#/approvals/${incident.id}` : `#/ops/${incident.id}`) : "#/ops";
  const tone = tower.status === "incident" ? "bad" : tower.status === "healthy" ? "ok" : "wait";
  return (
    <aside className="tcard" aria-label={`${tower.name} live data`}>
      <div className="tcard-head">
        <div>
          <span className="eyebrow">{tower.area}</span>
          <h2>{tower.name}</h2>
        </div>
        <span className={`tstate ${tone}`}><i />{tower.status === "incident" ? `Incident${tower.severity ? ` · ${tower.severity}` : ""}` : tower.status === "healthy" ? "Healthy" : "Waiting"}</span>
      </div>
      <div className="lh-risk">
        <div className="lh-risk-num"><b key={tower.risk} className="flash">{tower.risk ?? "—"}</b><span>/100 unusual</span></div>
        <div className="lh-risk-bar" aria-hidden="true"><i style={{ width: `${tower.risk ?? 0}%` }} /></div>
      </div>
      {tower.flags.length > 0
        ? <ul className="tflags">{tower.flags.map((flag) => <li key={flag}>{flag}</li>)}</ul>
        : <p className="tcalm">No problem in this window.</p>}
      {tower.reason && <p className="treason"><b>{tower.byAi ? "AI" : "Anomaly model"}:</b> {tower.reason}</p>}
      <dl className="tkpis">
        {JUDGED.map((kpi) => {
          const value = live?.[kpi.key];
          const bad = tower.bad.includes(kpi.key);
          return (
            <div key={kpi.key} className={bad ? "bad" : ""}>
              <dt>{kpi.name}</dt>
              <dd key={value} className="flash">{fmt(kpi.key, value)}<small>{kpi.unit}</small></dd>
            </div>
          );
        })}
      </dl>
      {next && <p className="tnext"><Activity size={15} aria-hidden="true" /> Next {next.minutes_ahead} min: <b>{next.label}</b> · {Math.round(next.probability * 100)}% likely</p>}
      <div className="tlinks">
        <a className="btn-primary" href={incidentHref}>{incident ? `Open ${incident.id}` : "Operations"}</a>
        <a className="btn-ghost" href="#/data">Location data</a>
      </div>
    </aside>
  );
}

function TowerFeature({ tower, incident, paused, index }) {
  const panels = panelsFor(tower.bad);
  return (
    <section className="feature" id={`ch-${tower.id}`} data-chapter={tower.id} aria-label={`${tower.name}, ${tower.area}`} style={{ "--tc": `var(--tower-${(index % 4) + 1})` }}>
      <div className="lh-stage">
        <div className="lh-stage-3d">
          <span className="lh-stage-tag">Live 3D · {tower.name}</span>
          <Tower3D name={tower.name} panels={panels} loss={(tower.kpis?.Dropped ?? 0) / 10} paused={paused} tone={index} />
          <div className="lh-stage-legend">
            {panels.map((pn) => <span key={pn.label} className={pn.bad ? "bad" : "ok"}><i />{pn.label} antenna</span>)}
            <span className="hint">Drag to turn</span>
          </div>
        </div>
        <DataCard tower={tower} incident={incident} />
      </div>
    </section>
  );
}

/* ---------------- AI and quantum ---------------- */

function AgentRail({ agents, events }) {
  const now = useNow(2000);
  const lastSeen = useMemo(() => {
    const map = {};
    (events || []).forEach((event) => {
      const at = Date.parse(event.started_at);
      if (!map[event.agent] || at > map[event.agent]) map[event.agent] = at;
    });
    return map;
  }, [events]);
  const feed = (events || []).filter((event) => event.status === "done" && event.output_summary).slice(0, 4);
  return (
    <div className="panel mind">
      <div className="mind-head"><span className="mind-icon ai"><Bot size={20} aria-hidden="true" /></span><div><span className="eyebrow">The AI</span><h3>{agents?.length || 11} agents read every file</h3></div></div>
      <p className="muted small">Five use AI: they find the problem, explain the cause, suggest a fix, review it and write the report. The rest are plain, checkable calculations.</p>
      <ol className="lh-rail">
        {(agents || []).map((agent) => {
          const seen = lastSeen[agent.name];
          const busy = seen && now - seen < 25000;
          return (
            <li key={agent.name} className={busy ? "busy" : ""} title={agent.role}>
              <i className="lh-rail-dot" aria-hidden="true" />
              <span className="r-name">{agent.name.replace(/Agent$/, "")}</span>
              <span className={`r-tag ${agent.uses_llm ? "ai" : ""}`}>{agent.uses_llm ? "AI" : "Calc"}</span>
              <span className="r-seen">{seen ? timeOf(seen) : "—"}</span>
            </li>
          );
        })}
      </ol>
      <ul className="lh-feed" aria-label="Latest agent work">
        {feed.map((event, i) => (
          <li key={`${event.agent}-${event.started_at}-${i}`}>
            <span>{timeOf(event.finished_at || event.started_at)} · {event.agent}</span>
            <p>{event.output_summary}</p>
          </li>
        ))}
        {feed.length === 0 && <li><span>Waiting for the next file…</span></li>}
      </ul>
    </div>
  );
}

function QuantumMind({ incidents }) {
  const tally = useMemo(() => {
    const count = { ai: 0, quantum: 0, tie: 0 };
    (incidents || []).forEach((inc) => { if (count[inc.winner] !== undefined) count[inc.winner] += 1; });
    return count;
  }, [incidents]);
  const total = tally.ai + tally.quantum + tally.tie || 1;
  const first = (incidents || []).find((inc) => inc.status === "awaiting_approval") || (incidents || [])[0];
  return (
    <div className="panel mind">
      <div className="mind-head"><span className="mind-icon q"><Atom size={20} aria-hidden="true" /></span><div><span className="eyebrow">The quantum</span><h3>Same problem, a second answer</h3></div></div>
      <p className="muted small">The fix is also chosen by BF-DCQO (with QAOA as a baseline) on a simulated quantum computer, and both answers are scored on the same model.</p>
      <div className="lh-qubits" aria-hidden="true">
        {Array.from({ length: 8 }, (_, i) => (
          <svg key={i} viewBox="0 0 40 40" style={{ "--d": `${2.6 + (i % 4) * 0.9}s`, "--dl": `${-i * 0.37}s` }}>
            <circle cx="20" cy="20" r="16" />
            <ellipse cx="20" cy="20" rx="16" ry="5" />
            <g className="q-arrow"><line x1="20" y1="20" x2="20" y2="6" /><circle cx="20" cy="6" r="2.6" /></g>
          </svg>
        ))}
      </div>
      <div className="tally">
        {[["ai", "AI wins"], ["quantum", "Quantum wins"], ["tie", "Ties"]].map(([key, label]) => (
          <div key={key} className={`tally-${key}`}>
            <b>{tally[key]}</b><span>{label}</span>
            <i aria-hidden="true"><em style={{ width: `${(tally[key] / total) * 100}%` }} /></i>
          </div>
        ))}
      </div>
      <p className="label-chip label-quantum">Quantum is simulated on a normal computer · a person always decides</p>
      {first && <a className="btn-ghost" href={`#/approvals/${first.id}`}>See {first.id}: AI vs Quantum</a>}
    </div>
  );
}

/* ---------------- the lock ---------------- */

function LockPanel({ status }) {
  const now = useNow(1000);
  const transfer = status?.processed?.[0]?.transfer;
  const done = status?.files_processed ?? 0;
  const total = status?.files_total ?? 100;
  const next = status?.next_run_at ? Math.max(0, Math.round((Date.parse(status.next_run_at) - now) / 1000)) : null;
  const plainPct = transfer ? (transfer.plaintext_bytes / transfer.envelope_bytes) * 100 : 30;
  return (
    <div className="panel lock">
      <div className="mind-head"><span className="mind-icon lk"><FileLock2 size={20} aria-hidden="true" /></span><div><span className="eyebrow">Post-quantum lock</span><h3>Every file travels sealed</h3></div></div>
      <div className="lock-grid">
        <div className="lock-left">
          <p className="muted small">Each 15-minute file is locked with a key a future quantum computer cannot break, and signed by every site. This is the last one.</p>
          <div className="envelope">
            <div className="env-row"><span>KPI file</span><i style={{ width: `${plainPct}%` }} /><b>{transfer ? `${transfer.plaintext_bytes.toLocaleString("en-IN")} B` : "—"}</b></div>
            <div className="env-row sealed"><span>Sealed</span><i style={{ width: "100%" }} /><b>{transfer ? `${transfer.envelope_bytes.toLocaleString("en-IN")} B` : "—"}</b></div>
          </div>
          <dl className="lock-facts">
            <div><dt>Lock</dt><dd>{transfer?.algorithm || "ML-KEM-768 + X25519, AES-256-GCM"}</dd></div>
            <div><dt>Signature</dt><dd>{transfer?.signature_algorithm || "ML-DSA-65"} · {transfer?.signed_by?.length ?? 8} sites signed</dd></div>
            <div><dt>Seal / open</dt><dd>{transfer ? `${transfer.seal_ms} ms / ${transfer.open_ms} ms` : "—"}</dd></div>
            <div><dt>Checked</dt><dd>{transfer ? (transfer.verified ? "Signature valid" : "Signature failed") : "—"}</dd></div>
          </dl>
        </div>
        <div className="files" aria-label={`${done} of ${total} files processed`}>
          <div className="files-grid" aria-hidden="true">
            {Array.from({ length: total }, (_, i) => <i key={i} className={i < done ? "done" : i === done ? "now" : ""} />)}
          </div>
          <p className="muted small">File <b>{done}</b> of {total}{next !== null ? <> · next in <b>{next}s</b></> : ""}</p>
        </div>
      </div>
    </div>
  );
}

/* ---------------- the page ---------------- */

function Home({ status }) {
  const [paused, setPaused] = useState(reducedMotion);
  const [active, setActive] = useState("chennai");
  const lastTower = useRef("chennai");
  const rootRef = useRef(null);
  const { data: incidents } = usePolling("/api/ops/incidents", 5000);
  const { data: events } = usePolling("/api/ops/events", 3000);
  const { data: agents } = usePolling("/api/ops/agents", 60000);

  const towers = useMemo(() => (status?.towers?.length ? status.towers : FALLBACK_TOWERS).map(towerView), [status]);
  const pending = status?.pending_approvals || 0;
  const withIssue = towers.filter((t) => t.status === "incident").length;
  const incidentFor = useCallback((id) => {
    const list = (incidents || []).filter((inc) => inc.tower_id === id);
    return list.find((inc) => inc.status === "awaiting_approval") || list[0] || null;
  }, [incidents]);

  // Which part of the page is in the middle of the screen.
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => { if (entry.isIntersecting) setActive(entry.target.dataset.chapter); });
    }, { rootMargin: "-45% 0px -50% 0px" });
    root.querySelectorAll("[data-chapter]").forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [towers.length]);

  const activeTower = towers.find((t) => t.id === active);
  if (activeTower) lastTower.current = activeTower.id;
  const goTo = (id) => document.getElementById(`ch-${id}`)?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "center" });
  const transfer = status?.processed?.[0]?.transfer;

  let barTitle = "Signal Warriors · live network";
  let barLinks = [["Operations", "#/ops"]];
  if (activeTower) {
    const inc = incidentFor(activeTower.id);
    barTitle = `${activeTower.name} · ${activeTower.area || ""} · unusual ${activeTower.risk ?? "—"}/100`;
    barLinks = [[inc ? `Open ${inc.id}` : "Operations", inc ? (inc.status === "awaiting_approval" ? `#/approvals/${inc.id}` : `#/ops/${inc.id}`) : "#/ops"], ["Location data", "#/data"]];
  } else if (active === "minds") {
    barTitle = "AI vs Quantum";
    barLinks = [["Human approval", "#/approvals"]];
  } else if (active === "sections") {
    barTitle = "All sections";
    barLinks = [["Attack lab", "#/lab"]];
  }

  return (
    <div className={`page live-home ${paused ? "still" : ""}`} ref={rootRef}>
      <header className="lh-hero">
        <div className="lh-copy">
          <span className="eyebrow">8 locations · 4 countries</span>
          <h1>Every location, <span className="grad">live in 3D</span>.</h1>
          <p>Eight locations send a KPI file every 15 minutes. AI finds the problems, AI and a quantum optimiser each suggest a fix, and a person approves. Scroll to visit each location, and drag its tower to turn it.</p>
        </div>
        <div className="lh-stats">
          <div><span>Files processed</span><b>{status?.files_processed ?? "—"}<small>/{status?.files_total ?? 100}</small></b></div>
          <div className={withIssue ? "warn" : ""}><span>Locations with an issue</span><b>{withIssue}<small>/{towers.length}</small></b></div>
          <div className={pending ? "warn" : ""}><span>Waiting for approval</span><b>{pending}</b></div>
          <div><span>Last file sealed in</span><b>{transfer ? transfer.seal_ms.toFixed(1) : "—"}<small> ms</small></b></div>
        </div>
      </header>

      <div className="features">
        <Ticker items={towers.map((t) => ({ id: t.id, title: t.name, tag: t.area || "", status: t.status }))} activeId={activeTower ? active : lastTower.current} onPick={goTo} />
        {towers.map((tower, i) => <TowerFeature key={tower.id} tower={tower} index={i} incident={incidentFor(tower.id)} paused={paused} />)}
      </div>

      <section className="lh-chapter" data-chapter="minds" aria-labelledby="minds-h">
        <div className="section-title"><div><span className="eyebrow">AI &amp; Quantum</span><h2 id="minds-h">Two minds, one network</h2></div></div>
        <div className="minds">
          <AgentRail agents={agents} events={events} />
          <QuantumMind incidents={incidents} />
        </div>
      </section>

      <section className="lh-chapter" data-chapter="lock" aria-label="Post-quantum lock">
        <LockPanel status={status} />
      </section>

      <section className="lh-chapter" data-chapter="sections" aria-labelledby="sections-h">
        <div className="section-title"><div><span className="eyebrow">Explore</span><h2 id="sections-h">Open a section</h2></div></div>
        <div className="sec-grid">
          {SECTION_CARDS.map(({ href, title, text, icon: Icon, pending: showPending }) => (
            <a key={href} className="sec-card" href={href}>
              <span className="sec-icon"><Icon size={20} aria-hidden="true" /></span>
              <b>{title}{showPending && pending > 0 && <em>{pending} waiting</em>}</b>
              <span>{text}</span>
            </a>
          ))}
        </div>
      </section>

      <div className="lh-bar" role="status">
        <button type="button" className="lh-play" onClick={() => setPaused((value) => !value)} aria-pressed={!paused} aria-label={paused ? "Play motion" : "Pause motion"}>
          {paused ? <Play size={15} /> : <Pause size={15} />}
        </button>
        <span className="lh-bar-title"><i className="live-dot" aria-hidden="true" />{barTitle}</span>
        <span className="lh-bar-links">{barLinks.map(([text, href]) => <a key={text} href={href}>{text} →</a>)}</span>
      </div>
    </div>
  );
}

export { Home };
