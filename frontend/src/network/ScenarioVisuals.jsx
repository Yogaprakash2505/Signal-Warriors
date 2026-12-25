import { useEffect, useState } from "react";
import { AlertTriangle, ArrowRight, Cable, CheckCircle2, CloudRainWind, Radio, RadioTower, Share2, Trophy, Unplug, Wifi } from "lucide-react";
import { fmt, isBad, JUDGED, KPI_BY_KEY, learnedFor } from "../kpi.js";
import { getJson, pct } from "./planningData.js";

const LOOK = {
  current: { icon: CheckCircle2, tone: "calm", short: "Everyday picture" },
  flood: { icon: CloudRainWind, tone: "alert", short: "2 sites without power" },
  stadium: { icon: Trophy, tone: "alert", short: "Big crowd in one place" },
  fiber_cut: { icon: Cable, tone: "alert", short: "1 sea cable broken" },
  interference: { icon: Wifi, tone: "alert", short: "A third of the band is noisy" },
};

function ScenarioCards({ items, value, onChange }) {
  return (
    <div className="sv-cards" role="radiogroup" aria-label="Scenario">
      {items.map((item) => {
        const look = LOOK[item.id] || LOOK.current; const Icon = look.icon;
        return (
          <button key={item.id} type="button" role="radio" aria-checked={value === item.id} className={`sv-card sv-${look.tone}`} onClick={() => onChange(item.id)}>
            <span className="sv-icon"><Icon size={20} aria-hidden="true" /></span>
            <span><b>{item.name}</b><small>{look.short}</small></span>
          </button>
        );
      })}
    </div>
  );
}

/* ---------- small animated picture of the event (illustration, not data) ---------- */
const Mast = ({ x, y = 96, off = false }) => (
  <g transform={`translate(${x},${y})`} className={off ? "sc-mast off" : "sc-mast"}>
    <path d="M-11 0 L0 -56 L11 0 M-8 -15 H8 M-5.5 -29 H5.5 M-8 -15 L5.5 -29 M8 -15 L-5.5 -29" />
    <circle cy="-59" r="3.5" />
  </g>
);
const Waves = ({ x, y, bad = false }) => (
  <g className={bad ? "sc-waves bad" : "sc-waves"}>{[12, 22, 32].map((r, i) => <circle key={r} cx={x} cy={y} r={r} style={{ animationDelay: `${i * 0.35}s` }} />)}</g>
);

function EventPicture({ id }) {
  const labels = {
    current: "Working towers", flood: "Towers standing in flood water without power", stadium: "A crowd around a stadium next to a tower",
    fiber_cut: "A broken cable under a ship", interference: "Faulty equipment sending noise next to a tower",
  };
  return (
    <svg viewBox="0 0 260 130" className="sc-picture" role="img" aria-label={labels[id] || labels.current}>
      {id === "flood" ? (
        <>
          <Mast x={85} off /><Mast x={175} off />
          {[20, 55, 120, 150, 215, 240].map((x, i) => <path key={x} className="sc-rain" d={`M${x} 8 l-5 14`} style={{ animationDelay: `${i * 0.17}s` }} />)}
          <path className="sc-water" d="M-60 84 q15 -9 30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 V130 H-60 Z" />
          <path className="sc-water two" d="M-60 95 q15 -7 30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 V130 H-60 Z" />
        </>
      ) : id === "stadium" ? (
        <>
          <path className="sc-ground" d="M0 112 H260" />
          <path className="sc-stadium" d="M70 112 V84 Q135 58 200 84 V112 Z M92 112 V94 Q135 78 178 94 V112" />
          {Array.from({ length: 30 }, (_, i) => <circle key={i} className="sc-person" cx={14 + (i % 15) * 16.5} cy={118 + Math.floor(i / 15) * 7} r="2.6" style={{ animationDelay: `${(i * 7 % 10) / 10}s` }} />)}
          <Mast x={232} y={112} /><Waves x={232} y={53} bad />
        </>
      ) : id === "fiber_cut" ? (
        <>
          <path className="sc-ship" d="M106 44 H158 L150 58 H114 Z M122 44 V32 H142 V44" />
          <path className="sc-anchor" d="M132 58 V98 M125 92 Q132 104 139 92" />
          <path className="sc-water two" d="M-60 58 q15 -5 30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 t30 0 V130 H-60 Z" />
          <path className="sc-cable" d="M0 108 Q60 116 116 104 M148 106 Q200 118 260 108" />
          <path className="sc-spark" d="M122 96 l6 8 M142 96 l-6 8 M132 110 v8" />
        </>
      ) : id === "interference" ? (
        <>
          <path className="sc-ground" d="M0 112 H260" />
          <Mast x={75} y={112} /><Waves x={75} y={53} />
          <rect className="sc-box" x="168" y="84" width="34" height="28" rx="4" /><path className="sc-boxline" d="M185 84 V68" /><Waves x={185} y={66} bad />
        </>
      ) : (
        <>
          <path className="sc-ground" d="M0 112 H260" />
          {[55, 130, 205].map((x) => <g key={x}><Mast x={x} y={112} /><Waves x={x} y={53} /></g>)}
        </>
      )}
    </svg>
  );
}

