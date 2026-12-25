import { useEffect, useMemo, useState } from "react";
import { Activity, AlertOctagon, AlertTriangle, CheckCircle2, Clock, Pause, Play, Radio, Signal, Unplug } from "lucide-react";
import { fmt, isBad, JUDGED, KPI_BY_KEY, limitOf } from "../kpi.js";
import { Sparkline, useWidth } from "./live.jsx";

// Simulated live telemetry: one reading per location every few seconds from
// GET /api/live. Not radio telemetry, and it never opens incidents by itself.

const KEEP = 90;
const SCENARIO = { normal: "Normal", coverage: "Weak coverage", congestion: "Busy cells", transport: "Slow transport link" };
const STATE = {
  high: { label: "Serious", icon: AlertOctagon, cls: "st-bad" },
  medium: { label: "Unusual", icon: AlertTriangle, cls: "st-warn" },
  healthy: { label: "Normal", icon: CheckCircle2, cls: "st-ok" },
};

function useLiveTelemetry() {
  const [ticks, setTicks] = useState([]);
  const [running, setRunning] = useState(true);
  const [interval, setIntervalSec] = useState(2);
  const [state, setState] = useState("connecting");
  useEffect(() => {
    if (!running) return undefined;
    setState("connecting");
    const source = new EventSource(`/api/live?interval=${interval}`);
    source.onmessage = (event) => {
      const tick = JSON.parse(event.data);
      tick.byId = Object.fromEntries(tick.locations.map((item) => [item.tower_id, item]));
      // seq 1 again = a new simulation (after a pause or a reconnect): do not join it to the old lines
      setTicks((old) => (tick.seq === 1 ? [tick] : [...old.slice(1 - KEEP), tick]));
      setState("live");
    };
    source.onerror = () => setState("reconnecting");
    return () => source.close();
  }, [running, interval]);
  return { ticks, running, setRunning, interval, setInterval: setIntervalSec, state: running ? state : "paused" };
}

const TILES = [
  { key: "Download", title: "Average download", icon: Activity },
  { key: "Latency", title: "Average delay", icon: Clock },
  { key: "Signal", title: "Average signal", icon: Signal },
  { key: "Dropped", title: "Dropped connections", icon: Unplug },
];

function LiveTiles({ ticks }) {
  return TILES.map(({ key, title, icon: Icon }) => {
    const series = ticks.map((tick) => tick.locations.reduce((sum, item) => sum + item.kpis[key], 0) / tick.locations.length);
    const value = series[series.length - 1];
    const latest = ticks[ticks.length - 1]?.locations || [];
    const bad = latest.filter((item) => isBad(key, item.kpis[key])).length;
    return (
      <article key={key} className="kpi-tile">
        <div className="kt-top"><span><Icon size={14} aria-hidden="true" /> {title}</span></div>
        <div className="kt-main">
          <b>{fmt(key, value)}<small> {KPI_BY_KEY[key].unit}</small></b>
          <Sparkline values={series.slice(-45)} label={`${title} over the last ${Math.min(series.length, 45)} readings`} />
        </div>
        <small className={`kt-foot ${bad ? "bad" : "ok"}`}>
          {!latest.length ? "Waiting for the live feed" : bad
            ? <><AlertTriangle size={12} aria-hidden="true" /> Unusual in {bad} of {latest.length} locations</>
            : <><CheckCircle2 size={12} aria-hidden="true" /> Normal in all locations</>}
        </small>
      </article>
    );
  });
}

