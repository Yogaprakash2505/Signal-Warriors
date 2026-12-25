// The four goal models, recalculated in the browser so a change is visible at once.
// Same formulas as experiments/problems.py. goalModels.test.mjs checks them against the Python results.

const sum = (list) => list.reduce((a, b) => a + b, 0);
const pct = (value) => 100 * value;

// Every score is: base + sum of single effects + sum of pair effects. Higher is better.
function makeScore(n, base, single, pair) {
  const score = (bits) => {
    let value = base;
    for (let i = 0; i < n; i += 1) {
      if (!bits[i]) continue;
      value += single[i];
      for (let j = i + 1; j < n; j += 1) if (bits[j]) value += pair[i][j];
    }
    return value;
  };
  // Check every answer: only 512 or 4,096, which a browser does in milliseconds.
  let best = null, top = -Infinity, low = Infinity;
  for (let state = 0; state < 2 ** n; state += 1) {
    const bits = Array.from({ length: n }, (_, q) => (state >> q) & 1);
    const value = score(bits);
    if (value > top + 1e-12) { top = value; best = bits; }
    if (value < low) low = value;
  }
  return { score, best, bestScore: top, gap: (bits) => (top - low > 1e-12 ? (100 * (top - score(bits))) / (top - low) : 0) };
}
const square = (n) => Array.from({ length: n }, () => Array(n).fill(0));

function kpi(scene, strength) {
  const n = scene.slots.length;
  const windows = scene.windows.map((w) => ({ ...w, bad: Object.fromEntries(Object.entries(w.bad).map(([k, v]) => [k, Math.min(1, v * strength)])) }));
  const effect = (slot, k) => slot.effects[k] || 0;
  const single = scene.slots.map((s) => scene.benefit * sum(Object.entries(windows[s.window].bad).map(([k, w]) => effect(s, k) * w)) - s.cost);
  const pair = square(n);
  for (let i = 0; i < n; i += 1) for (let j = i + 1; j < n; j += 1) {
    const a = scene.slots[i], b = scene.slots[j];
    if (a.window === b.window) {
      const shared = sum(Object.entries(windows[a.window].bad).map(([k, w]) => Math.min(effect(a, k), effect(b, k)) * w));
      const clash = scene.conflicts.find(([x, y]) => (x === a.id && y === b.id) || (x === b.id && y === a.id));
      pair[i][j] = -(scene.benefit * scene.overlap * shared + (clash ? clash[2] : 0) + scene.coordination);
    } else if (a.team === b.team) pair[i][j] = -scene.coordination;
  }
  const outcome = (bits) => {
    const detail = windows.map((w, index) => ({
      name: w.name,
      kpis: Object.keys(w.bad).map((k) => {
        const help = sum(scene.slots.map((s, q) => (bits[q] && s.window === index ? effect(s, k) : 0)));
        return { key: k, name: scene.kpi_names[k], weight: w.bad[k], help, repaired: help >= scene.repaired_from };
      }),
    }));
    const all = detail.flatMap((w) => w.kpis);
    return { bad_kpis_repaired: all.filter((k) => k.repaired).length, bad_kpis: all.length, actions: sum(bits), effort: sum(scene.slots.map((s, q) => (bits[q] ? s.cost : 0))), detail };
  };
  const problems = (bits) => scene.slots.flatMap((a, i) => scene.slots.slice(i + 1).flatMap((b, d) => (
    bits[i] && bits[i + 1 + d] && a.window === b.window && scene.conflicts.some(([x, y]) => [x, y].includes(a.id) && [x, y].includes(b.id)) ? [`${a.title} and ${b.title} must not run together in ${windows[a.window].name}.`] : [])));
  return { ...makeScore(n, 0, single, pair), outcome, problems, single };
}

// The fullest cable that these traffic groups can use: the one worth upgrading.
const bottleneck = (scene) => scene.links.reduce((best, l, i) => (l.touched && (best < 0 || l.load / l.capacity > scene.links[best].load / scene.links[best].capacity) ? i : best), -1);
const cable = (scene) => { const l = scene.links[bottleneck(scene)], name = (id) => scene.nodes.find((n) => n.id === id).name; return `${name(l.from)} – ${name(l.to)}`; };

function routing(scene, capacity) {
  const n = scene.groups.length, wide = bottleneck(scene), { total, delta } = scene;
  const links = scene.links.map((l, i) => (i === wide ? { ...l, capacity } : l));
  const load0 = links.map((l) => l.load);
  const slope = links.map((l) => scene.queue_ms / (1 - scene.congested) / l.capacity);
  const base = -(sum(links.map((l, i) => load0[i] * l.base_ms + slope[i] * load0[i] ** 2))) / total;
  const single = delta.map((d) => -sum(links.map((l, i) => d[i] * l.base_ms + 2 * d[i] * slope[i] * load0[i] + d[i] ** 2 * slope[i])) / total);
  const pair = square(n);
  for (let a = 0; a < n; a += 1) for (let b = a + 1; b < n; b += 1) pair[a][b] = (-2 * sum(links.map((_, i) => delta[a][i] * slope[i] * delta[b][i]))) / total;
  const outcome = (bits) => {
    const load = links.map((_, i) => load0[i] + sum(delta.map((d, q) => (bits[q] ? d[i] : 0))));
    const use = load.map((v, i) => v / links[i].capacity);
    const delay = links.map((l, i) => { const safe = Math.min(use[i], 0.95); return l.base_ms + scene.queue_ms * (safe / (1 - safe) + 400 * Math.max(use[i] - 0.95, 0)); });
    return { congested_links: use.filter((u) => u > scene.congested).length, busiest_link_pct: pct(Math.max(...use)), average_link_pct: pct(sum(use) / use.length),
      average_delay_ms: sum(load.map((v, i) => v * delay[i])) / total, groups_moved: sum(bits), use, load };
  };
  const name = (id) => scene.nodes.find((node) => node.id === id).name;
  const problems = (bits) => outcome(bits).use.flatMap((u, i) => (links[i].touched && u > 1 ? [`${name(links[i].from)} – ${name(links[i].to)} is ${Math.round(pct(u))}% full.`] : []));
  return { ...makeScore(n, base, single, pair), outcome, problems, single };
}