/* ---------- what changed in the KPIs ---------- */
function impactRows(before, after, names) {
  const rows = [];
  Object.keys(after).forEach((id) => {
    JUDGED.forEach(({ key, worse }) => {
      const learned = learnedFor(key);
      if (!learned) return;
      const change = Math.abs(after[id][key] - before[id][key]) / Math.abs(learned.limit - learned.normal);
      const worsened = worse === "<" ? after[id][key] < before[id][key] : after[id][key] > before[id][key];
      if (change > 0.5 && worsened) rows.push({ id, name: names[id], key, change, from: before[id][key], to: after[id][key], learned });
    });
  });
  return rows.sort((a, b) => b.change - a.change).slice(0, 6);
}

function ImpactRow({ row }) {
  const kpi = KPI_BY_KEY[row.key];
  const ends = [row.from, row.to, row.learned.normal, row.learned.limit];
  const lo = Math.min(...ends); const span = Math.max(...ends) - lo || 1;
  const at = (value) => `${4 + (92 * (value - lo)) / span}%`;
  const left = Math.min(row.from, row.to);
  const bad = isBad(row.key, row.to);
  const label = `${row.name}, ${kpi.name}: today ${fmt(row.key, row.from)}, in this event ${fmt(row.key, row.to)} ${kpi.unit}, learned limit ${fmt(row.key, row.learned.limit)}`;
  return (
    <li title={label}>
      <span className="ir-name"><b>{row.name}</b> {kpi.name}</span>
      <span className="ir-track" role="img" aria-label={label}>
        <i className="ir-limit" style={{ left: at(row.learned.limit) }} />
        <i className="ir-line" style={{ left: at(left), width: `${(92 * Math.abs(row.to - row.from)) / span}%` }} />
        <i className="ir-dot from" style={{ left: at(row.from) }} /><i className={`ir-dot ${bad ? "bad" : "to"}`} style={{ left: at(row.to) }} />
      </span>
      <span className="ir-value">{fmt(row.key, row.from)} → <b>{fmt(row.key, row.to)}</b> <small>{kpi.unit}</small>{bad && <AlertTriangle size={13} aria-label="Past its learned limit" />}</span>
    </li>
  );
}

/* ---------- three results at a glance ---------- */
function useGlance(scenario, focus) {
  const [state, setState] = useState({ scenario: null, error: "" });
  useEffect(() => {
    if (!focus) return undefined;
    let active = true;
    const load = (id) => Promise.all([
      getJson(`/api/network/routing?scenario=${id}`), getJson(`/api/network/placement?scenario=${id}`),
      getJson(`/api/network/spectrum?scenario=${id}&location=${focus}`), getJson(`/api/network/scenarios/${id}`),
    ]).then(([routing, placement, spectrum, kpis]) => ({ routing, placement, spectrum, kpis }));
    Promise.all([load("current"), scenario === "current" ? null : load(scenario)])
      .then(([today, event]) => { if (active) setState({ scenario, today, event: event || today, error: "" }); })
      .catch((cause) => { if (active) setState({ scenario, error: cause.message }); });
    return () => { active = false; };
  }, [scenario, focus]);
  return state;
}