function LiveLines({ ticks, kpiKey, selected, names }) {
  const [hover, setHover] = useState(null);
  const [ref, width] = useWidth(640);
  const kpi = KPI_BY_KEY[kpiKey];
  const height = 270; const pad = { l: 46, r: 14, t: 12, b: 26 };
  const ids = ticks[0]?.locations.map((item) => item.tower_id) || [];
  const limit = limitOf(kpiKey);
  const all = ticks.flatMap((tick) => tick.locations.map((item) => item.kpis[kpiKey]));
  if (limit != null) all.push(limit);
  let lo = Math.min(...all); let hi = Math.max(...all);
  const room = (hi - lo) * 0.08 || 1; lo -= room; hi += room;
  const n = Math.max(ticks.length, 2);
  const x = (i) => pad.l + (i / (n - 1)) * (width - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - lo) / (hi - lo)) * (height - pad.t - pad.b);
  const time = (tick) => new Date(tick.timestamp).toLocaleTimeString("en-IN", { hour12: false });
  const path = (id) => ticks.map((tick, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(tick.byId[id].kpis[kpiKey]).toFixed(1)}`).join("");
  const onMove = (event) => {
    const box = event.currentTarget.getBoundingClientRect();
    const i = Math.round(((event.clientX - box.left - pad.l) / (width - pad.l - pad.r)) * (n - 1));
    setHover(i >= 0 && i < ticks.length ? i : null);
  };
  const tick = hover != null ? ticks[hover] : null;
  const last = ticks[ticks.length - 1];
  return (
    <div ref={ref} className="chart-box">
      {ticks.length < 2 ? <p className="note" style={{ minHeight: height }}>Waiting for live readings…</p> : (
        <svg width={width} height={height} role="img" onMouseMove={onMove} onMouseLeave={() => setHover(null)}
          aria-label={`${kpi.name} live. ${names[selected]} is now ${fmt(kpiKey, last.byId[selected].kpis[kpiKey])} ${kpi.unit}`}>
          {[0, 1, 2, 3].map((i) => lo + ((hi - lo) * i) / 3).map((value) => (
            <g key={value}>
              <line x1={pad.l} x2={width - pad.r} y1={y(value)} y2={y(value)} className="grid-line" />
              <text x={pad.l - 8} y={y(value) + 4} textAnchor="end" className="axis-text">{fmt(kpiKey, value)}</text>
            </g>
          ))}
          <text x={pad.l} y={height - 7} className="axis-text">{time(ticks[0])}</text>
          <text x={width - pad.r} y={height - 7} textAnchor="end" className="axis-text">{time(last)}</text>
          {limit != null && <line x1={pad.l} x2={width - pad.r} y1={y(limit)} y2={y(limit)} className="limit-line" />}
          {ids.filter((id) => id !== selected).map((id) => <path key={id} d={path(id)} fill="none" className="lt-other" />)}
          <path d={path(selected)} fill="none" className="lt-main" />
          <circle cx={x(ticks.length - 1)} cy={y(last.byId[selected].kpis[kpiKey])} r="4.5" className="lt-head" />
          {tick && <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={height - pad.b} className="crosshair" />}
        </svg>
      )}
      {tick && (
        <div className="chart-tip" style={{ left: Math.max(4, Math.min(x(hover) + 12, width - 190)) }}>
          <b>{time(tick)}</b>
          {tick.locations.map((item) => (
            <span key={item.tower_id} className={item.tower_id === selected ? "tip-main" : ""}>{names[item.tower_id]}
              <em className={isBad(kpiKey, item.kpis[kpiKey]) ? "bad" : ""}>{fmt(kpiKey, item.kpis[kpiKey])} {kpi.unit}</em></span>
          ))}
        </div>
      )}
    </div>
  );
}

function LiveTelemetry({ live, towers }) {
  const { ticks, running, setRunning, interval, setInterval, state } = live;
  const [picked, setPicked] = useState(null);
  const [kpiKey, setKpiKey] = useState("Download");
  const names = useMemo(() => Object.fromEntries(towers.map((t) => [t.tower_id, t.tower_name])), [towers]);
  const selected = picked || towers[0].tower_id;
  const latest = ticks[ticks.length - 1];
  const now = latest?.byId[selected];
  const labels = { live: "Streaming", connecting: "Connecting…", reconnecting: "Reconnecting…", paused: "Paused" };
  return (
    <section className="panel noc-card live-tele" aria-label="Live telemetry">
      <header className="noc-head">
        <div>
          <h2>Live telemetry <span className={`live-pill ${state === "live" ? "on" : "off"}`} role="status">{state === "live" && <span className="live-dot" />} {labels[state]}</span></h2>
          <p><b className="lt-sim">Simulated live · not radio telemetry.</b> New readings for {towers.length} locations every {interval} s, checked by the anomaly model.</p>
        </div>
        <div className="lt-controls">
          <label>Every <select value={interval} onChange={(e) => setInterval(Number(e.target.value))}>
            {[1, 2, 5].map((s) => <option key={s} value={s}>{s} s</option>)}
          </select></label>
          <button type="button" className="ghost" onClick={() => setRunning(!running)}>{running ? <><Pause size={14} /> Pause</> : <><Play size={14} /> Start</>}</button>
        </div>
      </header>
      <div className="lt-places" role="group" aria-label="Choose a location">
        {towers.map((tower) => {
          const item = latest?.byId[tower.tower_id];
          const s = STATE[item?.severity || "healthy"]; const Icon = item ? s.icon : Radio;
          return (
            <button key={tower.tower_id} type="button" className={`lt-place ${item ? s.cls : ""}`} aria-pressed={selected === tower.tower_id} onClick={() => setPicked(tower.tower_id)}>
              <Icon size={14} aria-hidden="true" /><b>{tower.tower_name}</b><small>{item ? s.label : "…"}</small>
            </button>
          );
        })}
      </div>
      <div className="lt-body">
        <div className="lt-chart">
          <div className="lt-legend">
            <b>{KPI_BY_KEY[kpiKey].name}{KPI_BY_KEY[kpiKey].unit ? ` (${KPI_BY_KEY[kpiKey].unit})` : ""}</b>
            <span><i className="lg-main" /> {names[selected]}</span><span><i className="lg-other" /> other locations</span><span><i className="lg-lim" /> learned limit</span>
          </div>
          <LiveLines ticks={ticks} kpiKey={kpiKey} selected={selected} names={names} />
        </div>
        <div className="lt-side">
          <p className="lt-now"><b>{names[selected]}</b>{now && <> · {SCENARIO[now.scenario]} · unusualness <b>{now.risk}</b>/100</>}</p>
          <div className="lt-kpis" role="group" aria-label="Choose a KPI to chart">
            {JUDGED.map((kpi) => {
              const bad = now && isBad(kpi.key, now.kpis[kpi.key]);
              return (
                <button key={kpi.key} type="button" aria-pressed={kpi.key === kpiKey} className={bad ? "is-bad" : ""} title={kpi.meaning} onClick={() => setKpiKey(kpi.key)}>
                  <span>{bad && <AlertTriangle size={12} aria-label="Unusual" />}{kpi.name}</span>
                  <b>{fmt(kpi.key, now?.kpis[kpi.key])}<small> {kpi.unit}</small></b>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

export { LiveTelemetry, LiveTiles, useLiveTelemetry };
