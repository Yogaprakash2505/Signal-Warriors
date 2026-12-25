import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, MapPin, Network, Radio, RefreshCw, Share2 } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";
import { isBad } from "../kpi.js";
import { QuantumPanel, ScenarioPicker } from "./QuantumPanel.jsx";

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

async function getJson(path) {
  const response = await fetch(path);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return body;
}

function useNetworkData(path) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const [reloadKey, setReloadKey] = useState(0);
  useEffect(() => {
    let active = true;
    setState((current) => ({ ...current, loading: true, error: "" }));
    getJson(path)
      .then((data) => { if (active) setState({ data, loading: false, error: "" }); })
      .catch((cause) => { if (active) setState({ data: null, loading: false, error: cause.message }); });
    return () => { active = false; };
  }, [path, reloadKey]);
  return { ...state, reload: () => setReloadKey((key) => key + 1) };
}

const pct = (value, digits = 0) => (Number.isFinite(value) ? `${(value * 100).toFixed(digits)}%` : "—");
const num = (value, digits = 0) => (Number.isFinite(value) ? value.toFixed(digits) : "—");

function utilisationColor(value) {
  if (value > 0.9) return "#d9543f";
  if (value > 0.7) return "#e0963f";
  if (value > 0.001) return "#2f9e7f";
  return "#b8c4d0";
}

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
function RoutingMap({ result, showBaseline }) {
  const nodes = Object.fromEntries(result.nodes.map((node) => [node.id, node]));
  const width = 500; const height = 420;
  const x = (value) => 20 + (value / 100) * (width - 40);
  const y = (value) => (value / 100) * height;
  return (
    <svg className="planning-map" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Links between the 8 locations and the core, coloured by utilisation">
      <rect width={width} height={height} className="planning-map-bg" />
      {result.links.map((link) => {
        const a = nodes[link.source]; const b = nodes[link.target];
        const utilisation = showBaseline ? link.baseline_utilisation : link.utilisation;
        return (
          <line key={`${link.source}-${link.target}`} x1={x(a.x)} y1={y(a.y)} x2={x(b.x)} y2={y(b.y)}
            stroke={utilisationColor(utilisation)} strokeWidth={1.5 + link.capacity_mbps / 500}
            strokeDasharray={link.type === "subsea" ? "7 4" : undefined} opacity={utilisation > 0.001 ? 0.95 : 0.45}>
            <title>{`${a.name} – ${b.name}: ${link.distance_km.toLocaleString()} km, ${link.base_latency_ms} ms, ${link.capacity_mbps} Mbps`}</title>
          </line>
        );
      })}
      {result.links.map((link) => {
        const a = nodes[link.source]; const b = nodes[link.target];
        return (
          <text key={`${link.source}-${link.target}`} x={(x(a.x) + x(b.x)) / 2} y={(y(a.y) + y(b.y)) / 2 + 3} className="planning-map-label" textAnchor="middle">
            {pct(showBaseline ? link.baseline_utilisation : link.utilisation)}
          </text>
        );
      })}
      {result.nodes.map((node) => (
        <g key={node.id} transform={`translate(${x(node.x)}, ${y(node.y)})`}>
          {node.kind === "core"
            ? <rect x="-10" y="-10" width="20" height="20" rx="4" className="planning-node-core" />
            : <circle r="9" className={`planning-node-tower ${isBad("Congestion", node.congestion_index) ? "node-congested" : ""}`} />}
          <text y={node.y > 60 || node.kind === "core" ? 24 : -14} className="planning-map-node-label" textAnchor="middle">{node.name}</text>
        </g>
      ))}
    </svg>
  );
}

