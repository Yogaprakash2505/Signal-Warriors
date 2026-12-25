import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, Atom, Check, Cpu, Download, Loader2, MapPin, Play, Radio, Share2, Smartphone, TrendingUp, X } from "lucide-react";
import { PageHeader, TableScroll } from "../ui.jsx";
import { SectionTitle } from "../help/Help.jsx";
import { api, clock, useApprover } from "../api.js";
import { EXAMPLES, GoalDemo } from "./GoalDemo.jsx";
import { AttackResults, CryptoResults, Forecast, Inventory } from "./Evidence.jsx";
import { CircuitPicture, Distribution, Learning, Matrix } from "./ExperimentVisuals.jsx";
import "./experiments.css";

const GOALS = { kpi: TrendingUp, routing: Share2, placement: MapPin, spectrum: Radio };
const METRICS = {
  bad_kpis_repaired: ["Bad KPIs repaired", ""], average_delay_ms: ["Average delay", " ms"],
  coverage_with_plan_pct: ["Coverage with the plan", "%"], fairness_score: ["Fairness score", ""],
};
const OUTCOMES = {
  bad_kpis_repaired: "Bad KPIs repaired", bad_kpis: "Bad KPIs in total", actions: "Actions", effort: "Effort",
  congested_links: "Congested links (above 90%)", busiest_link_pct: "Busiest link", average_link_pct: "Average link use", load_spread_pct: "Load spread",
  average_delay_ms: "Average delay", groups_moved: "Traffic groups moved", coverage_before_failure_pct: "Coverage before the failure",
  coverage_after_failure_pct: "Coverage after the failure", coverage_with_plan_pct: "Coverage with the plan", coverage_restored: "Old coverage restored",
  cells_used: "Emergency cells", uncovered_hotspots: "Uncovered hotspots", fairness_score: "Fairness score", total_capacity_mbps: "Total capacity",
  weakest_cell_mbps: "Weakest cell", average_sinr_db: "Average SINR", demand_served_pct: "Demand served", cells_on_full_band: "Cells on the full band", cells_on_sub_bands: "Cells on sub-bands",
};
const unitOf = (key) => (key.endsWith("_pct") ? "%" : key.endsWith("_ms") ? " ms" : key.endsWith("_mbps") ? " Mbps" : key.endsWith("_db") ? " dB" : "");
const show = (key, value) => (value === true ? "yes" : value === false ? "no" : value == null ? "—" : `${value}${unitOf(key)}`);
const pct = (value, digits = 1) => (value == null ? "—" : `${(100 * value).toFixed(digits)}%`);
const time = (ms) => (ms == null ? "—" : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms < 10 ? ms.toFixed(1) : Math.round(ms)} ms`);

function useJson(path) {
  const [state, setState] = useState({ data: null, error: "" });
  const load = useCallback(() => {
    if (!path) return;
    api(path).then((data) => setState({ data, error: "" })).catch((err) => setState({ data: null, error: err.message }));
  }, [path]);
  useEffect(load, [load]);
  return { ...state, reload: load };
}

function Source({ children, kind = "recorded" }) {
  return <span className={`xp-source xp-${kind}`}>{children}</span>;
}

function Progress({ label, done, total, note }) {
  return (
    <div className="xp-progress">
      <span>{label}</span><b>{done} <small>of {total}</small></b>
      <div className="xp-bar" role="img" aria-label={`${label}: ${done} of ${total}`}><i style={{ width: `${total ? (100 * done) / total : 0}%` }} /></div>
      <small>{note}</small>
    </div>
  );
}

function GoalCards({ goals, summary, value, onPick }) {
  return (
    <div className="xp-goals">
      {Object.entries(goals).map(([id, goal]) => {
        const Icon = GOALS[id];
        const aer = summary.by_goal[id].aer;
        return (
          <article key={id} className={`xp-goal ${value === id ? "active" : ""}`}>
            <button type="button" className="xp-goal-pick" aria-pressed={value === id} onClick={() => onPick(id)}>
              <Icon size={19} aria-hidden="true" /> <strong>{goal.title}</strong>
              <span>{goal.goal}</span>
              <em>{aer ? <>Aer found the best answer in <b>{aer.best_found} of {aer.cases}</b> runs</> : "No Aer run yet"}</em>
            </button>
            <details>
              <summary>How it works</summary>
              <dl>
                {[["Problem", goal.problem], ["Input", goal.inputs], ["Qubits", goal.variables], ["Rules", goal.constraints], ["Goal score", goal.objective],
                  ["Compared with", goal.baseline], ["Measured", goal.metrics], ["Success means", goal.success], ["Limits", goal.limits]].map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
              </dl>
            </details>
          </article>
        );
      })}
    </div>
  );
}

function Pick({ label, options, value, onChange }) {
  return (
    <div className="xp-pick">
      <span>{label}</span>
      <div className="segmented" role="group" aria-label={label}>
        {options.map(([id, text]) => <button key={id} type="button" className={value === id ? "active" : ""} aria-pressed={value === id} onClick={() => onChange(id)}>{text}</button>)}
      </div>
    </div>
  );
}

function LiveRun({ choice, ibmReady, onDone }) {
  const [backend, setBackend] = useState("aer");
  const [run, setRun] = useState(null);
  const [error, setError] = useState("");
  const approver = useApprover();
  const active = run && ["running", "queued"].includes(run.status);
  const blocked = backend === "ibm" && !ibmReady ? "IBM hardware is not available: there is no IBM key in the API's .env file." : backend === "ibm" && !approver ? "Sign in on the Human approval page first. IBM runs use the team's quantum minutes." : "";
  useEffect(() => { setRun(null); setError(""); }, [choice.goal, choice.dataset, choice.qubits, choice.shots]);
  useEffect(() => {
    if (!active) return undefined;
    const timer = setTimeout(async () => {
      try {
        const next = await api(`/api/experiments/live/${run.id}`);
        setRun(next);
        if (next.status === "completed") onDone(next);
      } catch (err) { setError(err.message); setRun(null); }
    }, run.status === "queued" ? 5000 : 500);
    return () => clearTimeout(timer);
  }, [run, active, onDone]);
  const start = async () => {
    setError("");
    onDone(null);
    try { setRun(await api("/api/experiments/live", { method: "POST", body: { ...choice, backend }, signed: backend === "ibm" })); } catch (err) { setError(err.message); }
  };
  return (
    <div className="xp-live">
      <Pick label="Run on" options={[["aer", "Qiskit Aer"], ["ibm", "IBM hardware"]]} value={backend} onChange={setBackend} />
      <button type="button" className="primary" onClick={start} disabled={Boolean(active || blocked)}>
        {active ? <><Loader2 size={15} className="spin" /> {run.status === "queued" ? "Queued" : "Running"}…</> : <><Play size={15} /> Run it live</>}
      </button>
      {blocked && <p className="xp-note"><AlertTriangle size={14} aria-hidden="true" /> {blocked}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {run && (
        <div className={`xp-status xp-run-${run.status}`} role="status">
          <b>{{ running: "Running", queued: "Queued at IBM", completed: "Completed", failed: "Failed", cancelled: "Cancelled" }[run.status] || run.status}</b>
          <span>{run.error || run.step}{run.job_id && ` · job ${run.job_id}`}</span>
          <code>live {run.id}</code>
          {run.status !== "failed" && <div className="xp-rounds" aria-label={`${run.learning.length} of 8 learning rounds done`}>{Array.from({ length: 8 }, (_, i) => <i key={i} className={i < run.learning.length ? "on" : ""} />)}</div>}
        </div>
      )}
    </div>
  );
}

function Answer({ ok, text }) {
  return ok == null ? "—" : <span className={ok ? "ok" : "bad"}>{ok ? <Check size={14} aria-hidden="true" /> : <X size={14} aria-hidden="true" />} {text}</span>;
}

function Comparison({ data, aer, live, metric }) {
  const { reference: ref, runs } = data;
  const quantum = (run) => run && { ...run.result, ms: (run.timing?.learning_ms || 0) + (run.timing?.execution_ms || 0), queue: run.timing?.queue_ms, wholeJob: Boolean(run.ibm) };
  const columns = [
    ["Qiskit Aer", live ? "live run, no noise" : "recorded, no noise", quantum(aer), "No Aer run yet"],
    ["IBM hardware", runs.ibm ? `recorded, job ${runs.ibm.ibm?.job_id}` : "not run", quantum(runs.ibm), "Pending"],
    ["AI plan", ref.ai ? `${ref.ai.provider} ${ref.ai.model}` : "not asked yet", ref.ai && { ...ref.ai, ms: ref.ai.runtime_ms }, "Pending"],
    ["Simple rule", "greedy, no quantum, no AI", { ...ref.greedy, ms: ref.greedy.runtime_ms }],
    ["Exact answer", `all ${ref.answers.toLocaleString()} answers checked`, { ...ref.exact }],
  ];
  const [name, unit] = METRICS[metric];
  const line = (label, cell, hint) => (
    <tr key={label}><th scope="row">{label}{hint && <small>{hint}</small>}</th>{columns.map(([title, , plan, empty]) => <td key={title}>{plan ? cell(plan, title) : <span className="muted">{empty}</span>}</td>)}</tr>
  );
  return (
    <TableScroll label="Aer, IBM, AI, simple rule and exact answer compared">
      <table className="table xp-compare">
        <thead><tr><th />{columns.map(([title, note]) => <th key={title}>{title}<small>{note}</small></th>)}</tr></thead>
        <tbody>
          {line("Goal score", (p) => <b>{p.objective.toFixed(ref.goal === "kpi" ? 2 : 4)}</b>, "Higher is better")}
          {line("Best possible?", (p) => <Answer ok={p.equals_exact} text={p.equals_exact ? "Yes" : `${p.gap_pct}% short`} />)}
          {line("Rules kept", (p) => <Answer ok={p.feasible} text={p.feasible ? "Yes" : p.violations.slice(0, 2).join("; ")} />, ref.exact.feasible ? "" : "Even the best plan breaks a rule here")}
          {line(name, (p) => `${p.outcome[metric]}${unit}`, "From the full network model")}
          {line("Best answer per shot", (p) => (p.success_probability == null ? "—" : pct(p.success_probability)), `Random guess: ${pct(1 * ref.optimal_answers / ref.answers, 3)}`)}
          {line("Time", (p, title) => (title === "Exact answer" ? "—" : <>{time(p.ms)}{p.wholeJob && <small>for the whole job with many circuits</small>}{p.queue > 0 && <small>+ {time(p.queue)} in the queue</small>}</>))}
        </tbody>
      </table>
    </TableScroll>
  );
}

function Outcome({ data, plan, from }) {
  const before = data.reference.nothing.outcome;
  const keys = Object.keys(plan.outcome).filter((key) => OUTCOMES[key]);
  return (
    <div className="xp-outcome">
      <h4>What it does to the network <Source>{from}</Source></h4>
      <table className="table"><thead><tr><th>Measure</th><th>Change nothing</th><th>With this plan</th></tr></thead>
        <tbody>{keys.map((key) => <tr key={key}><td>{OUTCOMES[key]}</td><td>{show(key, before[key])}</td><td><b>{show(key, plan.outcome[key])}</b></td></tr>)}</tbody></table>
      <h4>Chosen decisions ({plan.decision.length} of {data.reference.qubits})</h4>
      {plan.decision.length ? <ul className="plain-list">{plan.decision.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="small muted">None. The best plan here is to change nothing.</p>}
    </div>
  );
}

function CaseView({ choice, live, sheet, info }) {
  const { data, error } = useJson(`/api/experiments/case?goal=${choice.goal}&dataset=${choice.dataset}&qubits=${choice.qubits}&shots=${choice.shots}`);
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!data || data.reference.goal !== choice.goal || data.reference.dataset !== choice.dataset) return <p className="muted" role="status"><Loader2 size={15} className="spin" /> Loading the result…</p>;
  const liveAer = live?.aer;
  const runs = { ...data.runs, ...(live?.ibm ? { ibm: live.ibm } : {}) };
  const aer = liveAer || runs.aer;
  return (
    <div className="xp-case">
      <div className="xp-id">
        <Source kind={liveAer ? "live" : "recorded"}>{liveAer ? "Live run" : "Recorded result"}</Source>
        <span>{info.title} · {sheet.workbook} · {choice.qubits} qubits · {choice.shots} shots</span>
        {aer && <code>{aer.run_id}</code>}
        {aer && <time>{new Date(aer.started_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</time>}
      </div>
      {!aer ? <div className="info-box"><AlertTriangle size={16} /><div>No Aer result is stored for this case. Press <b>Run it live</b>.</div></div> : <>
        <Comparison data={{ ...data, runs }} aer={aer} live={Boolean(liveAer)} metric={data.key_metric} />
        {sheet.note && <p className="small muted">{sheet.note}</p>}
        <div className="xp-two">
          <Distribution runs={{ aer, ibm: runs.ibm, noise_model: runs.noise_model }} exact={data.reference.exact.bits} distance={data.distribution_distance} />
          <Outcome data={data} plan={aer.result} from={liveAer ? "Aer, live run" : "Aer, recorded"} />
        </div>
        <CircuitPicture reference={data.reference} circuit={aer.circuit} plan={aer.result.bits} />
        <Learning run={aer} />
      </>}
    </div>
  );
}

function Verdict({ summary, forecast }) {
  const { all, by_goal: goals, head_to_head: duel, problems } = summary;
  const aiReady = summary.ai_done === problems;
  return (
    <section className="panel">
      <SectionTitle eyebrow="Evidence" title="When is quantum better than AI?" />
      <TableScroll label="Best answers by goal and method">
        <table className="table">
          <thead><tr><th>Goal</th><th>Qiskit Aer<small>runs with the best answer</small></th><th>IBM hardware<small>runs with the best answer</small></th><th>Random guessing<small>expected, same shots</small></th><th>AI plan<small>problems with the best answer</small></th><th>Simple rule<small>problems with the best answer</small></th></tr></thead>
          <tbody>{Object.entries(goals).map(([id, row]) => (
            <tr key={id}><td><b>{summary.titles[id]}</b></td>{["aer", "ibm", "guess", "ai", "greedy"].map((name) => <td key={name}>{name === "guess" ? <>about {Math.round(row.aer.guess_would_find)} of {row.aer.cases}<small>average {row.aer.guess_gap_pct}% short</small></> : row[name] ? <>{row[name].best_found} of {row[name].cases}<small>average {row[name].average_gap_pct}% short</small></> : <span className="muted">Pending</span>}</td>)}</tr>))}</tbody>
        </table>
      </TableScroll>
      <ul className="xp-findings">
        <li><b>Score:</b> {aiReady ? `on ${problems} equal problems, simulated quantum (1,024 shots) was better than the AI plan ${duel.aer_better_than_ai} times, equal ${duel.equal} times and worse ${duel.ai_better_than_aer} times.` : `the AI has answered ${summary.ai_done} of ${problems} problems so far, so this comparison is not complete.`}</li>
        <li><b>Not a quantum advantage:</b> with 9 or 12 decisions an ordinary computer checks every answer in milliseconds, and the simple rule already finds {all.greedy.best_found} of {all.greedy.cases}. Aer itself is an ordinary computer.</li>
        <li><b>Luck is part of it:</b> with this many shots, pure random guessing would find the best answer in about {pct(all.aer.guess_would_find / all.aer.cases, 0)} of the runs. The better sign is that one Aer shot is right {pct(all.aer.average_success_probability, 0)} of the time, against {pct(all.aer.average_random_success_probability, 2)} for a guess.</li>
        {all.ibm && <li><b>Real hardware:</b> IBM found the best answer in {all.ibm.best_found} of {all.ibm.cases} runs. Pure guessing would find about {Math.round(all.ibm.guess_would_find)}, so the chip helps a little, mostly with 9 qubits. One IBM shot is right {pct(all.ibm.average_success_probability, 1)} of the time, against {pct(all.aer.average_success_probability, 0)} on Aer. Noise in the chip causes this difference.</li>}
        {all.ibm && <li><b>IBM against the AI plan</b> (1,024 shots): better {summary.duels_1024_shots.ibm_ai.better}, equal {summary.duels_1024_shots.ibm_ai.equal}, worse {summary.duels_1024_shots.ibm_ai.worse}. Many shots give quantum many tries, but the AI had only one.</li>}
        <li><b>Easy cases:</b> in {summary.simple_answers} of {problems} problems the best plan is simply “all” or “nothing”.</li>
        {forecast && <li><b>Prediction:</b> quantum is not used to predict KPIs here, so it does not improve the forecast.</li>}
      </ul>
    </section>
  );
}

function ExperimentsPage() {
  const overview = useJson("/api/experiments/overview");
  const matrix = useJson("/api/experiments/matrix");
  const [choice, setChoice] = useState({ goal: "kpi", dataset: "tokyo__tokyo", qubits: 9, shots: 1024 });
  const [live, setLive] = useState(null);
  const [recording, setRecording] = useState(false);
  const pick = (change) => { setLive(null); setChoice((old) => ({ ...old, ...change })); };
  const info = overview.data;
  const sheets = useMemo(() => (info?.inventory || []).filter((s) => s.included), [info]);
  const exportCase = async () => {
    const data = await api(`/api/experiments/case?goal=${choice.goal}&dataset=${choice.dataset}&qubits=${choice.qubits}&shots=${choice.shots}`);
    const url = URL.createObjectURL(new Blob([JSON.stringify({ ...data, live_run: live }, null, 1)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: `${choice.goal}_${choice.dataset}_q${choice.qubits}_s${choice.shots}.json` }).click();
    URL.revokeObjectURL(url);
  };
  if (overview.error) return <div className="page"><PageHeader title="Quantum experiments" /><p className="error" role="alert">{overview.error}</p><button type="button" className="ghost xp-retry" onClick={overview.reload}>Try again</button></div>;
  if (!info) return <div className="page"><PageHeader title="Quantum experiments" /><p className="muted" role="status"><Loader2 size={15} className="spin" /> Loading the results…</p></div>;
  if (!info.ready) return <div className="page"><PageHeader title="Quantum experiments" /><div className="info-box"><AlertTriangle size={16} /><div>{info.message}</div></div></div>;
  const summary = { ...info.summary, titles: Object.fromEntries(Object.entries(info.goals).map(([id, g]) => [id, g.title])) };
  const sheet = sheets.find((s) => s.id === choice.dataset) || sheets[0];
  return (
    <div className={`page xp-page ${recording ? "xp-recording" : ""}`}>
      <PageHeader eyebrow="Measured, not claimed" title="Quantum experiments" labels={["experiments", "advisory"]}>
        Four telecom goals, every workbook sheet, 9 and 12 qubits, and 256, 512 and 1,024 shots. Each answer is compared with an AI plan, a simple rule and the exact best answer.
      </PageHeader>
      <section className="xp-strip" aria-label="Progress of the experiment matrix">
        <Progress label="Qiskit Aer runs" done={summary.aer_done} total={summary.planned_quantum_runs} note="Simulated, no noise" />
        <Progress label="IBM hardware runs" done={summary.ibm_done} total={summary.planned_quantum_runs} note={info.ibm.key_present ? "Real quantum computer" : "Waiting for an IBM key"} />
        <Progress label="AI plans" done={summary.ai_done} total={summary.problems} note="One per problem" />
        <Progress label="Workbook sheets used" done={sheets.length} total={info.inventory.length} note={`${sheets.filter((s) => !s.note).reduce((n, s) => n + s.rows, 0).toLocaleString()} different rows`} />
      </section>
      <GoalCards goals={info.goals} summary={summary} value={choice.goal} onPick={(goal) => pick({ goal, ...EXAMPLES[goal] })} />
      <GoalDemo choice={choice} sheets={sheets} onPick={pick} place={`${Object.keys(sheet.locations).length > 1 ? "all 8 locations" : sheet.sheet}, ${choice.qubits} qubits`} />
      <section className="panel">
        <SectionTitle eyebrow="Demo" title="Run and compare one experiment">
          <button type="button" className="ghost small-btn" aria-pressed={recording} onClick={() => setRecording(!recording)}><Smartphone size={14} /> {recording ? "Leave recording view" : "Recording view"}</button>
          <button type="button" className="ghost small-btn" onClick={exportCase}><Download size={14} /> This case (JSON)</button>
        </SectionTitle>
        <div className="xp-controls">
          <label className="xp-pick"><span>Workbook sheet</span>
            <select value={choice.dataset} onChange={(event) => pick({ dataset: event.target.value })}>{sheets.map((s) => <option key={s.id} value={s.id}>{Object.keys(s.locations).length > 1 ? "All 8 locations" : s.sheet} · {s.rows.toLocaleString()} rows</option>)}</select>
          </label>
          <Pick label="Qubits" options={info.qubits.map((q) => [q, String(q)])} value={choice.qubits} onChange={(qubits) => pick({ qubits })} />
          <Pick label="Shots" options={info.shots.map((s) => [s, s.toLocaleString()])} value={choice.shots} onChange={(shots) => pick({ shots })} />
          <LiveRun choice={choice} ibmReady={info.ibm.key_present} onDone={setLive} />
        </div>
        <CaseView choice={choice} live={live} sheet={sheet} info={info.goals[choice.goal]} />
      </section>
      <section className="panel">
        <SectionTitle eyebrow="All runs" title="Experiment matrix"><a className="ghost small-btn" href="/api/experiments/export"><Download size={14} /> All results (CSV)</a></SectionTitle>
        {matrix.error ? <p className="error" role="alert">{matrix.error}</p> : matrix.data ? <Matrix rows={matrix.data} goals={info.goals} sheets={sheets} choice={choice} onPick={(next) => pick(next)} /> : <p className="muted" role="status">Loading…</p>}
      </section>
      <Verdict summary={summary} forecast={info.forecast} />
      <section className="panel">
        <SectionTitle eyebrow="Hardware" title="IBM quantum computer" />
        {summary.ibm_done === 0 && <div className="info-box"><Cpu size={16} /><div><b>No hardware run has been made.</b> {info.ibm.problem} The {info.ibm.pending} prepared circuits need about {Math.round(info.ibm.estimated_quantum_seconds)} seconds of quantum time, which fits the {info.ibm.window_seconds / 60}-minute window. Nothing on this page is a made-up IBM result.</div></div>}
        {summary.ibm_done > 0 && <>
          <p>{summary.ibm_done} of {summary.planned_quantum_runs} hardware runs are stored. Choose a case above to compare them.</p>
          <TableScroll label="IBM jobs">
            <table className="table"><thead><tr><th>Job</th><th>Chip</th><th>Shots</th><th>Circuits</th><th>Status</th><th>In the queue</th><th>Quantum time</th><th>Sent</th></tr></thead>
              <tbody>{info.jobs.map((j) => <tr key={j.job_id}><td><code>{j.job_id}</code></td><td>{j.backend_name}</td><td>{j.shots.toLocaleString()}</td><td>{j.circuits}</td><td>{j.status}</td><td>{j.queue_seconds ?? "—"} s</td><td>{j.quantum_seconds ?? "—"} s</td><td>{new Date(j.submitted_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</td></tr>)}</tbody></table>
          </TableScroll>
        </>}
        <p className="small muted">IBM measures the same final circuit as Aer. The learning rounds stay on Aer. Real chips are noisy, so their answers spread out more; the page shows that difference and does not correct it.</p>
      </section>
      {info.forecast && <Forecast data={info.forecast} sheets={sheets} dataset={choice.dataset} />}
      {info.pqc && <><CryptoResults data={info.pqc} /><AttackResults data={info.pqc} /></>}
      <Inventory sheets={info.inventory} />
      <section className="panel xp-checklist">
        <SectionTitle eyebrow="Demo video" title="Recording checklist for a phone" />
        <ol>
          <li>Close <code>.env</code> and every window with keys or approver codes. Sign out if you are signed in.</li>
          <li>Press <b>Recording view</b>. It keeps only the experiment on the screen.</li>
          <li>Show the run id, goal, sheet, qubits, shots and backend at the top of the result.</li>
          <li>Press <b>Run it live</b> and film the eight learning rounds and the result.</li>
          <li>For IBM: show the job id. Queue time can be long, so film the start and the result separately.</li>
          <li>Show the comparison table, then say that Aer is a simulator.</li>
        </ol>
        <p className="small muted">No phone video has been recorded by this project. You record it yourself. Last check of the results: {clock(summary.written_at)}.</p>
      </section>
      <p className="small muted"><Atom size={13} aria-hidden="true" /> Python {info.versions.python}, Qiskit {info.versions.qiskit}, Aer {info.versions["qiskit-aer"]}, IBM Runtime {info.versions["qiskit-ibm-runtime"]}.</p>
    </div>
  );
}

export { ExperimentsPage };
