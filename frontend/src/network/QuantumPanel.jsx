import { useEffect, useState } from "react";
import { AlertTriangle, Atom, Check, Loader2, Play, X } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";
import { api } from "../api.js";

const pct = (value, digits = 1) => `${(value * 100).toFixed(digits)}%`;

function SolverCard({ run, name, note, random }) {
  if (!run) {
    return (
      <div className="solver-card muted-card">
        <b>{name}</b>
        <p className="small muted">{note}</p>
      </div>
    );
  }
  return (
    <div className={`solver-card ${run.optimal ? "solver-ok" : "solver-miss"}`}>
      <b>{name}</b>
      <span className={run.optimal ? "ok" : "bad"}>{run.optimal ? <><Check size={13} /> Found the exact best</> : <><X size={13} /> {run.gap_pct}% short of the best</>}</span>
      <dl>
        <dt>Chance one run gives the best answer</dt><dd><b>{pct(run.probability_of_best)}</b> <small>(random guess {pct(random, 3)})</small></dd>
        <dt>Circuit</dt><dd>{run.circuit}</dd>
        <dt>Two-qubit gates</dt><dd>{run.two_qubit_gates.toLocaleString()}</dd>
        <dt>Measurements (shots)</dt><dd>{run.shots.toLocaleString()}</dd>
        <dt>Time on this computer</dt><dd>{Math.round(run.runtime_ms).toLocaleString()} ms</dd>
      </dl>
      {run.history?.length > 1 && (
        <div className="history" title="Chance of the best answer after each bias-field iteration">
          <small>Chance of best answer, per iteration:</small>
          <div className="history-bars">
            {run.history.map((value, index) => <i key={index} style={{ height: `${Math.max(3, value * 100)}%` }} title={pct(value)} />)}
          </div>
        </div>
      )}
    </div>
  );
}

function QuantumPlanView({ plan }) {
  const report = plan.report;
  return (
    <div className="quantum-plan">
      <div className="info-box">
        <Atom size={15} />
        <div><b>Question for the quantum computer:</b> {plan.question}<br /><span className="small">{plan.formulation}</span></div>
      </div>
      <h4>Quantum answer</h4>
      <ul className="plain-list">{plan.decisions.map((line) => <li key={line}>{line}</li>)}</ul>
      <h4>Classical vs quantum</h4>
      <div className="table-wrap">
        <table className="table compare-plan">
          <thead><tr><th>Measure</th>{plan.columns.map((column, index) => <th key={column} className={index === plan.columns.length - 1 ? "ref-col" : ""}>{column}</th>)}</tr></thead>
          <tbody>
            {plan.rows.map((row) => (
              <tr key={row.metric}>
                <td><b>{row.metric}</b>{row.hint && <small>{row.hint}</small>}</td>
                {row.values.map((value, index) => (
                  <td key={index} className={`${row.best.includes(index) ? "cell-best" : ""} ${index === row.values.length - 1 ? "ref-col" : ""}`}>{value}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small muted">Green = best of the real plans. The last column is the reference: the true best answer of the quantum's own question, found by checking every possible answer.</p>
      <p className="verdict">{plan.verdict}</p>
      <h4>How well did each quantum method do? <HelpTip topic="quantum-engine" /></h4>
      <p className="small muted">{report.problem} · {report.search_space.toLocaleString()} possible answers · {report.cost_model}</p>
      <div className="solver-cards">
        <SolverCard run={report.bfdcqo} name="BF-DCQO (2024) · used for the answer" random={report.random_guess_probability} />
        <SolverCard run={report.qaoa} name="QAOA (2014) · baseline" random={report.random_guess_probability}
          note="Skipped: tuning QAOA's angles at this size takes too long to simulate." />
      </div>
      <p className="small">{report.verdict}</p>
      <p className="small muted">{report.backend}.</p>
    </div>
  );
}

function QuantumPanel({ path }) {
  const [state, setState] = useState({ status: "idle", data: null, error: "" });
  useEffect(() => setState({ status: "idle", data: null, error: "" }), [path]);
  const run = async () => {
    setState({ status: "running", data: null, error: "" });
    try {
      const data = await api(`${path}${path.includes("?") ? "&" : "?"}quantum=true`);
      setState({ status: "done", data, error: "" });
    } catch (err) {
      setState({ status: "error", data: null, error: err.message });
    }
  };
  const plan = state.data?.quantum;
  return (
    <section className="quantum-section">
      <div className="quantum-head">
        <div>
          <h3><Atom size={16} /> Quantum answer <HelpTip topic="quantum-engine" label="the quantum solver" /></h3>
          <p className="small muted">Solve the same planning question on a simulated quantum computer with BF-DCQO, check it against QAOA and against the exact best answer, and compare it with the classical plan above.</p>
        </div>
        <button type="button" className="primary" disabled={state.status === "running"} onClick={run}>
          {state.status === "running" ? <><Loader2 size={14} className="spin" /> Running (a few seconds)…</> : <><Play size={14} /> {plan ? "Run again" : "Run quantum solver"}</>}
        </button>
      </div>
      {state.status === "error" && <p className="error">{state.error}</p>}
      {state.status === "done" && !plan && (
        <div className="info-box"><AlertTriangle size={15} /><div>{state.data?.quantum_note || "Nothing for the quantum solver to decide in this case."}</div></div>
      )}
      {plan && <QuantumPlanView plan={plan} />}
    </section>
  );
}

function ScenarioPicker({ value, onChange }) {
  const [items, setItems] = useState([]);
  useEffect(() => { api("/api/network/scenarios").then(setItems).catch(() => setItems([])); }, []);
  const current = items.find((item) => item.id === value);
  return (
    <div className="scenario-picker">
      <div className="scenario-buttons" role="radiogroup" aria-label="Scenario">
        <span className="scenario-label">Scenario <HelpTip topic="scenarios" /></span>
        {items.map((item) => (
          <button key={item.id} type="button" role="radio" aria-checked={value === item.id}
            className={value === item.id ? "chosen" : ""} onClick={() => onChange(item.id)}>{item.name}</button>
        ))}
      </div>
      {current && (
        <p className="scenario-story">
          {current.story}
          {current.kpi_file && <> KPI file: <a href="#/data"><code>data/scenarios/{current.kpi_file}</code></a>.</>}
        </p>
      )}
    </div>
  );
}

export { QuantumPanel, ScenarioPicker };