function RoutingTab({ scenario }) {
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
        <div className="planning-toggle" role="group" aria-label="Routing plan shown on the map">
          <button type="button" className={showBaseline ? "" : "toggle-active"} onClick={() => setShowBaseline(false)}>Optimised</button>
          <button type="button" className={showBaseline ? "toggle-active" : ""} onClick={() => setShowBaseline(true)}>Shortest path only</button>
        </div>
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
          <div className="planning-grid">
            <div>
              <RoutingMap result={data} showBaseline={showBaseline} />
              <div className="planning-legend">
                <span><i style={{ background: "#2f9e7f" }} /> &lt;70%</span>
                <span><i style={{ background: "#e0963f" }} /> 70–90%</span>
                <span><i style={{ background: "#d9543f" }} /> &gt;90%</span>
                <span>Solid = land fiber · dashed = sea cable · thicker = more capacity · picture not to scale</span>
              </div>
            </div>
            <div className="planning-side">
              <h4>Traffic routes to the core</h4>
              <table className="planning-table">
                <thead><tr><th>Location</th><th>Traffic</th><th>Paths</th><th>Delay to core</th></tr></thead>
                <tbody>
                  {data.routes.map((route) => (
                    <tr key={route.tower_id}>
                      <td><strong>{route.name}</strong><small className={isBad("Congestion", route.congestion_index) ? "planning-flag" : ""}>congestion {num(route.congestion_index, 1)} of 3</small></td>
                      <td>{num(route.load_mbps)} Mbps</td>
                      <td>
                        {route.paths.map((item) => (
                          <div key={item.path.join(">")} className="planning-path">
                            {pct(item.share)} · {item.path.slice(1, -1).map((id) => data.nodes.find((node) => node.id === id).name).join(" → ") || "direct"}
                          </div>
                        ))}
                      </td>
                      <td>{num(route.baseline_backhaul_ms, 1)} → <b>{num(route.backhaul_ms, 1)}</b> ms</td>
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

function PlacementMap({ result }) {
  const map = mapScale(result.area_km, 720);
  const maxDemand = Math.max(...result.grid.map((cell) => cell.demand));
  return (
    <svg className="planning-map" viewBox={`0 0 ${map.width} ${map.height}`} role="img" aria-label="Demand heat map of the 8 cities with site coverage">
      <rect width={map.width} height={map.height} className="planning-map-bg" />
      {result.grid.map((cell) => (
        <rect
          key={`${cell.x}-${cell.y}`}
          x={map.x(cell.x - 0.5)} y={map.y(cell.y + 0.5)} width={map.r(1)} height={map.r(1)}
          fill={cell.covered_after ? "#2f9e7f" : "#d9543f"}
          opacity={0.12 + 0.75 * (cell.demand / maxDemand)}
        />
      ))}
      {result.cities.map((city) => (
        <g key={city.id}>
          <rect x={map.x(city.x)} y={map.y(city.y + city.size)} width={map.r(city.size)} height={map.r(city.size)} className="planning-tile" />
          <text x={map.x(city.x) + 6} y={map.y(city.y + city.size) + 14} className="planning-map-node-label">{city.name} {pct(city.coverage_after)}</text>
        </g>
      ))}
      <defs>
        {result.cities.map((city) => (
          <clipPath key={city.id} id={`tile-${city.id}`}>
            <rect x={map.x(city.x)} y={map.y(city.y + city.size)} width={map.r(city.size)} height={map.r(city.size)} />
          </clipPath>
        ))}
      </defs>
      {result.sites.map((site) => (
        <circle
          key={`cover-${site.id}`}
          clipPath={`url(#tile-${result.cities.find((c) => site.x >= c.x && site.x < c.x + c.size && site.y >= c.y && site.y < c.y + c.size).id})`}
          cx={map.x(site.x)} cy={map.y(site.y)} r={map.r(site.radius_km)}
          className={`planning-cover cover-${site.kind}`}
        />
      ))}
      {result.sites.map((site) => (
        <g key={site.id} transform={`translate(${map.x(site.x)}, ${map.y(site.y)})`}>
          {site.kind === "failed" ? (
            <path d="M-6 -6 L6 6 M6 -6 L-6 6" className="planning-failed-mark" />
          ) : (
            <circle r={site.kind === "existing" ? 6 : 5} className={`planning-site site-${site.kind}`} />
          )}
          {(site.kind === "new_macro" || site.kind === "emergency") && (
            <text y={-9} className="planning-map-node-label" textAnchor="middle">{site.id.replace("new_macro-", "S").replace("emergency-", "COW ")}</text>
          )}
        </g>
      ))}
    </svg>
  );
}

function PlacementTab({ scenario, scenarioFailed, locations }) {
  const [failed, setFailed] = useState([]);
  const [target, setTarget] = useState("auto");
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
              <PlacementMap result={data} />
              <div className="planning-legend">
                <span><i style={{ background: "#2f9e7f" }} /> Covered demand</span>
                <span><i style={{ background: "#d9543f" }} /> Uncovered demand</span>
                <span>Darker = more people · circle = reach of the site, from its measured signal · each square is one city, {data.cities[0].size} km wide</span>
              </div>
            </div>
            <div className="planning-side">
              <h4>Coverage by location</h4>
              <table className="planning-table">
                <thead><tr><th>Location</th><th>Signal now</th><th>Coverage</th></tr></thead>
                <tbody>
                  {data.cities.map((city) => (
                    <tr key={city.id}><td><strong>{city.name}</strong></td><td>{city.signal_dbm == null ? "site down" : `${num(city.signal_dbm, 1)} dBm`}</td>
                      <td>{pct(city.coverage_before)} → <b>{pct(city.coverage_after)}</b></td></tr>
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
              <h4>Still uncovered</h4>
              <ul className="planning-advice">
                {data.uncovered_hotspots.length === 0 && <li>Every district is covered.</li>}
                {data.uncovered_hotspots.slice(0, 5).map((spot) => (
                  <li key={spot.name}><strong>{spot.name}</strong> · {pct(spot.uncovered_share, 1)} of total demand</li>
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

function SpectrumMap({ result }) {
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
          fill={CHANNEL_COLORS[cell.channel]} opacity="0.55" stroke="#fff" strokeWidth="1"
        >
          <title>{`${cell.id}: ${cell.channel}, SINR ${cell.sinr_db} dB`}</title>
        </path>
      ))}
      {result.cells.filter((cell) => cell.kind === "small").map((cell) => (
        <circle key={cell.id} cx={x(cell.x)} cy={y(cell.y)} r="7" fill={CHANNEL_COLORS[cell.channel]} stroke="#fff" strokeWidth="1.5">
          <title>{`${cell.id}: ${cell.channel}, SINR ${cell.sinr_db} dB`}</title>
        </circle>
      ))}
      {result.jammer && (
        <g transform={`translate(${x(result.jammer.x)}, ${y(result.jammer.y)})`}>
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
          <div className="planning-grid">
            <div>
              <SpectrumMap result={data} />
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
      <ScenarioPicker value={scenario} onChange={setScenario} />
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
      {tab === "routing" && <RoutingTab scenario={scenario} />}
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
