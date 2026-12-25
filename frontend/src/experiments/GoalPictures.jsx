import { Check, X } from "lucide-react";

// One picture per goal. Each reads the scene (real data) and the outcome of the current switches.

const toggleKeys = (action) => (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); action(); } };

function KpiPicture({ outcome, scene, bits }) {
  return (
    <div className="gd-windows">
      {outcome.detail.map((w, index) => (
        <div key={w.name} className="gd-window">
          <b>{w.name}</b>
          <ul>{w.kpis.map((k) => {
            const share = Math.min(1, k.help / scene.repaired_from);
            return <li key={k.key} className={k.repaired ? "fixed" : ""} title={`Problem size ${k.weight.toFixed(2)}, help ${k.help.toFixed(1)} of ${scene.repaired_from} needed`}>
              <span>{k.repaired ? <Check size={13} aria-hidden="true" /> : <X size={13} aria-hidden="true" />} {k.name}</span><i><b style={{ width: `${100 * share}%` }} /></i></li>;
          })}</ul>
          <small>{scene.slots.filter((s, q) => bits[q] && s.window === index).map((s) => s.title).join(" + ") || "No repair chosen"}</small>
        </div>
      ))}
    </div>
  );
}

const useClass = (u) => (u > 1 ? "over" : u > 0.9 ? "busy" : u > 0.7 ? "warm" : "fine");