function GlanceCard({ icon: Icon, title, hint, bars, max, limit, onOpen, active }) {
  return (
    <button type="button" className={`gl-card ${active ? "gl-active" : ""}`} aria-pressed={active} onClick={onOpen}>
      <span className="gl-title"><Icon size={16} aria-hidden="true" /> {title}</span>
      <span className="gl-bars">
        {bars.map((bar) => (
          <span key={bar.label} className={`gl-row gl-${bar.kind}`}>
            <small>{bar.label}</small>
            <span className="gl-track"><i style={{ width: `${Math.min(100, (100 * bar.value) / max)}%` }} />{limit && <em style={{ left: `${(100 * limit) / max}%` }} />}</span>
            <b>{pct(bar.value)}</b>
          </span>
        ))}
      </span>
      <span className="gl-hint">{hint} <ArrowRight size={13} aria-hidden="true" /></span>
    </button>
  );
}

function ScenarioOverview({ item, locations, tab, onTab }) {
  const glance = useGlance(item.id, item.focus);
  const names = Object.fromEntries(locations.map((place) => [place.id, place.name]));
  if (glance.error) return <p className="error" role="alert">{glance.error}</p>;
  const ready = glance.scenario === item.id;
  const calm = item.id === "current";
  const place = names[item.focus] || "";
  const failed = item.failed_towers;
  const rows = ready && !calm ? impactRows(glance.today.kpis.averages, Object.fromEntries(Object.entries(glance.event.kpis.averages).filter(([id]) => !failed.includes(id))), names) : [];
  const series = (get) => [
    ...(calm ? [] : [{ label: "Today", kind: "today", value: get(glance.today)[0] }]),
    { label: calm ? "Without a plan" : "Event, no plan", kind: "event", value: get(glance.event)[0] },
    { label: "With the plan", kind: "plan", value: get(glance.event)[1] },
  ];
  const load = ready ? series((d) => [d.routing.baseline_max_utilisation, d.routing.max_utilisation]) : [];
  const cells = ready ? glance.event.placement.new_sites.length : 0;
  return (
    <div className="sv-overview">
      <div className="sv-story">
        <EventPicture id={item.id} />
        <div className="sv-text">
          <h4>{item.name}</h4>
          <p>{item.story}</p>
          {item.kpi_file && <small>Invented event. KPI file: <a href="#/data"><code>data/scenarios/{item.kpi_file}</code></a></small>}
        </div>
        <div className="sv-impact">
          <h4>{calm ? "KPI changes" : "What gets worse"}</h4>
          {calm && <p className="small muted"><CheckCircle2 size={14} aria-hidden="true" /> No event. Choose another scenario to see what it changes.</p>}
          {!ready && !calm && <p className="small muted" role="status">Comparing with today…</p>}
          {ready && !calm && (
            <ul className="ir-list">
              {failed.map((id) => <li key={id} className="ir-down"><Unplug size={15} aria-hidden="true" /> <b>{names[id]}</b> site has no power</li>)}
              {item.cut_links.map((pair) => <li key={pair.join()} className="ir-down"><Unplug size={15} aria-hidden="true" /> Cable <b>{pair.map((id) => names[id] || "core").join(" – ")}</b> is cut</li>)}
              {rows.map((row) => <ImpactRow key={`${row.id}-${row.key}`} row={row} />)}
            </ul>
          )}
          {rows.length > 0 && <p className="ir-legend"><span><i className="ir-dot from" /> today</span><span><i className="ir-dot bad" /> in this event</span><span><i className="ir-limit" /> learned limit</span></p>}
        </div>
      </div>
      <div className="gl-grid" aria-busy={!ready}>
        {ready ? (
          <>
            <GlanceCard icon={Share2} title="Busiest link" bars={load} max={Math.max(1.2, ...load.map((bar) => bar.value))} limit={0.9}
              hint="Line = 90%, congested above it. Lower is better" active={tab === "routing"} onOpen={() => onTab("routing")} />
            <GlanceCard icon={RadioTower} title="People covered (assumed)" bars={series((d) => [d.placement.coverage_before, d.placement.coverage_after])} max={1}
              hint={`${cells} ${failed.length ? "emergency cells" : "new sites"} in the plan. Higher is better`} active={tab === "placement"} onOpen={() => onTab("placement")} />
            <GlanceCard icon={Radio} title={`Traffic served in ${place}`} bars={series((d) => [d.spectrum.plans[0].demand_served, d.spectrum.plans[2].demand_served])} max={1}
              hint="By sharing the band better. Higher is better" active={tab === "spectrum"} onOpen={() => onTab("spectrum")} />
          </>
        ) : <p className="pipeline-empty" role="status">Running the three planners…</p>}
      </div>
    </div>
  );
}

