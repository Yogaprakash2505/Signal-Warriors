import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, MapPin, Network, Radio, RefreshCw, Share2 } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";
import { isBad } from "../kpi.js";
import { QuantumPanel } from "./QuantumPanel.jsx";
import { calmMotion, getJson, num, pct, useNetworkData, utilisationColor } from "./planningData.js";
import { BandChart, LinkLoads, ScenarioCards, ScenarioOverview } from "./ScenarioVisuals.jsx";
import "./planning.css";

const TABS = [
  { id: "routing", label: "Routing & congestion", icon: Share2 },
  { id: "placement", label: "Tower placement", icon: MapPin },
  { id: "spectrum", label: "Spectrum allocation", icon: Radio },
];

const CHANNEL_COLORS = {
  "Full band": "#6497df",
  "Sub-band 1": "#e0963f",
  "Sub-band 2": "#2f9e7f",
  "Sub-band 3": "#9b7bd2",
  "Sub-band 4": "#d0607a",
};

function mapScale(area, size = 360) {
  const [width, height] = area;
  const scale = size / Math.max(width, height);
  return {
    width: width * scale,
    height: height * scale,
    x: (value) => value * scale,
    y: (value) => (height - value) * scale,
    r: (value) => value * scale,
  };
}

function Stat({ label, before, after, better }) {
  return (
    <div className="planning-stat">
      <span>{label}</span>
      <strong>{before !== "" && before != null && <>{before} <i>→</i> </>}<b className={better ? "stat-better" : ""}>{after}</b></strong>
    </div>
  );
}

function Status({ loading, error, onRetry }) {
  if (error) {
    return (
      <div className="planning-error" role="alert">
        <AlertTriangle size={14} /> {error}
        <button type="button" onClick={onRetry}>Retry</button>
      </div>
    );
  }
  if (loading) return <p className="pipeline-empty">Running the planner…</p>;
  return null;
}

/* ---------------------------------------------------------------- routing */

// Schematic picture: positions are chosen to be readable, not to scale.
// Dots travel along each location's real path in the plan, towards the core.
const RM = { width: 640, height: 470 };
const rmX = (value) => 34 + (value / 100) * (RM.width - 68);
const rmY = (value) => 14 + (value / 100) * (RM.height - 50);

function bend(a, b) {
  const [p, q] = a.id < b.id ? [a, b] : [b, a]; // same curve in both directions
  const dx = rmX(q.x) - rmX(p.x); const dy = rmY(q.y) - rmY(p.y);
  return [(rmX(a.x) + rmX(b.x)) / 2 - dy * 0.1, (rmY(a.y) + rmY(b.y)) / 2 + dx * 0.1];
}
const step = (a, b) => { const [cx, cy] = bend(a, b); return `Q${cx.toFixed(1)},${cy.toFixed(1)} ${rmX(b.x).toFixed(1)},${rmY(b.y).toFixed(1)}`; };
const curve = (nodes) => `M${rmX(nodes[0].x).toFixed(1)},${rmY(nodes[0].y).toFixed(1)} ${nodes.slice(1).map((node, i) => step(nodes[i], node)).join(" ")}`;
const pointAt = (a, b, t = 0.5) => {
  const [cx, cy] = bend(a, b); const mix = (p, c, q) => (1 - t) ** 2 * p + 2 * t * (1 - t) * c + t * t * q;
  return [mix(rmX(a.x), cx, rmX(b.x)), mix(rmY(a.y), cy, rmY(b.y))];
};
// This link crosses Mumbai – core in the middle, so its label sits nearer Kolkata.
const labelAt = (a, b) => ([a.id, b.id].sort().join() === "chennai,kolkata" ? (a.id === "kolkata" ? 0.27 : 0.73) : 0.5);

