import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Loader2, Pause, Play, RotateCcw } from "lucide-react";
import { SectionTitle } from "../help/Help.jsx";
import { api } from "../api.js";
import { buildModel, EDITS } from "./goalModels.js";
import { KEYS, PICTURES } from "./GoalPictures.jsx";

const round = (value, digits = 1) => Number(value.toFixed(digits)).toLocaleString("en-US");
// The words of each goal. "real" is the everyday picture, "score" says what the number means.
const GOAL_TEXT = {
  kpi: {
    name: "KPI optimisation", question: "Which repairs should the engineers make?", real: "Think of three broken machines and a small team. Some repairs help two problems at once, and some do not fit together.",
    on: "Make this repair", off: "Do not make it", score: "help for the bad KPIs, minus the work and the clashes",
    show: (o) => [["Bad KPIs repaired", `${o.bad_kpis_repaired} of ${o.bad_kpis}`], ["Repairs", o.actions], ["Work needed", round(o.effort)]],
    look: "Red bars are bad KPIs. A bar turns green when the chosen repairs help it enough.", try: "Turn on every repair. The score drops, because repairs cost work and overlap.",
  },
  routing: {
    name: "Traffic routing", question: "Which traffic should take another road?", real: "Think of cars on a full road. If some take a second road, everyone moves faster. If all of them do, the second road gets full.",
    on: "Use the second path", off: "Use the main path", score: "less delay for all traffic (it is negative, closer to 0 is better)",
    show: (o) => [["Average delay", `${round(o.average_delay_ms)} ms`], ["Busiest link", `${round(o.busiest_link_pct, 0)}% full`], ["Links above 90%", o.congested_links]],
    look: "Each line is a cable. Its number says how full it is. Point at a switch to see both paths of that traffic.", try: "Make the busiest cable wider with the slider. At some point some traffic should go back to its main path, so the best plan changes.",
  },
  placement: {
    name: "Tower placement", question: "Where should the emergency cells go?", real: "The main tower has failed, for example in a flood. You have only a few mobile towers. Where do they help the most people?",
    on: "Put a cell here", off: "Leave this place empty", score: "people with signal, minus a penalty for a wrong number of cells",
    show: (o) => [["People with signal", `${round(o.coverage_with_plan_pct)}%`], ["Before the failure", `${round(o.coverage_before_failure_pct)}%`], ["Cells used", o.cells_used]],
    look: "Each dot is a place with people; a bigger dot means more people. Green dots have signal. Click a number on the map.", try: "Allow one more cell. See how much extra signal it brings, and decide if it is worth the cost.",
  },
  spectrum: {
    name: "Spectrum allocation", question: "Which radio cells should get their own channel?", real: "Think of people talking in one room. If two loud groups use different corners, everyone hears better, but each group has less space.",
    on: "Use its own sub-band", off: "Use the full band", score: "fair speed for all cells",
    show: (o) => [["Weakest cell", `${round(o.weakest_cell_mbps)} Mbps`], ["Total speed", `${round(o.total_capacity_mbps, 0)} Mbps`], ["Demand served", `${round(o.demand_served_pct)}%`]],
    look: "Each wedge is one antenna. Blue uses the full band; another colour uses only its own third. Click an antenna.", try: "Turn on every cell. The cells disturb each other less, but each one loses two thirds of its band, so the total speed falls.",
  },
};
// The clearest real case of each goal: the best plan is neither "all" nor "nothing".
const EXAMPLES = {
  kpi: { dataset: "tokyo__tokyo", qubits: 9 }, routing: { dataset: "all-locations__5g-network-data", qubits: 9 },
  placement: { dataset: "tokyo__tokyo", qubits: 9 }, spectrum: { dataset: "tokyo__tokyo", qubits: 12 },
};
const bitsOf = (text) => [...text].map(Number);
const same = (a, b) => a.every((v, i) => v === b[i]);