/* ---------- link load, before and after the plan ---------- */
function LinkLoads({ result }) {
  const names = Object.fromEntries(result.nodes.map((node) => [node.id, node.kind === "core" ? "Core" : node.name]));
  const links = [...result.links].sort((a, b) => Math.max(b.baseline_utilisation, b.utilisation) - Math.max(a.baseline_utilisation, a.utilisation));
  const max = Math.max(1.2, ...links.map((link) => Math.max(link.baseline_utilisation, link.utilisation)));
  const at = (value) => `${(100 * value) / max}%`;
  return (
    <div className="ll">
      <h4>How full is each link?</h4>
      <p className="ir-legend"><span><i className="ir-dot from" /> shortest path only</span><span><i className="ir-dot to" /> with the plan</span><span><i className="ir-limit" /> 90% = congested</span></p>
      <ul>
        {links.map((link) => {
          const { baseline_utilisation: from, utilisation: to } = link;
          const label = `${names[link.source]} – ${names[link.target]}`;
          return (
            <li key={label} title={`${label}: ${pct(from)} → ${pct(to)} of ${link.capacity_mbps} Mbps`}>
              <span>{label}</span>
              <span className="ir-track" role="img" aria-label={`${label}: from ${pct(from)} to ${pct(to)} full`}>
                <i className="ir-limit" style={{ left: at(0.9) }} />
                <i className="ir-line" style={{ left: at(Math.min(from, to)), width: at(Math.abs(to - from)) }} />
                <i className="ir-dot from" style={{ left: at(from) }} /><i className={`ir-dot ${to > 0.9 ? "bad" : "to"}`} style={{ left: at(to) }} />
              </span>
              <span className="ir-value">{pct(from)} → <b>{pct(to)}</b>{to > 0.9 && <AlertTriangle size={13} aria-label="Still congested" />}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/* ---------- who uses which part of the band ---------- */
function BandChart({ result, colors, before }) {
  const start = result.cells.length ? 3400 : 0; const width = result.total_bandwidth_mhz;
  const at = (mhz) => `${(100 * (mhz - start)) / width}%`;
  const jam = result.jammer;
  const top = Math.max(...result.cells.flatMap((cell) => [cell.capacity_mbps, cell.reuse1_capacity_mbps]));
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((share) => start + share * width);
  return (
    <div className="bc">
      <h4>Who uses which part of the band, and how fast each cell gets</h4>
      <div className="bc-head"><span>Cell</span><span className="bc-axis">{ticks.map((mhz) => <i key={mhz} style={{ left: at(mhz) }}>{Math.round(mhz)}</i>)}</span><span>Speed it can carry</span></div>
      <ul>
        {result.cells.map((cell) => {
          const channel = before ? "Full band" : cell.channel;
          const [from, to] = before ? [start, start + width] : cell.channel_mhz;
          const speed = before ? cell.reuse1_capacity_mbps : cell.capacity_mbps;
          return (
            <li key={cell.id} title={`${cell.id}: ${channel}, ${cell.reuse1_capacity_mbps} → ${cell.capacity_mbps} Mbps with the plan`}>
              <span>{cell.id}</span>
              <span className="bc-band">
                {jam && <em className="bc-jam" style={{ left: at(start + jam.start_mhz), width: `${(100 * (Math.min(jam.end_mhz, width) - jam.start_mhz)) / width}%` }} />}
                <i style={{ left: at(from), width: `${(100 * (to - from)) / width}%`, background: colors[channel] }} />
              </span>
              <span className="bc-speed"><i><b style={{ width: `${(100 * speed) / top}%` }} /></i>{Math.round(speed)} Mbps</span>
            </li>
          );
        })}
      </ul>
      <p className="small muted">Numbers on top are MHz.{jam && <> <span className="bc-jamkey" /> Striped = noise from the faulty equipment.</>}</p>
    </div>
  );
}

export { BandChart, LinkLoads, ScenarioCards, ScenarioOverview };