function RoutingMap({ result, layout, showBaseline, picked, onPick, focus }) {
  const places = [{ ...layout.core, kind: "core" }, ...layout.towers];
  const nodes = Object.fromEntries(places.map((node) => [node.id, node]));
  const live = Object.fromEntries(result.nodes.map((node) => [node.id, node]));
  const routes = result.routes.flatMap((route) => (showBaseline ? [{ path: route.baseline_path, share: 1 }] : route.paths).map((item) => ({ ...item, id: route.tower_id })));
  const shown = picked ? routes.filter((route) => route.id === picked) : routes;
  const used = new Set(shown.flatMap((route) => route.path.slice(1).map((id, i) => [route.path[i], id].sort().join("|"))));
  const still = calmMotion();
  return (
    <svg className="planning-map" viewBox={`0 0 ${RM.width} ${RM.height}`} role="img" aria-label="Links between the locations and the core, coloured by how full they are">
      <rect width={RM.width} height={RM.height} className="planning-map-bg" />
      {result.links.map((link) => {
        const a = nodes[link.source]; const b = nodes[link.target];
        const utilisation = showBaseline ? link.baseline_utilisation : link.utilisation;
        const faded = picked && !used.has([a.id, b.id].sort().join("|"));
        return (
          <path key={`${a.id}-${b.id}`} d={curve([a, b])} className="rm-link" stroke={utilisationColor(utilisation)} strokeWidth={2 + link.capacity_mbps / 350}
            strokeDasharray={link.type === "subsea" ? "9 6" : undefined} opacity={faded ? 0.15 : utilisation > 0.001 ? 0.9 : 0.45}>
            <title>{`${a.name} – ${b.name}: ${pct(utilisation)} full, ${link.distance_km.toLocaleString()} km, ${link.base_latency_ms} ms, ${link.capacity_mbps} Mbps`}</title>
          </path>
        );
      })}
      {result.cut_links.map(([from, to]) => {
        const [mx, my] = pointAt(nodes[from], nodes[to]);
        return <g key={from + to}><path d={curve([nodes[from], nodes[to]])} className="rm-cut" /><path d={`M${mx - 8},${my - 8} l16,16 m0,-16 l-16,16`} className="rm-x" /><text x={mx} y={my + 25} textAnchor="middle" className="planning-map-node-label">cable cut</text></g>;
      })}
      {!still && shown.map((route) => {
        const count = Math.max(1, Math.round(route.share * 4)); const seconds = 1.6 + route.path.length * 1.1;
        return Array.from({ length: count }, (_, i) => (
          <circle key={`${showBaseline}-${route.path.join()}-${i}`} r="3.6" className="rm-dot">
            <animateMotion dur={`${seconds}s`} begin={`${(-i * seconds) / count}s`} repeatCount="indefinite" path={curve(route.path.map((id) => nodes[id]))} />
          </circle>
        ));
      })}
      {result.links.map((link) => {
        const a = nodes[link.source]; const b = nodes[link.target]; const [mx, my] = pointAt(a, b, labelAt(a, b));
        const utilisation = showBaseline ? link.baseline_utilisation : link.utilisation;
        if (utilisation < 0.001 || (picked && !used.has([a.id, b.id].sort().join("|")))) return null;
        return <text key={`${a.id}-${b.id}`} x={mx} y={my + 4} textAnchor="middle" className="planning-map-label">{utilisation > 0.9 ? "! " : ""}{pct(utilisation)}</text>;
      })}
      {places.map((node) => {
        const down = node.kind !== "core" && !live[node.id];
        const busy = live[node.id] && isBad("Congestion", live[node.id].congestion_index);
        const below = node.y > 60 || node.kind === "core";
        if (node.kind === "core") {
          return <g key={node.id} transform={`translate(${rmX(node.x)}, ${rmY(node.y)})`}><rect x="-12" y="-12" width="24" height="24" rx="5" className="planning-node-core" /><text x="18" y="5" className="planning-map-node-label">{node.name}</text></g>;
        }
        return (
          <g key={node.id} transform={`translate(${rmX(node.x)}, ${rmY(node.y)})`} className="rm-node" onClick={() => !down && onPick(picked === node.id ? null : node.id)}>
            {(down || node.id === focus || busy) && <circle r="13" className="rm-event" />}
            {picked === node.id && <circle r="16" className="rm-ring" />}
            <circle r="11" className={down ? "rm-down" : `planning-node-tower ${busy ? "node-congested" : ""}`} />
            {down && <path d="M-5 -5 L5 5 M5 -5 L-5 5" className="planning-failed-mark" />}
            <text y={below ? 28 : -18} textAnchor="middle" className="planning-map-node-label">{node.name}{down ? " · down" : busy ? " · busy" : ""}</text>
          </g>
        );
      })}
    </svg>
  );
}

function BeforeAfter({ before, onChange, labels }) {
  return (
    <div className="planning-toggle" role="group" aria-label="What the pictures show">
      <button type="button" aria-pressed={before} className={before ? "toggle-active" : ""} onClick={() => onChange(true)}>{labels[0]}</button>
      <button type="button" aria-pressed={!before} className={before ? "" : "toggle-active"} onClick={() => onChange(false)}>{labels[1]}</button>
    </div>
  );
}

