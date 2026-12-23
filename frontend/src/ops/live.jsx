import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDashed, Cpu, Lock, Radio, ShieldCheck, Sparkles } from "lucide-react";
import { api, clock } from "../api.js";
import { fmt, KPI_BY_KEY } from "../kpi.js";

// One fixed colour per tower (validated for colour-blind separation on the
// white card surface). Colour always follows the tower, never its rank.
const TOWER_COLORS = { "tower-1": "#257de0", "tower-2": "#f47230", "tower-3": "#00b894", "tower-4": "#f2a600" };
const TOWER_SHORT = { "tower-1": "T1", "tower-2": "T2", "tower-3": "T3", "tower-4": "T4" };
const HISTORY_FILES = 6; // 6 files x 15 minutes = the last 90 minutes of demo data

const reducedMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

// Width of an element, so SVG charts draw at real pixel size (text never stretches).
function useWidth(fallback = 600) {
  const ref = useRef(null);
  const [width, setWidth] = useState(fallback);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const measure = () => setWidth(Math.max(240, Math.round(el.getBoundingClientRect().width)));
    measure();
    window.addEventListener("resize", measure);
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
    observer?.observe(el);
    return () => { window.removeEventListener("resize", measure); observer?.disconnect(); };
  }, []);
  return [ref, width];
}

// Per-minute rows of the latest processed demo files. When a new file arrives,
// its 15 minutes are revealed one by one so the chart "streams" - it is a
// replay of recorded demo data, not live radio telemetry.
function useKpiHistory(status) {
  const [files, setFiles] = useState({});
  const [reveal, setReveal] = useState({ file: null, count: 15 });
  const processed = status?.processed || [];
  const wanted = processed.slice(0, HISTORY_FILES).map((item) => item.file);
  const key = wanted.join(",");

  useEffect(() => {
    let alive = true;
    const missing = wanted.filter((file) => !files[file]);
    if (!missing.length) {
      if (Object.keys(files).some((file) => !wanted.includes(file))) {
        setFiles((old) => Object.fromEntries(Object.entries(old).filter(([file]) => wanted.includes(file))));
      }
      return undefined;
    }
    Promise.all(missing.map((file) => api(`/api/ops/batches/${file}`).then((body) => [file, body.rows]).catch(() => null)))
      .then((loaded) => {
        if (!alive) return;
        const good = loaded.filter(Boolean);
        setFiles((old) => {
          const next = { ...old };
          good.forEach(([file, rows]) => { next[file] = rows; });
          return Object.fromEntries(Object.entries(next).filter(([file]) => wanted.includes(file)));
        });
        const newest = wanted[0];
        const hadHistory = Object.keys(files).length > 0;
        if (newest && missing.includes(newest) && hadHistory && !reducedMotion()) setReveal({ file: newest, count: 1 });
      });
    return () => { alive = false; };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!reveal.file || reveal.count >= 15) return undefined;
    const timer = setTimeout(() => setReveal((old) => ({ ...old, count: old.count + 1 })), 650);
    return () => clearTimeout(timer);
  }, [reveal]);

  return useMemo(() => {
    const minutes = [];
    [...wanted].reverse().forEach((file) => {
      const rows = files[file];
      if (!rows) return;
      const byTime = new Map();
      rows.forEach((row) => {
        if (!byTime.has(row.timestamp)) byTime.set(row.timestamp, { t: row.timestamp, towers: {} });
        byTime.get(row.timestamp).towers[row.tower_id] = row;
      });
      let list = [...byTime.values()].sort((a, b) => a.t.localeCompare(b.t));
      if (reveal.file === file) list = list.slice(0, reveal.count);
      minutes.push(...list);
    });
    return { minutes, streaming: Boolean(reveal.file && reveal.count < 15) };
  }, [files, key, reveal]); // eslint-disable-line react-hooks/exhaustive-deps
}

function networkSeries(minutes, key, reduce) {
  return minutes.map((minute) => {
    const values = Object.values(minute.towers).map((row) => row[key]).filter(Number.isFinite);
    if (!values.length) return null;
    const total = values.reduce((a, b) => a + b, 0);
    return reduce === "sum" ? total : total / values.length;
  }).filter((value) => value != null);
}

function Sparkline({ values, color = "var(--cyan)", width = 96, height = 30, label }) {
  if (values.length < 2) return <svg width={width} height={height} aria-hidden="true" />;
  const min = Math.min(...values); const max = Math.max(...values); const span = max - min || 1;
  const points = values.map((v, i) => [(i / (values.length - 1)) * (width - 4) + 2, height - 3 - ((v - min) / span) * (height - 6)]);
  const d = points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
  const last = points[points.length - 1];
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
      <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={last[0]} cy={last[1]} r="2.6" fill={color} />
    </svg>
  );
}