function Demo({ data }) {
  const { reference: ref, scene, runs } = data, text = GOAL_TEXT[ref.goal], edit = EDITS[ref.goal], recorded = edit.recorded(scene), n = ref.qubits;
  const [value, setValue] = useState(recorded);
  const [bits, setBits] = useState(() => Array(n).fill(0));
  const [focus, setFocus] = useState(null);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [follow, setFollow] = useState(true);
  const model = useMemo(() => buildModel(scene, value), [scene, value]);
  const outcome = useMemo(() => model.outcome(bits), [model, bits]);
  const edited = Math.abs(value - recorded) > 1e-9;
  const none = Array(n).fill(0), score = model.score(bits), gap = model.gap(bits), problems = model.problems(bits);
  const broken = ref.goal === "placement" && problems.length > 0; // the wrong number of cells: the plan does not count
  const chosen = bits.reduce((a, b) => a + b, 0);
  const digits = ref.goal === "kpi" || ref.goal === "routing" ? 2 : 4;
  const Picture = PICTURES[ref.goal];
  const bestCount = model.best.reduce((a, b) => a + b, 0);
  const plans = [
    ["Change nothing", none], ["Exact best", model.best],
    ...(edited ? [] : [["AI plan", ref.ai && bitsOf(ref.ai.bits)], ["Aer (simulator)", runs.aer && bitsOf(runs.aer.result.bits)], ["IBM (real chip)", runs.ibm && bitsOf(runs.ibm.result.bits)]]),
  ].filter(([, plan]) => plan);
  // One decision of the best plan, switched on alone: it may help, or help only together with another one.
  const alone = (m) => { const list = bestCount === 0 || edited ? m.single : m.single.map((v, q) => (m.best[q] ? v : -Infinity)); return list.indexOf(Math.max(...list)); };
  const original = useMemo(() => buildModel(scene, recorded), [scene, recorded]);
  const first = alone(original), firstBits = none.map((_, q) => (q === first ? 1 : 0)), change1 = original.score(firstBits) - original.score(none);
  const story = [
    ["The problem", `${text.question} ${text.real}`],
    ["The decisions", `There are ${n} yes-or-no decisions. One decision is one qubit: 1 means “${text.on.toLowerCase()}”, 0 means “${text.off.toLowerCase()}”. That gives ${(2 ** n).toLocaleString("en-US")} possible plans.`],
    ["Turn on one decision", `Only “${ref.variables[first].label}” is on. ${change1 > 0 ? "Alone it already helps." : "Alone it even makes the score worse! It helps only together with another decision."} Decisions change each other’s effect. That is why the problem is hard.`],
    ["The best plan", bestCount === 0 ? "Here the best plan is to change nothing. Every switch makes the score worse. That is a real answer too." : `Now the best ${bestCount} of ${n} decisions are on. No other plan has a higher score. We know this because the browser checked all of them.`],
    ["What the quantum computer does", `It holds all ${(2 ** n).toLocaleString("en-US")} plans at once and makes good plans more likely. Then it is measured many times, and the best measured plan is kept. On the simulator, the best plan came up in ${runs.aer ? (100 * runs.aer.result.success_probability).toFixed(0) : "–"}% of the measurements${runs.ibm ? `, on the real IBM chip in ${(100 * runs.ibm.result.success_probability).toFixed(1)}%` : ""}.`],
    ["Now you", text.try],
  ];
  // Each story step sets the switches, so the picture always fits the words.
  const go = (next) => {
    const target = Math.max(0, Math.min(story.length - 1, next));
    setStep(target);
    if (edited) setValue(recorded);
    if (target <= 1) setBits(none);
    if (target === 2) setBits(firstBits);
    if (target >= 3) setBits(original.best);
    setFocus(target === 2 ? first : null);
  };
  const goRef = useRef(go);
  goRef.current = go;
  useEffect(() => {
    if (!playing) return undefined;
    if (step >= story.length - 1) { setPlaying(false); return undefined; }
    const timer = setTimeout(() => goRef.current(step + 1), 7000);
    return () => clearTimeout(timer);
  }, [playing, step, story.length]);
  const change = (next) => { setPlaying(false); setValue(next); if (follow) { setFocus(null); setBits(buildModel(scene, next).best); } };
  const simple = bestCount === 0 || bestCount === n;
  const toggle = (q) => { setPlaying(false); setFocus(q); setBits((old) => old.map((b, i) => (i === q ? 1 - b : b))); };
  return (
    <div className="gd">
      <div className="gd-story" aria-live="polite">
        <div className="gd-steps" role="group" aria-label="Story steps">{story.map(([title], i) => <button key={title} type="button" className={i === step ? "active" : i < step ? "done" : ""} aria-current={i === step ? "step" : undefined} aria-label={`Step ${i + 1}: ${title}`} onClick={() => { setPlaying(false); go(i); }}>{i + 1}</button>)}</div>
        <div><h3>{story[step][0]}</h3><p>{story[step][1]}</p></div>
        <div className="gd-play">
          <button type="button" className="ghost small-btn" aria-label="Previous step" disabled={step === 0} onClick={() => { setPlaying(false); go(step - 1); }}><ChevronLeft size={16} /></button>
          <button type="button" className="primary small-btn" onClick={() => { if (!playing) go(step === story.length - 1 ? 0 : step); setPlaying(!playing); }}>{playing ? <><Pause size={14} /> Pause</> : <><Play size={14} /> Play story</>}</button>
          <button type="button" className="ghost small-btn" aria-label="Next step" disabled={step === story.length - 1} onClick={() => { setPlaying(false); go(step + 1); }}><ChevronRight size={16} /></button>
        </div>
      </div>
      <div className="gd-main">
        <div className="gd-picture">
          <Picture outcome={outcome} scene={scene} bits={bits} onToggle={toggle} focus={focus} />
          <ul className="xp-legend">{KEYS[ref.goal].map(([cls, label]) => <li key={cls}><i className={cls} /> {label}</li>)}</ul>
          <p className="small muted">{text.look}</p>
        </div>
        <div className="gd-side">
          <div className="gd-score">
            <span>Score of your plan</span><b>{round(score, digits)}</b><small>best possible {round(model.bestScore, digits)}</small>
            <div className="gd-meter" role="img" aria-label={broken ? "This plan breaks the rule" : `${(100 - gap).toFixed(0)} of 100 points towards the best plan`}><i className={broken ? "broken" : gap <= 0.1 ? "top" : ""} style={{ width: broken ? "100%" : `${Math.max(1, 100 - gap)}%` }} /></div>
            <p className={broken ? "bad" : gap <= 0.1 ? "ok" : ""}>{broken ? "This plan breaks the rule." : gap <= 0.1 ? "This is the best plan." : `${gap.toFixed(1)}% below the best plan.`}</p>
            <small>Score means {text.score}.</small>
          </div>
          <dl className="gd-facts">{text.show(outcome).map(([label, shown]) => <div key={label}><dt>{label}</dt><dd>{shown}</dd></div>)}</dl>
          {problems.length > 0 && <p className="xp-note" role="status">{problems.slice(0, 2).join(" ")}</p>}
        </div>
      </div>
      <div className="gd-edit">
        <label><span>Edit: <b>{edit.label(scene)}</b></span><input type="range" min={edit.min} max={edit.max} step={edit.step} value={value} onChange={(e) => change(Number(e.target.value))} aria-valuetext={edit.show(value)} /><output>{edit.show(value)}</output></label>
        <button type="button" className="ghost small-btn" disabled={!edited} onClick={() => change(recorded)}><RotateCcw size={14} /> Recorded value</button>
        <label className="gd-follow"><input type="checkbox" checked={follow} onChange={(e) => { setFollow(e.target.checked); if (e.target.checked) setBits(model.best); }} /> Always show the new best plan</label>
        <p className="small">{edited ? <><b>You changed the data.</b> The score, the picture and the exact best plan are new. AI, Aer and IBM plans are hidden, because they were made for the recorded value.</> : "This is the recorded value from the workbook case. Move the slider and everything is calculated again at once."}</p>
      </div>
      {simple && !edited && <p className="small muted">In this case the best plan is simply “{bestCount ? "all" : "nothing"}”. Click the goal card again to open the clearest example.</p>}
      <div className="gd-plans"><span>Show a plan:</span>{plans.map(([label, plan]) => <button key={label} type="button" className={same(plan, bits) ? "active" : ""} aria-pressed={same(plan, bits)} onClick={() => { setPlaying(false); setFocus(null); setBits([...plan]); }}>{label}</button>)}</div>
      <fieldset className="gd-switches"><legend>{n} decisions = {n} qubits. Your plan: <code>{bits.join("")}</code> ({chosen} on)</legend>
        {ref.variables.map((v, q) => (
          <button key={v.qubit} type="button" role="switch" aria-checked={Boolean(bits[q])} className={`${bits[q] ? "on" : ""} ${focus === q ? "focus" : ""}`} onClick={() => toggle(q)} onMouseEnter={() => setFocus(q)} onMouseLeave={() => setFocus(null)} onFocus={() => setFocus(q)}>
            <i>{bits[q]}</i><span><b>{ref.goal === "placement" ? `${q + 1}. ` : ""}{v.label}</b><small>{bits[q] ? text.on : text.off}</small></span>
          </button>
        ))}
      </fieldset>
      <p className="small muted">All numbers come from the {ref.goal === "kpi" ? "workbook sheet and the project's repair list" : "workbook sheet and the assumed network layout"}. This demo only calculates; it changes nothing on a real network. To run the quantum computer itself, use <b>Run it live</b> below.</p>
    </div>
  );
}