function RoutingTab({ scenario, focus }) {
  const [picked, setPicked] = useState(null);
  useEffect(() => setPicked(null), [scenario]);
  const { data: layout } = useNetworkData(`/api/network/topology?scenario=${scenario}`);
  const [scale, setScale] = useState(1);
  const [showBaseline, setShowBaseline] = useState(false);
  const path = `/api/network/routing?traffic_scale=${scale}&scenario=${scenario}`;
  const { data, loading, error, reload } = useNetworkData(path);
  return (
    <div className="planning-tab">
      <div className="planning-controls">
        <label>
          Traffic level
          <select value={scale} onChange={(event) => setScale(Number(event.target.value))}>
            <option value={1}>Current (last 2 h of KPI data)</option>
            <option value={1.3}>Busy hour ×1.3</option>
            <option value={1.6}>Peak ×1.6</option>
            <option value={2}>Event surge ×2</option>
          </select>
        </label>
        <BeforeAfter before={showBaseline} onChange={setShowBaseline} labels={["Before: shortest path", "After: with the plan"]} />
        <button type="button" className="icon-button" onClick={reload} title="Re-run routing"><RefreshCw size={15} /></button>
      </div>
      <Status loading={loading && !data} error={error} onRetry={reload} />
      {data && (
        <>
          <div className="planning-summary">{data.summary}</div>
          <div className="planning-stats">
            <Stat label="Busiest link" before={pct(data.baseline_max_utilisation)} after={pct(data.max_utilisation)} better={data.max_utilisation < data.baseline_max_utilisation} />
            <Stat label="Congested links (>90%)" before={data.baseline_congested_links} after={data.congested_links} better={data.congested_links < data.baseline_congested_links} />
            <Stat label="Avg. delay to core" before={`${num(data.baseline_avg_backhaul_ms, 1)} ms`} after={`${num(data.avg_backhaul_ms, 1)} ms`} better={data.avg_backhaul_ms < data.baseline_avg_backhaul_ms} />
          </div>
          <div className="planning-grid planning-grid-wide">
            <div>
              {layout && layout.scenario === data.scenario && <RoutingMap result={data} layout={layout} showBaseline={showBaseline} picked={picked} onPick={setPicked} focus={data.scenario === "current" ? null : focus} />}
              <div className="planning-legend">
                <span><i style={{ background: "#2f9e7f" }} /> &lt;70%</span>
                <span><i style={{ background: "#e0963f" }} /> 70–90%</span>
                <span><i style={{ background: "#d9543f" }} /> &gt;90%</span>
                <span>Dots = traffic moving to the core · click a location to follow only its traffic</span>
                <span>Solid = land fiber · dashed = sea cable · thicker = more capacity · picture not to scale</span>
              </div>
              <LinkLoads result={data} />
            </div>
            <div className="planning-side">
              <h4>Traffic routes to the core</h4>
              <table className="planning-table">
                <thead><tr><th>Location</th><th>Traffic</th><th>Paths</th><th>Delay to core</th></tr></thead>
                <tbody>
                  {data.routes.map((route) => (
                    <tr key={route.tower_id} className={`route-row ${picked === route.tower_id ? "row-picked" : ""}`} onClick={() => setPicked(picked === route.tower_id ? null : route.tower_id)}>
                      <td><button type="button" className="link-button" aria-pressed={picked === route.tower_id} title={`Follow the traffic of ${route.name} on the map`}>{route.name}</button><small className={isBad("Congestion", route.congestion_index) ? "planning-flag" : ""}>congestion {num(route.congestion_index, 1)} of 3</small></td>
                      <td className="route-delay">{num(route.load_mbps)} Mbps</td>
                      <td>
                        {route.paths.map((item) => (
                          <div key={item.path.join(">")} className="planning-path">
                            {pct(item.share)} · {item.path.slice(1, -1).map((id) => data.nodes.find((node) => node.id === id).name).join(" → ") || "direct"}
                          </div>
                        ))}
                      </td>
                      <td className="route-delay">{num(route.baseline_backhaul_ms, 1)} → <b>{num(route.backhaul_ms, 1)}</b> ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h4>Congestion control advice</h4>
              <ul className="planning-advice">
                {data.recommendations.length === 0 && <li>No action needed at this traffic level.</li>}
                {data.recommendations.map((item, index) => (
                  <li key={`${item.kind}-${index}`}>
                    <span className={`advice-kind advice-${item.priority}`}>{item.kind}</span>
                    {item.text}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </>
      )}
      {data && <QuantumPanel path={path} />}
    </div>
  );
}

/* -------------------------------------------------------------- placement */

function PlacementMap({ result, before }) {
  const crowd = result.population_centres.find((centre) => centre.name.endsWith("stadium"));
  const map = mapScale(result.area_km, 720);
  const isNew = (site) => site.kind === "new_macro" || site.kind === "emergency";
  const sites = result.sites.filter((site) => !before || !isNew(site));
  const maxDemand = Math.max(...result.grid.map((cell) => cell.demand));
  return (
    <svg className="planning-map" viewBox={`0 0 ${map.width} ${map.height}`} role="img" aria-label="Demand heat map of the 8 cities with site coverage">
      <rect width={map.width} height={map.height} className="planning-map-bg" />
      {result.grid.map((cell) => (
        <rect
          key={`${cell.x}-${cell.y}`}
          x={map.x(cell.x - 0.5)} y={map.y(cell.y + 0.5)} width={map.r(1)} height={map.r(1)}
          className="pm-cell"
          fill={(before ? cell.covered_before : cell.covered_after) ? "#2f9e7f" : "#d9543f"}
          opacity={0.12 + 0.75 * (cell.demand / maxDemand)}
        />
      ))}
      {result.cities.map((city) => (
        <g key={city.id}>
          <rect x={map.x(city.x)} y={map.y(city.y + city.size)} width={map.r(city.size)} height={map.r(city.size)} className="planning-tile" />
          <text x={map.x(city.x) + 6} y={map.y(city.y + city.size) + 14} className="planning-map-node-label">{city.name} {pct(before ? city.coverage_before : city.coverage_after)}</text>
        </g>
      ))}
      <defs>
        {result.cities.map((city) => (
          <clipPath key={city.id} id={`tile-${city.id}`}>
            <rect x={map.x(city.x)} y={map.y(city.y + city.size)} width={map.r(city.size)} height={map.r(city.size)} />
          </clipPath>
        ))}
      </defs>
      {result.scenario === "flood" && result.cities.filter((city) => result.failed_towers.includes(city.id)).map((city) => (
        <g key={`water-${city.id}`} clipPath={`url(#tile-${city.id})`} aria-hidden="true">
          <path className="pm-water" d={`M${map.x(city.x) - 60},${map.y(city.y + city.size * 0.42)} ${"q15,-10 30,0 t30,0 ".repeat(6)} V${map.y(city.y)} H${map.x(city.x) - 60} Z`} />
        </g>
      ))}
      {crowd && (
        <g transform={`translate(${map.x(crowd.x)}, ${map.y(crowd.y)})`}>
          <circle r="11" className="rm-event" /><ellipse rx="10" ry="6" className="sc-stadium" />
          <text x="0" y="19" textAnchor="middle" className="planning-map-node-label">Stadium</text>
        </g>
      )}
      {sites.map((site) => (
        <circle
          key={`cover-${site.id}`}
          clipPath={`url(#tile-${result.cities.find((c) => site.x >= c.x && site.x < c.x + c.size && site.y >= c.y && site.y < c.y + c.size).id})`}
          cx={map.x(site.x)} cy={map.y(site.y)} r={map.r(site.radius_km)}
          className={`planning-cover cover-${site.kind}`}
        />
      ))}
      {sites.map((site) => (
        <g key={site.id} transform={`translate(${map.x(site.x)}, ${map.y(site.y)})`}>
          {site.kind === "failed" ? (
            <path d="M-6 -6 L6 6 M6 -6 L-6 6" className="planning-failed-mark" />
          ) : (
            <g className={isNew(site) ? "pm-new" : undefined} style={isNew(site) ? { animationDelay: `${Number(site.id.split("-").pop()) * 0.15}s` } : undefined}>
              <circle r={isNew(site) ? 8 : 6} className={`planning-site site-${site.kind}`}><title>{site.name}</title></circle>
              {isNew(site) && <text y={map.y(site.y) % map.r(result.cities[0].size) < 40 ? 20 : -12} className="planning-map-node-label" textAnchor="middle">{site.id.replace("new_macro-", "Site ").replace("emergency-", "COW ")}</text>}
            </g>
          )}
        </g>
      ))}
    </svg>
  );
}

function PlacementTab({ scenario, scenarioFailed, locations }) {
  const [failed, setFailed] = useState([]);
  const [target, setTarget] = useState("auto");
  const [before, setBefore] = useState(false);
  const [maxSites, setMaxSites] = useState(6);
  const params = new URLSearchParams({ max_new_sites: String(maxSites), scenario });
  if (failed.length) params.set("failed", failed.join(","));
  if (target !== "auto") params.set("target_coverage", target);
  const path = `/api/network/placement?${params.toString()}`;
  const { data, loading, error, reload } = useNetworkData(path);

  function toggle(towerId) {
    setFailed((current) => (
      current.includes(towerId) ? current.filter((item) => item !== towerId) : [...current, towerId]
    ));
  }

  return (
    <div className="planning-tab">
      <div className="planning-controls">
        <fieldset className="planning-failures">
          <legend>Disaster mode · failed sites</legend>
          {locations.map(({ id: towerId, name }) => (
            <label key={towerId}>
              <input type="checkbox" checked={failed.includes(towerId) || scenarioFailed.includes(towerId)}
                disabled={scenarioFailed.includes(towerId)} onChange={() => toggle(towerId)} />
              {name}
            </label>
          ))}
        </fieldset>
        <label>
          Coverage target
          <select value={target} onChange={(event) => setTarget(event.target.value)}>
            <option value="auto">{failed.length || scenarioFailed.length ? "Restore pre-failure level" : "80% (default)"}</option>
            <option value="0.85">85%</option>
            <option value="0.9">90%</option>
            <option value="0.95">95%</option>
            <option value="0.99">99%</option>
          </select>
        </label>
        <label>
          Max new sites
          <select value={maxSites} onChange={(event) => setMaxSites(Number(event.target.value))}>
            {[2, 4, 6, 8, 10, 12, 16].map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <BeforeAfter before={before} onChange={setBefore} labels={["Before", "After: with the plan"]} />
      </div>
      <Status loading={loading && !data} error={error} onRetry={reload} />
      {data && (
        <>
          <div className={`planning-summary ${data.target_met ? "" : "planning-summary-warning"}`}>{data.summary}</div>
          <div className="planning-stats">
            <Stat label="All 8 sites working" before="" after={pct(data.baseline_coverage)} />
            <Stat label={data.mode === "disaster" ? "After failure → recovered" : "Today → planned"} before={pct(data.coverage_before)} after={pct(data.coverage_after)} better={data.coverage_after > data.coverage_before} />
            <Stat label={data.mode === "disaster" ? "Emergency cells (COW)" : "New macro sites"} before="" after={`${data.new_sites.length} · ${num(data.radius_km, 1)} km radius`} />
          </div>
          <div className="planning-grid planning-grid-wide">
            <div>
              <PlacementMap key={`${path}-${before}`} result={data} before={before} />
              <div className="planning-legend">
                <span><i style={{ background: "#2f9e7f" }} /> Covered demand</span>
                <span><i style={{ background: "#d9543f" }} /> Uncovered demand</span>
                <span>Darker = more people · circle = reach of the site, from its measured signal · each square is one city, {data.cities[0].size} km wide</span>
              </div>
              <h4 className="pm-left-title">Still uncovered</h4>
              <ul className="planning-advice">
                {data.uncovered_hotspots.length === 0 && <li>Every district is covered.</li>}
                {data.uncovered_hotspots.slice(0, 5).map((spot) => (
                  <li key={spot.name}><strong>{spot.name}</strong> · {pct(spot.uncovered_share, 1)} of total demand</li>
                ))}
              </ul>
            </div>
            <div className="planning-side">
              <h4>Coverage by location</h4>
              <p className="small muted" style={{ margin: 0 }}>Green = covered before. Blue = added by the plan.</p>
              <table className="planning-table">
                <thead><tr><th>Location</th><th>Signal now</th><th>Coverage</th></tr></thead>
                <tbody>
                  {data.cities.map((city) => (
                    <tr key={city.id}><td><strong>{city.name}</strong></td><td>{city.signal_dbm == null ? "site down" : `${num(city.signal_dbm, 1)} dBm`}</td>
                      <td>{pct(city.coverage_before)} → <b>{pct(city.coverage_after)}</b>
                        <span className="cov-bar" aria-hidden="true"><i style={{ width: pct(city.coverage_before) }} />{city.coverage_after > city.coverage_before && <i className="gain" style={{ left: pct(city.coverage_before), width: pct(city.coverage_after - city.coverage_before) }} />}</span></td></tr>
                  ))}
                </tbody>
              </table>
              <h4>{data.mode === "disaster" ? "Emergency cell deployment" : "Recommended new sites"}</h4>
              <table className="planning-table">
                <thead><tr><th>Site</th><th>Where (from the monitored site)</th><th>Demand added</th></tr></thead>
                <tbody>
                  {data.new_sites.length === 0 && <tr><td colSpan="3">No new sites needed.</td></tr>}
                  {data.new_sites.map((site) => (
                    <tr key={site.id}>
                      <td><strong>{site.id.replace("new_macro-", "Site ").replace("emergency-", "COW ")}</strong></td>
                      <td>{site.name}</td>
                      <td>+{pct(site.covered_share, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
      {data && <QuantumPanel path={path} />}
    </div>
  );
}

/* --------------------------------------------------------------- spectrum */

function sectorPath(cx, cy, radius, azimuth, spread = 50) {
  const point = (angle) => {
    const radians = ((angle - 90) * Math.PI) / 180; // azimuth clockwise from north
    return [cx + radius * Math.cos(radians), cy + radius * Math.sin(radians)];
  };
  const [x1, y1] = point(azimuth - spread);
  const [x2, y2] = point(azimuth + spread);
  return `M${cx},${cy} L${x1},${y1} A${radius},${radius} 0 0 1 ${x2},${y2} Z`;
}

function SpectrumMap({ result, before }) {
  const channelOf = (cell) => (before ? "Full band" : cell.channel);
  const sinrOf = (cell) => (before ? cell.reuse1_sinr_db : cell.sinr_db);
  const view = { x0: 0, y0: 0, width: result.area_km[0], height: result.area_km[1] };
  const scale = 400 / view.width;
  const x = (value) => (value - view.x0) * scale;
  const y = (value) => (view.y0 + view.height - value) * scale;
  return (
    <svg className="planning-map" viewBox={`0 0 ${view.width * scale} ${view.height * scale}`} role="img" aria-label="Cells coloured by assigned channel">
      <rect width={view.width * scale} height={view.height * scale} className="planning-map-bg" />
      {result.cells.filter((cell) => cell.kind === "macro").map((cell) => (
        <path
          key={cell.id}
          d={sectorPath(x(cell.x), y(cell.y), 2.2 * scale, cell.azimuth_deg)}
          fill={CHANNEL_COLORS[channelOf(cell)]} opacity="0.55" stroke="#fff" strokeWidth="1"
        >
          <title>{`${cell.id}: ${channelOf(cell)}, SINR ${sinrOf(cell)} dB`}</title>
        </path>
      ))}
      {result.cells.filter((cell) => cell.kind === "small").map((cell) => (
        <circle key={cell.id} cx={x(cell.x)} cy={y(cell.y)} r="7" fill={CHANNEL_COLORS[channelOf(cell)]} stroke="#fff" strokeWidth="1.5">
          <title>{`${cell.id}: ${channelOf(cell)}, SINR ${sinrOf(cell)} dB`}</title>
        </circle>
      ))}
      {result.jammer && (
        <g transform={`translate(${x(result.jammer.x)}, ${y(result.jammer.y)})`}>
          {[18, 34, 50].map((r, i) => <circle key={r} r={r} className="sm-noise" style={{ animationDelay: `${i * 0.4}s` }} />)}
          <path d="M-6 -6 L6 6 M6 -6 L-6 6" className="planning-failed-mark" />
          <text x="10" y="4" className="planning-map-node-label">Faulty equipment</text>
        </g>
      )}
      {[...new Set(result.cells.filter((cell) => cell.kind === "macro").map((cell) => cell.tower_id))].map((towerId) => {
        const cell = result.cells.find((item) => item.tower_id === towerId);
        return (
          <g key={towerId} transform={`translate(${x(cell.x)}, ${y(cell.y)})`}>
            <circle r="4" className="planning-node-tower" />
            <text y={-8} className="planning-map-node-label" textAnchor="middle">{cell.site_name}</text>
          </g>
        );
      })}
    </svg>
  );
}

function SpectrumTab({ scenario, focus, locations }) {
  const [picked, setPicked] = useState(null);
  useEffect(() => setPicked(null), [scenario]);
  const location = picked || focus;
  const [subbands, setSubbands] = useState("auto");
  const [bandwidth, setBandwidth] = useState(100);
  const [before, setBefore] = useState(false);
  const params = new URLSearchParams({ total_bandwidth_mhz: String(bandwidth), scenario, location });
  if (subbands !== "auto") params.set("subbands", subbands);
  const path = `/api/network/spectrum?${params.toString()}`;
  const { data, loading, error, reload } = useNetworkData(path);
  const optimised = data?.plans[2];
  const reuse1 = data?.plans[0];
  const usedChannels = useMemo(
    () => (data ? [...new Set(data.cells.map((cell) => cell.channel))] : []),
    [data],
  );

  return (
    <div className="planning-tab">
      <div className="planning-controls">
        <label>
          Location
          <select value={location} onChange={(event) => setPicked(event.target.value)}>
            {locations.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <label>
          Spectrum
          <select value={bandwidth} onChange={(event) => setBandwidth(Number(event.target.value))}>
            <option value={100}>100 MHz (n78)</option>
            <option value={60}>60 MHz</option>
            <option value={40}>40 MHz</option>
          </select>
        </label>
        <label>
          Sub-bands
          <select value={subbands} onChange={(event) => setSubbands(event.target.value)}>
            <option value="auto">Best (auto)</option>
            {[1, 2, 3, 4].map((value) => <option key={value} value={value}>{value === 1 ? "1 (reuse-1)" : value}</option>)}
          </select>
        </label>
        <BeforeAfter before={before} onChange={setBefore} labels={["Before: all on the full band", "After: with the plan"]} />
      </div>
      <Status loading={loading && !data} error={error} onRetry={reload} />
      {data && (
        <>
          <div className="planning-summary">{data.summary}</div>
          <p className="small muted">{data.site_working
            ? <>Uses {data.location_name}&apos;s own values: download <b>{num(data.kpis.Download)} Mbps</b>, signal <b>{num(data.kpis.Signal, 1)} dBm</b>, congestion <b>{num(data.kpis.Congestion, 1)} of 3</b>. The two neighbour sites and the small cells are assumed.</>
            : <>The {data.location_name} site is down in this scenario, so the plan covers only the assumed neighbour sites and small cells.</>}</p>
          <div className="planning-stats">
            <Stat label="Worst cell capacity" before={`${num(reuse1.min_cell_capacity_mbps)} Mbps`} after={`${num(optimised.min_cell_capacity_mbps)} Mbps`} better={optimised.min_cell_capacity_mbps > reuse1.min_cell_capacity_mbps} />
            <Stat label="Mean SINR" before={`${num(reuse1.mean_sinr_db, 1)} dB`} after={`${num(optimised.mean_sinr_db, 1)} dB`} better={optimised.mean_sinr_db > reuse1.mean_sinr_db} />
            <Stat label="Total capacity" before={`${num(reuse1.total_capacity_mbps)} Mbps`} after={`${num(optimised.total_capacity_mbps)} Mbps`} better={optimised.total_capacity_mbps > reuse1.total_capacity_mbps} />
          </div>
          <BandChart result={data} colors={CHANNEL_COLORS} before={before} />
          <div className="planning-grid">
            <div>
              <SpectrumMap result={data} before={before} />
              <div className="planning-legend">
                {usedChannels.map((channel) => {
                  const cell = data.cells.find((item) => item.channel === channel);
                  return <span key={channel}><i style={{ background: CHANNEL_COLORS[channel] }} /> {channel} ({num(cell.channel_mhz[0])}–{num(cell.channel_mhz[1])} MHz)</span>;
                })}
                <span>Wedges = macro sectors · dots = small cells</span>
              </div>
            </div>
            <div className="planning-side">
              <h4>Plan comparison</h4>
              <table className="planning-table">
                <thead><tr><th>Plan</th><th>Total</th><th>Worst cell</th><th>Mean SINR</th><th>Demand served</th></tr></thead>
                <tbody>
                  {data.plans.map((plan) => (
                    <tr key={plan.label}>
                      <td><strong>{plan.label}</strong></td>
                      <td>{num(plan.total_capacity_mbps)} Mbps</td>
                      <td>{num(plan.min_cell_capacity_mbps)} Mbps</td>
                      <td>{num(plan.mean_sinr_db, 1)} dB</td>
                      <td>{pct(plan.demand_served, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h4>Cells that change channel</h4>
              <table className="planning-table">
                <thead><tr><th>Cell</th><th>Channel</th><th>SINR (reuse-1 → plan)</th><th>Capacity</th></tr></thead>
                <tbody>
                  {data.cells.filter((cell) => cell.channel !== "Full band").length === 0 && (
                    <tr><td colSpan="4">Every cell keeps the full band.</td></tr>
                  )}
                  {data.cells.filter((cell) => cell.channel !== "Full band").map((cell) => (
                    <tr key={cell.id}>
                      <td><strong>{cell.id}</strong> <small>{cell.kind}</small></td>
                      <td><span className="channel-chip" style={{ background: CHANNEL_COLORS[cell.channel] }}>{cell.channel}</span></td>
                      <td>{num(cell.reuse1_sinr_db, 1)} → <b>{num(cell.sinr_db, 1)}</b> dB</td>
                      <td>{num(cell.reuse1_capacity_mbps)} → <b>{num(cell.capacity_mbps)}</b> Mbps</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h4>Sub-band trade-off</h4>
              <table className="planning-table">
                <thead><tr><th>Sub-bands</th><th>Width</th><th>Full-band cells</th><th>Total</th><th>Worst cell</th></tr></thead>
                <tbody>
                  {data.options.map((option) => (
                    <tr key={option.subbands} className={option.subbands === data.subbands ? "planning-row-chosen" : ""}>
                      <td>{option.subbands}</td>
                      <td>{num(option.subband_width_mhz, 1)} MHz</td>
                      <td>{option.full_band_cells}</td>
                      <td>{num(option.total_capacity_mbps)} Mbps</td>
                      <td>{num(option.min_cell_capacity_mbps)} Mbps</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
      {data && <QuantumPanel path={path} />}
    </div>
  );
}

/* ------------------------------------------------------------------ shell */

function NetworkPlanning() {
  const [tab, setTab] = useState("routing");
  const [scenario, setScenario] = useState("current");
  const [items, setItems] = useState([]);
  const [locations, setLocations] = useState([]);
  useEffect(() => {
    getJson("/api/network/scenarios").then(setItems).catch(() => setItems([]));
    getJson("/api/towers").then(setLocations).catch(() => setLocations([]));
  }, []);
  const current = items.find((item) => item.id === scenario);
  const scenarioFailed = current?.failed_towers || [];
  return (
    <section className="panel planning-section" id="planning">
      <div className="panel-heading">
        <div><div className="eyebrow">Planning tools · use cases 2–4</div><h3>Choose a scenario and a tool <HelpTip topic="network-planning" label={TABS.find((item) => item.id === tab).label} /></h3></div>
        <span className="simulation-badge">Advisory demo plan · classical + simulated quantum · no AI</span>
      </div>
      <ScenarioCards items={items} value={scenario} onChange={setScenario} />
      {current && <ScenarioOverview item={current} locations={locations} tab={tab} onTab={setTab} />}
      <div className="planning-tabs" role="tablist" aria-label="Network planning tools">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? "planning-tab-active" : ""}
            onClick={() => setTab(id)}
          >
            <Icon size={14} /> {label}
          </button>
        ))}
      </div>
      {tab === "routing" && <RoutingTab scenario={scenario} focus={current?.focus} />}
      {tab === "placement" && <PlacementTab scenario={scenario} scenarioFailed={scenarioFailed} locations={locations} />}
      {tab === "spectrum" && <SpectrumTab scenario={scenario} focus={current?.focus || "chennai"} locations={locations} />}
      <div className="planning-footnote">
        <Network size={15} aria-hidden="true" /> <span><b>From your KPI files:</b> each location's download speed (used as its traffic), congestion, signal and data used, averaged over the last 2 hours,
        or a scenario file in data/scenarios. <b>Real:</b> the distances between the cities. <b>Assumed</b> (data/network_topology.json), because the KPI
        files do not have them: the core in Singapore, the links and their capacity, the city districts, neighbour sites and small cells. The quantum answers run on a simulated quantum computer. All results are advisory;
        nothing is applied to the network. They relate to the "Reroute backhaul traffic", "Move to a cleaner sub-band" and "Activate
        standby small cell" actions on the Operations page, but the two pages plan separately.</span>
      </div>
    </section>
  );
}

export { NetworkPlanning };