const CHART_KPIS = ["Throughput", "Latency", "PacketLoss", "SINR"];

function LiveChart({ minutes, streaming }) {
  const [kpiKey, setKpiKey] = useState("Throughput");
  const [hover, setHover] = useState(null);
  const [ref, width] = useWidth(640);
  const kpi = KPI_BY_KEY[kpiKey];
  const height = 300; const pad = { l: 44, r: 16, t: 14, b: 28 };
  const towers = Object.keys(TOWER_COLORS);
  const all = minutes.flatMap((m) => towers.map((id) => m.towers[id]?.[kpiKey]).filter(Number.isFinite));
  const limit = kpi.rule?.[1];
  let lo = Math.min(...all, limit ?? Infinity); let hi = Math.max(...all, limit ?? -Infinity);
  if (!Number.isFinite(lo)) { lo = 0; hi = 1; }
  const padY = (hi - lo) * 0.12 || 1; lo -= padY; hi += padY;
  if (kpiKey === "Throughput" || kpiKey === "PacketLoss" || kpiKey === "Latency") lo = Math.max(0, lo);
  const n = Math.max(minutes.length, 2);
  const x = (i) => pad.l + (i / (n - 1)) * (width - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - lo) / (hi - lo)) * (height - pad.t - pad.b);
  const ticks = [0, 1, 2, 3].map((i) => lo + ((hi - lo) * i) / 3);
  const timeLabel = (t) => t?.slice(11, 16);
  const xTicks = minutes.length > 1 ? [0, Math.floor((minutes.length - 1) / 2), minutes.length - 1] : [];

  const onMove = (event) => {
    const box = event.currentTarget.getBoundingClientRect();
    const i = Math.round(((event.clientX - box.left - pad.l) / (width - pad.l - pad.r)) * (n - 1));
    setHover(i >= 0 && i < minutes.length ? i : null);
  };
  const hm = hover != null ? minutes[hover] : null;

  return (
    <section className="panel noc-card live-chart">
      <header className="noc-head">
        <div>
          <h2>Live KPI stream</h2>
          <p>Per-minute samples from the latest {Math.ceil(minutes.length / 15) || 0} demo files · {kpi.name} ({kpi.unit || "index"})</p>
        </div>
        <div className="segmented small-seg" role="group" aria-label="KPI to chart">
          {CHART_KPIS.map((key) => (
            <button key={key} type="button" className={key === kpiKey ? "active" : ""} aria-pressed={key === kpiKey} onClick={() => setKpiKey(key)}>
              {KPI_BY_KEY[key].short}
            </button>
          ))}
        </div>
      </header>
      <ul className="chart-legend" aria-label="Towers">
        {towers.map((id) => <li key={id}><i style={{ background: TOWER_COLORS[id] }} />Tower 0{id.slice(-1)}</li>)}
        {limit != null && <li><i className="legend-limit" />Limit: {ruleLabel(kpi)}</li>}
        {streaming && <li className="streaming"><span className="live-dot" />Streaming new file…</li>}
      </ul>
      <div ref={ref} className="chart-box">
        {minutes.length < 2 ? <p className="note"><CircleDashed size={15} /> Waiting for the first demo file…</p> : (
          <svg width={width} height={height} role="img" aria-label={`${kpi.name} per tower over the last ${minutes.length} minutes`}
            onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={pad.l} x2={width - pad.r} y1={y(t)} y2={y(t)} className="grid-line" />
                <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="axis-text">{fmt(kpiKey, t)}</text>
              </g>
            ))}
            {xTicks.map((i) => <text key={i} x={x(i)} y={height - 8} textAnchor={i === 0 ? "start" : i === minutes.length - 1 ? "end" : "middle"} className="axis-text">{timeLabel(minutes[i].t)}</text>)}
            {limit != null && limit >= lo && limit <= hi && <line x1={pad.l} x2={width - pad.r} y1={y(limit)} y2={y(limit)} className="limit-line" />}
            {towers.map((id) => {
              const pts = minutes.map((m, i) => [i, m.towers[id]?.[kpiKey]]).filter(([, v]) => Number.isFinite(v));
              if (pts.length < 2) return null;
              const d = pts.map(([i, v], k) => `${k ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
              const [li, lv] = pts[pts.length - 1];
              return (
                <g key={id}>
                  <path d={d} fill="none" stroke={TOWER_COLORS[id]} strokeWidth="2" strokeLinejoin="round" className="series" />
                  <circle cx={x(li)} cy={y(lv)} r="4" fill={TOWER_COLORS[id]} stroke="var(--surface)" strokeWidth="2" className={streaming ? "head-pulse" : ""} />
                </g>
              );
            })}
            {hm && (
              <g>
                <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={height - pad.b} className="crosshair" />
                {towers.map((id) => Number.isFinite(hm.towers[id]?.[kpiKey]) && (
                  <circle key={id} cx={x(hover)} cy={y(hm.towers[id][kpiKey])} r="4.5" fill={TOWER_COLORS[id]} stroke="var(--surface)" strokeWidth="2" />
                ))}
              </g>
            )}
            <rect x={pad.l} y={pad.t} width={Math.max(0, width - pad.l - pad.r)} height={height - pad.t - pad.b} fill="transparent" />
          </svg>
        )}
        {hm && (
          <div className="chart-tip" style={{ left: Math.min(x(hover) + 12, width - 170) }} role="status">
            <b>{timeLabel(hm.t)} IST</b>
            {towers.map((id) => hm.towers[id] && (
              <span key={id}><i style={{ background: TOWER_COLORS[id] }} />Tower 0{id.slice(-1)}<em>{fmt(kpiKey, hm.towers[id][kpiKey])} {kpi.unit}</em></span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function ruleLabel(kpi) {
  return `${kpi.rule[0] === "<" ? "below" : "above"} ${kpi.rule[1]}${kpi.unit ? ` ${kpi.unit}` : ""} is bad`;
}

const STATE = {
  incident: { label: "Issue", icon: AlertOctagon, cls: "st-bad" },
  predicted: { label: "At risk", icon: AlertTriangle, cls: "st-warn" },
  healthy: { label: "Healthy", icon: CheckCircle2, cls: "st-ok" },
  nodata: { label: "No data", icon: CircleDashed, cls: "st-none" },
};

// The four towers send each 15-minute file to the NOC over a locally simulated,
// post-quantum sealed link. Moving dots show the transfer while playback runs.
function TowerMap({ towers, transfer, live }) {
  const [ref, width] = useWidth(380);
  const h = 270; const cx = width / 2; const cy = h / 2;
  const rx = Math.min(width / 2 - 62, 170); const ry = 88;
  const spots = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  const animate = live && !reducedMotion();
  return (
    <section className="panel noc-card tower-map">
      <header className="noc-head">
        <div><h2>Live tower link</h2><p>4 towers → NOC · simulated on this computer</p></div>
        {transfer && <span className="chip-ok"><ShieldCheck size={13} /> {transfer.verified ? "Signed & verified" : "Check failed"}</span>}
      </header>
      <div ref={ref} className="map-box">
        <svg width={width} height={h} role="img" aria-label="Map of the four towers sending data to the network operations centre">
          <defs>
            <radialGradient id="noc-glow"><stop offset="0%" stopColor="#0ea5e9" stopOpacity=".22" /><stop offset="100%" stopColor="#0ea5e9" stopOpacity="0" /></radialGradient>
            <pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#cfd9e8" /></pattern>
          </defs>
          <rect width={width} height={h} fill="url(#dots)" />
          <circle cx={cx} cy={cy} r="46" fill="url(#noc-glow)" />
          {towers.map((tower, i) => {
            const [sx, sy] = spots[i % 4];
            const tx = cx + sx * rx; const ty = cy + sy * ry;
            const state = STATE[tower.detection?.status || "nodata"];
            const path = `M${tx},${ty} Q${(tx + cx) / 2 + sy * 26},${(ty + cy) / 2 - sx * 18} ${cx},${cy}`;
            const Icon = state.icon;
            return (
              <g key={tower.tower_id} className={state.cls}>
                <path id={`link-${i}`} d={path} className={`map-link ${animate ? "flowing" : ""}`} />
                {animate && [0, 1, 2].map((k) => (
                  <circle key={k} r="2.6" className="packet">
                    <animateMotion dur="2.4s" begin={`${k * 0.8}s`} repeatCount="indefinite"><mpath href={`#link-${i}`} /></animateMotion>
                  </circle>
                ))}
                {tower.detection?.status === "incident" && animate && <circle cx={tx} cy={ty} r="13" className="pulse-ring" />}
                <circle cx={tx} cy={ty} r="13" className="tower-node" />
                <foreignObject x={tx - 8} y={ty - 8} width="16" height="16"><Icon size={16} className="node-icon" aria-hidden="true" /></foreignObject>
                <text x={tx} y={sy > 0 ? ty + 31 : ty - 36} textAnchor="middle" className="map-label">{tower.tower_name}</text>
                <text x={tx} y={sy > 0 ? ty + 45 : ty - 22} textAnchor="middle" className={`map-sub ${state.cls}`}>{state.label}</text>
              </g>
            );
          })}
          <rect x={cx - 34} y={cy - 18} width="68" height="36" rx="10" className="noc-node" />
          <text x={cx} y={cy + 5} textAnchor="middle" className="noc-text">NOC</text>
        </svg>
      </div>
      <p className="map-foot">
        <Lock size={13} /> {transfer ? `${transfer.algorithm} · ${transfer.envelope_bytes.toLocaleString()} bytes sealed in ${transfer.seal_ms.toFixed(0)} ms` : "Each file is sealed with post-quantum encryption before it reaches the NOC."}
      </p>
    </section>
  );
}