function GoalDemo({ choice, place, sheets, onPick }) {
  const [state, setState] = useState({ data: null, error: "" });
  const { goal, dataset, qubits } = choice;
  useEffect(() => {
    let alive = true;
    setState((old) => ({ data: old.data, error: "" }));
    api(`/api/experiments/case?goal=${goal}&dataset=${dataset}&qubits=${qubits}&shots=1024`)
      .then((data) => alive && setState({ data, error: "" })).catch((err) => alive && setState({ data: null, error: err.message }));
    return () => { alive = false; };
  }, [goal, dataset, qubits]);
  const { data, error } = state;
  const ready = data && data.reference.goal === goal && data.reference.dataset === dataset && data.reference.qubits === qubits;
  return (
    <section className="panel gd-panel" aria-label="Live demo of the chosen goal">
      <SectionTitle eyebrow={`Live demo · ${place}`} title={`${GOAL_TEXT[goal].name}: try it yourself`}>
        <div className="gd-case">
          <select aria-label="Workbook sheet of the demo" value={dataset} onChange={(e) => onPick({ dataset: e.target.value })}>{sheets.map((s) => <option key={s.id} value={s.id}>{Object.keys(s.locations).length > 1 ? "All 8 locations" : s.sheet}</option>)}</select>
          <div className="segmented small-seg" role="group" aria-label="Decisions in the demo">{[9, 12].map((q) => <button key={q} type="button" className={qubits === q ? "active" : ""} aria-pressed={qubits === q} onClick={() => onPick({ qubits: q })}>{q} decisions</button>)}</div>
        </div>
      </SectionTitle>
      {error ? <p className="error" role="alert">{error}</p> : !ready ? <p className="muted" role="status"><Loader2 size={15} className="spin" /> Loading the demo…</p>
        : data.scene ? <Demo key={`${goal}|${dataset}|${qubits}`} data={data} /> : <p className="xp-note">The demo data is missing. Run <code>python -m scripts.run_quantum_benchmarks scenes</code>.</p>}
    </section>
  );
}

export { EXAMPLES, GoalDemo };