function placement(scene, allowed) {
  const n = scene.spots.length, { demand } = scene;
  const covers = scene.covers.map((list) => new Set(list));
  const gain = covers.map((set) => sum([...set].map((p) => demand[p])));
  const penalty = 1.1 * Math.max(...gain);
  const single = gain.map((g) => g - penalty * (1 - 2 * allowed));
  const pair = square(n);
  for (let i = 0; i < n; i += 1) for (let j = i + 1; j < n; j += 1) pair[i][j] = -(sum([...covers[i]].filter((p) => covers[j].has(p)).map((p) => demand[p])) + 2 * penalty);
  const before = sum(scene.before.map((p) => demand[p]));
  const outcome = (bits) => {
    const covered = demand.map((_, p) => covers.some((set, q) => bits[q] && set.has(p)));
    const value = sum(demand.filter((_, p) => covered[p]));
    const hot = scene.districts.filter((d) => {
      const near = scene.points.flatMap(([x, y], p) => (Math.hypot(x - d.x, y - d.y) <= d.spread ? [p] : []));
      return sum(near.filter((p) => !covered[p]).map((p) => demand[p])) > 0.5 * sum(near.map((p) => demand[p]));
    });
    return { coverage_before_failure_pct: pct(before), coverage_with_plan_pct: pct(value), coverage_restored: value >= before - 1e-9, cells_used: sum(bits), uncovered_hotspots: hot.length, covered };
  };
  const problems = (bits) => (sum(bits) === allowed ? [] : [`${sum(bits)} ${sum(bits) === 1 ? "cell is" : "cells are"} on, but the rule is exactly ${allowed}.`]);
  return { ...makeScore(n, -penalty * allowed * allowed, single, pair), outcome, problems, single: gain };
}

function spectrum(scene, neighbourDb) {
  const n = scene.active.length, count = scene.cells.length, change = 10 ** (neighbourDb / 10);
  const loud = scene.cells.map((c) => (c.kind === "macro" && !c.home ? change : 1));
  const power = scene.power.map((row) => row.map((v, j) => v * loud[j]));
  const demandAll = sum(scene.cells.map((c) => c.demand));
  const plan = (bits) => { const channel = Array(count).fill(0); scene.active.forEach((cell, q) => { if (bits[q]) channel[cell] = 1 + scene.own[cell]; }); return channel; };
  const evaluate = (channel) => {
    const width = channel.map((c) => scene.widths[c]);
    const sinr = channel.map((c, i) => {
      let noise = scene.noise_density * width[i];
      for (let j = 0; j < count; j += 1) if (j !== i) noise += (power[i][j] * scene.overlap[c][channel[j]]) / width[j];
      return power[i][i] / noise;
    });
    const capacity = sinr.map((s, i) => width[i] * Math.min(Math.log2(1 + s) * scene.implementation, scene.efficiency_cap));
    return { sinr, capacity, fairness: sum(capacity.map((c, i) => (scene.cells[i].demand / demandAll) * Math.log(Math.max(c, 1e-6)))) };
  };
  const value = (...on) => evaluate(plan(Array.from({ length: n }, (_, q) => (on.includes(q) ? 1 : 0)))).fairness;
  const zero = value(), single = Array.from({ length: n }, (_, q) => value(q) - zero), pair = square(n);
  for (let i = 0; i < n; i += 1) for (let j = i + 1; j < n; j += 1) pair[i][j] = value(i, j) - zero - single[i] - single[j];
  const outcome = (bits) => {
    const channel = plan(bits), { sinr, capacity, fairness } = evaluate(channel);
    return { fairness_score: fairness, total_capacity_mbps: sum(capacity), weakest_cell_mbps: Math.min(...capacity), average_sinr_db: sum(sinr.map((s) => 10 * Math.log10(s))) / count,
      demand_served_pct: pct(sum(capacity.map((c, i) => Math.min(c, scene.cells[i].demand))) / demandAll), cells_on_sub_bands: sum(bits), channel, capacity };
  };
  return { ...makeScore(n, zero, single, pair), outcome, problems: () => [], single };
}

const MODELS = { kpi, routing, placement, spectrum };
// The one condition a person can edit per goal, and its recorded value.
const EDITS = {
  kpi: { label: () => "How bad are the KPIs?", min: 0.2, max: 1.6, step: 0.1, recorded: () => 1, show: (v) => `${Math.round(v * 100)}% of the measured problem` },
  routing: { label: (s) => `Capacity of the cable ${cable(s)}`, min: 500, max: 5000, step: 100, recorded: (s) => s.links[bottleneck(s)].capacity, show: (v) => `${v.toLocaleString("en-US")} Mbps` },
  placement: { label: () => "Emergency cells allowed", min: 1, max: 5, step: 1, recorded: (s) => s.allowed, show: (v) => `exactly ${v}` },
  spectrum: { label: () => "Power of the neighbour sites", min: -12, max: 12, step: 1, recorded: () => 0, show: (v) => (v === 0 ? "normal power" : `${v > 0 ? "+" : "−"}${Math.abs(v)} dB`) },
};
const buildModel = (scene, edit) => MODELS[scene.goal](scene, edit ?? EDITS[scene.goal].recorded(scene));

export { buildModel, EDITS };