function UrgencyBars({ towers }) {
  return (
    <section className="panel noc-card">
      <header className="noc-head"><div><h2>Tower urgency</h2><p>Risk score from the latest 15-minute window (0–100)</p></div></header>
      <ul className="urgency-list">
        {towers.map((tower) => {
          const d = tower.detection; const state = STATE[d?.status || "nodata"]; const Icon = state.icon;
          const score = d?.risk_score ?? 0;
          return (
            <li key={tower.tower_id}>
              <div className="ul-row">
                <span><i style={{ background: TOWER_COLORS[tower.tower_id] }} aria-hidden="true" />{tower.tower_name} <small>{tower.area}</small></span>
                <b>{d ? score : "—"}</b>
              </div>
              <div className="ul-track" role="img" aria-label={`${tower.tower_name} urgency ${score} of 100, ${state.label}`}>
                <i className={state.cls} style={{ width: `${score}%` }} />
              </div>
              <small className={`ul-state ${state.cls}`}><Icon size={12} aria-hidden="true" /> {state.label}{d?.flags?.length ? ` · ${d.flags.slice(0, 3).join(", ")}${d.flags.length > 3 ? "…" : ""}` : ""}</small>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

const AGENT_ICON = { QuantumAgent: Cpu, OptimizerAgent: Sparkles, AnalyzerAgent: Sparkles, BriefAgent: Sparkles, ReviewerAgent: ShieldCheck, TransferAgent: Lock };

function LiveFeed({ events, incidents, pending }) {
  const items = [];
  (incidents || []).slice(0, 4).forEach((inc) => items.push({
    key: `inc-${inc.id}-${inc.status}`, time: inc.updated_at, kind: inc.severity === "high" ? "critical" : "degraded",
    title: `${inc.id} · ${inc.tower_name}`, text: inc.flags?.join(", ") || inc.summary, tag: inc.status.replace(/_/g, " "),
  }));
  (events || []).filter((e) => e.status !== "running").slice(0, 8).forEach((e, i) => items.push({
    key: `ev-${e.run_id}-${e.agent}-${e.finished_at || i}`, time: e.finished_at || e.started_at,
    kind: e.status === "done" ? "info" : e.status === "ai_unavailable" ? "degraded" : e.status === "error" ? "critical" : "info",
    title: `${e.agent.replace("Agent", "")} agent · ${e.run_id.replace("batch:", "")}`, text: e.output_summary || e.error || "", agent: e.agent,
  }));
  items.sort((a, b) => String(b.time).localeCompare(String(a.time)));
  const labels = { critical: "Critical", degraded: "Degraded", info: "Event" };
  return (
    <section className="panel noc-card live-feed">
      <header className="noc-head">
        <div><h2>Alarms &amp; events</h2><p>Incidents and agent activity, newest first</p></div>
        {pending > 0 && <a href="#/approvals" className="count-badge" aria-label={`${pending} waiting for approval`}>{pending}</a>}
      </header>
      {!items.length ? <p className="note"><CircleDashed size={15} /> Nothing yet. Events appear as files are processed.</p> : (
        <ul aria-live="polite">
          {items.slice(0, 8).map((item) => {
            const Icon = item.kind === "critical" ? AlertOctagon : item.kind === "degraded" ? AlertTriangle : (AGENT_ICON[item.agent] || Radio);
            return (
              <li key={item.key} className={`feed-item fi-${item.kind}`}>
                <div className="fi-top">
                  <span className={`fi-pill fi-${item.kind}`}><Icon size={12} aria-hidden="true" /> {labels[item.kind]}</span>
                  {item.tag && <code>{item.tag}</code>}
                  <time>{clock(item.time)}</time>
                </div>
                <b>{item.title}</b>
                {item.text && <p>{item.text}</p>}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export { LiveChart, LiveFeed, networkSeries, Sparkline, TOWER_COLORS, TOWER_SHORT, TowerMap, UrgencyBars, useKpiHistory };