function RoutingPicture({ outcome, scene, focus }) {
  const xs = scene.nodes.map((n) => n.x), ys = scene.nodes.map((n) => n.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const at = Object.fromEntries(scene.nodes.map((n) => [n.id, [60 + (480 * (n.x - x0)) / (x1 - x0), 40 + (270 * (n.y - y0)) / (y1 - y0)]]));
  const group = focus == null ? null : scene.groups[focus];
  const on = (path, l) => path.some((node, i) => i && ((path[i - 1] === l.from && node === l.to) || (path[i - 1] === l.to && node === l.from)));
  return (
    <svg viewBox="0 0 600 350" role="img" aria-label={`Network map. Busiest link ${Math.round(outcome.busiest_link_pct)}% full.`}>
      {scene.links.map((l, i) => {
        const [ax, ay] = at[l.from], [bx, by] = at[l.to], u = outcome.use[i], mx = (ax + bx) / 2, my = (ay + by) / 2;
        const path = group ? (on(group.main, l) ? "main" : on(group.second, l) ? "second" : "") : "";
        return <g key={`${l.from}-${l.to}`} className={`gd-link ${useClass(u)} ${path}`}>
          <line x1={ax} y1={ay} x2={bx} y2={by} strokeWidth={2 + 5 * Math.min(1.6, u)} />
          <line className="gd-flow" x1={ax} y1={ay} x2={bx} y2={by} style={{ animationDuration: `${Math.max(0.7, 2.6 - 1.2 * u)}s` }} />
          <rect x={mx - 19} y={my - 10} width={38} height={19} rx={9} /><text x={mx} y={my + 4}>{Math.round(100 * u)}%</text></g>;
      })}
      {scene.nodes.map((n) => { const [x, y] = at[n.id]; return <g key={n.id} className={`gd-node ${scene.groups.some((g) => g.tower === n.id) ? "mine" : ""}`}><circle cx={x} cy={y} r={n.id === "core" ? 11 : 8} /><text x={x} y={y - 14}>{n.name}</text></g>; })}
    </svg>
  );
}

function PlacementPicture({ outcome, scene, bits, onToggle, focus }) {
  const gap = 1, places = scene.cities.map((c, i) => ({ ...c, left: i * (c.size + gap) }));
  const width = places.reduce((w, c) => w + c.size + gap, -gap), top = Math.max(...scene.demand);
  const spot = (x, y) => { const c = places.find((p) => x >= p.x && x < p.x + p.size && y >= p.y && y < p.y + p.size) || places[0]; return [c.left + x - c.x, c.size - (y - c.y)]; };
  return (
    <svg viewBox={`-0.3 -1.1 ${width + 0.6} ${places[0].size + 1.5}`} className={places.length === 1 ? "gd-one" : ""} role="group" aria-label={`City map. ${Math.round(outcome.coverage_with_plan_pct)}% of the people have signal.`}>
      <defs>{places.map((c, i) => <clipPath key={c.name} id={`gd-city-${i}`}><rect x={c.left} y={0} width={c.size} height={c.size} /></clipPath>)}</defs>
      {places.map((c) => <g key={c.name}><rect className="gd-city" x={c.left} y={0} width={c.size} height={c.size} rx={0.2} /><text className="gd-city-t" x={c.left} y={-0.35}>{c.name}, {c.size} km wide</text></g>)}
      {scene.points.map(([x, y], p) => { const [px, py] = spot(x, y), size = 0.16 + 0.3 * Math.sqrt(scene.demand[p] / top); return scene.demand[p] > 0 && <circle key={p} className={outcome.covered[p] ? "gd-has" : "gd-not"} cx={px} cy={py} r={size} />; })}
      {scene.spots.map((s, q) => { const [px, py] = spot(s.x, s.y), city = places.findIndex((c) => px >= c.left && px <= c.left + c.size); return bits[q] ? <circle key={q} className="gd-reach" clipPath={`url(#gd-city-${city})`} cx={px} cy={py} r={s.radius} /> : null; })}
      {scene.failed.map((f, i) => { const [px, py] = spot(f.x, f.y); return <g key={i} className="gd-failed"><path d={`M${px - 0.4} ${py - 0.4}l.8 .8m0 -.8l-.8 .8`} /><text x={px} y={py + 1}>old site, failed</text></g>; })}
      {scene.spots.map((s, q) => { const [px, py] = spot(s.x, s.y); return <g key={q} className={`gd-spot ${bits[q] ? "on" : ""} ${focus === q ? "focus" : ""}`} role="button" tabIndex={0} aria-pressed={Boolean(bits[q])} aria-label={`Emergency cell ${q + 1}`} onClick={() => onToggle(q)} onKeyDown={toggleKeys(() => onToggle(q))}><circle cx={px} cy={py} r={0.52} /><text x={px} y={py + 0.2}>{q + 1}</text></g>; })}
    </svg>
  );
}

const CHANNELS = ["Full band", "Sub-band 1", "Sub-band 2", "Sub-band 3"];
function wedge(cx, cy, radius, azimuth, half = 52) {
  const point = (deg) => { const r = (deg * Math.PI) / 180; return `${cx + radius * Math.sin(r)} ${cy - radius * Math.cos(r)}`; };
  return `M${cx} ${cy}L${point(azimuth - half)}A${radius} ${radius} 0 0 1 ${point(azimuth + half)}Z`;
}
function SpectrumPicture({ outcome, scene, onToggle, focus }) {
  const top = Math.max(...outcome.capacity), y = (v) => scene.area - v;
  return (
    <div className="gd-radio">
      <svg viewBox={`0.1 1.9 ${scene.area - 0.4} ${scene.area - 2.9}`} role="group" aria-label="Radio cells and their channels">
        {scene.cells.map((c, i) => {
          const q = scene.active.indexOf(i), cls = `gd-cell ch${outcome.channel[i]} ${q < 0 ? "fixed" : ""} ${focus === q && q >= 0 ? "focus" : ""}`;
          const act = q < 0 ? {} : { role: "button", tabIndex: 0, "aria-pressed": outcome.channel[i] > 0, "aria-label": `${c.id}: ${CHANNELS[outcome.channel[i]]}`, onClick: () => onToggle(q), onKeyDown: toggleKeys(() => onToggle(q)) };
          return c.kind === "macro" ? <path key={c.id} className={cls} d={wedge(c.x, y(c.y), 1.75, c.azimuth)} {...act}><title>{c.id}: {CHANNELS[outcome.channel[i]]}</title></path> : null;
        })}
        {scene.cells.map((c, i) => {
          const q = scene.active.indexOf(i), cls = `gd-cell small ch${outcome.channel[i]} ${q < 0 ? "fixed" : ""} ${focus === q && q >= 0 ? "focus" : ""}`;
          const act = q < 0 ? {} : { role: "button", tabIndex: 0, "aria-pressed": outcome.channel[i] > 0, "aria-label": `${c.id}: ${CHANNELS[outcome.channel[i]]}`, onClick: () => onToggle(q), onKeyDown: toggleKeys(() => onToggle(q)) };
          return c.kind === "small" ? <circle key={c.id} className={cls} cx={c.x} cy={y(c.y)} r={0.3} {...act}><title>{c.id}: {CHANNELS[outcome.channel[i]]}</title></circle> : null;
        })}
        {[...new Map(scene.cells.filter((c) => c.kind === "macro").map((c) => [`${c.x},${c.y}`, c])).values()].map((c) => <text key={c.id} className="gd-site" x={c.x} y={y(c.y) + 2.2}>{c.id.slice(0, -2)}</text>)}
      </svg>
      <div className="gd-capacity"><b>Speed each cell can carry</b>
        {scene.cells.map((c, i) => <div key={c.id} title={`${Math.round(outcome.capacity[i])} Mbps, ${Math.round(c.demand)} wanted`}><span>{c.id}</span><i><b className={`ch${outcome.channel[i]}`} style={{ width: `${(100 * outcome.capacity[i]) / top}%` }} /></i><small>{Math.round(outcome.capacity[i])}</small></div>)}
      </div>
    </div>
  );
}

const PICTURES = { kpi: KpiPicture, routing: RoutingPicture, placement: PlacementPicture, spectrum: SpectrumPicture };
const KEYS = {
  kpi: [["gd-k-good", "repaired"], ["gd-k-bad", "still bad"]],
  routing: [["gd-k-good", "below 70% full"], ["gd-k-warm", "70 to 90%"], ["gd-k-busy", "90 to 100%"], ["gd-k-bad", "too full"]],
  placement: [["gd-k-good", "people with signal"], ["gd-k-bad", "people without signal"], ["gd-k-spot", "possible cell"]],
  spectrum: CHANNELS.map((name, i) => [`gd-k-ch${i}`, name]),
};

export { KEYS, PICTURES };
