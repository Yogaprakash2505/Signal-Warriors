import { useEffect, useState } from "react";
import { Atom, Check, Cpu, Loader2, Play, X } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";
import { api, clock, num, useApprover, usePolling } from "../api.js";
import { PlanSpace, QiskitResultViz } from "./IncidentVisuals.jsx";

const pct = (value) => (value == null ? "—" : `${(value * 100).toFixed(1)}%`);

function RunRow({ run }) {
  const waiting = run.status === "queued" || run.status === "running";
  return (
    <tr>
      <td><b>{run.target === "ibm" ? "IBM quantum computer" : "Qiskit simulator"}</b><small>{run.backend || "—"} · {clock(run.submitted_at)}</small></td>
      <td>{run.shots.toLocaleString()}</td>
      <td>{run.status === "error" ? <span className="bad"><X size={12} /> {run.message}</span>
        : waiting ? <span className="muted"><Loader2 size={12} className="spin" /> {run.message}</span>
          : run.found_optimum ? <span className="ok"><Check size={12} /> Yes</span> : <span className="bad"><X size={12} /> No</span>}</td>
      <td>{run.status === "done" ? <><b>{pct(run.measured_best_share)}</b><small>noise-free: {pct(run.ideal_best_share)}</small></> : "—"}</td>
      <td>{run.shots_for_99 ?? "—"}</td>
      <td>{run.transpiled_two_qubit ? <>{run.transpiled_two_qubit.toLocaleString()} two-qubit<small>depth {run.transpiled_depth.toLocaleString()}</small></> : "—"}</td>
      <td>{run.runtime_ms != null ? `${num(run.runtime_ms)} ms` : "—"}{run.quantum_seconds != null && <small>{run.quantum_seconds} s on the QPU</small>}</td>
    </tr>
  );
}

function RunDetail({ run }) {
  return (
    <details>
      <summary>Details of the latest finished run ({run.target === "ibm" ? "IBM" : "simulator"}, {run.shots.toLocaleString()} shots)</summary>
      <div className="tech">
        <p>
          <b>Same circuit as our engine?</b>{" "}
          {run.fidelity_with_engine >= 0.9999 ? <span className="ok"><Check size={12} /> Yes</span> : <span className="bad">No</span>}:
          fidelity {run.fidelity_with_engine?.toFixed(6)} (1 = Qiskit's circuit produces exactly the quantum state our numpy simulator computes).
        </p>
        <p>
          <b>Answer:</b> {run.best_actions.join(", ") || "no action"} (score {run.best_score}, bits <code>{run.best_bits}</code>).{" "}
          {run.agrees_with_engine == null ? "" : run.agrees_with_engine ? "The same plan the QuantumAgent chose." : `The QuantumAgent chose ${run.engine_bits}.`}
        </p>
        <p>
          <b>Circuit:</b> {run.qubits} qubits, {run.logical_two_qubit} two-qubit rotations as written; after compiling to the
          device's native gates: {Object.entries(run.native_gates).map(([g, c]) => `${c} ${g}`).join(", ")} (depth {run.transpiled_depth}).
          {run.target === "ibm" && " Every gate on real hardware adds a little noise, so deep circuits lose the signal."}
        </p>
        <p className="small muted">Bias-field learning on Qiskit's sampler (share of shots on the best plan):{" "}
          {run.learning.map((step) => `#${step.iteration} ${pct(step.best_share)}`).join(" → ")}</p>
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Measured result</th><th>Fixes</th><th>Shots</th><th>Share</th><th>Score</th></tr></thead>
          <tbody>{run.top_states.map((s) => (
            <tr key={s.bits}><td><code>{s.bits}</code> {s.optimal && <span className="badge badge-win">best</span>}</td><td>{s.actions.join(", ") || "none"}</td>
              <td>{s.shots}</td><td>{pct(s.share)}</td><td>{s.score}</td></tr>
          ))}</tbody>
        </table></div>
        <details>
          <summary>OpenQASM 2 source (open it in IBM Quantum Composer or any Qiskit tool)</summary>
          <pre className="qasm">{run.qasm}</pre>
        </details>
      </div>
    </details>
  );
}

function QiskitCard({ incident }) {
  const { data: status } = usePolling("/api/qiskit/status", 60000);
  const { data: runs, reload } = usePolling(`/api/qiskit/incidents/${incident.id}/runs`, 4000);
  const approver = useApprover();
  const [target, setTarget] = useState("simulator");
  const [shots, setShots] = useState(1000);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { setError(""); }, [incident.id]);
  if (!incident.quantum) return null;
  const ibmReady = status?.ibm_key && status?.ibm_runtime;
  const ibmBlocked = target === "ibm" && (!ibmReady || !approver);
  const run = async () => {
    setBusy(true); setError("");
    try {
      await api(`/api/qiskit/incidents/${incident.id}/runs`, { method: "POST", body: { target, shots }, signed: target === "ibm" });
      reload();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  const latest = (runs || []).find((r) => r.status === "done");
  return (
    <section className="card step-card qiskit-card">
      <header className="step-head">
        <span className="step-number"><Atom size={14} /></span>
        <div className="step-titles">
          <h3><Cpu size={15} /> Check the quantum answer with Qiskit <HelpTip topic="quantum-optimizer" label="Qiskit" /></h3>
          <p>The QuantumAgent's circuit, rebuilt in IBM's Qiskit {status?.qiskit ? `(${status.qiskit})` : ""}, and run on IBM's simulator or a real IBM quantum computer.</p>
        </div>
      </header>
      <div className="step-body">
        <PlanSpace quantum={incident.quantum} run={latest} />
        {status && !status.qiskit ? <p className="note">{status.error || "Qiskit is not installed on the server."}</p> : (
          <>
            <div className="qiskit-controls">
              <fieldset className="choice compact">
                <legend>Run on</legend>
                <label className={target === "simulator" ? "chosen" : ""}>
                  <input type="radio" name={`target-${incident.id}`} checked={target === "simulator"} onChange={() => setTarget("simulator")} />
                  <span><b>Qiskit simulator</b><small>Ideal, noise-free; about a second</small></span>
                </label>
                <label className={target === "ibm" ? "chosen" : ""}>
                  <input type="radio" name={`target-${incident.id}`} checked={target === "ibm"} onChange={() => setTarget("ibm")} />
                  <span><b>IBM quantum computer</b><small>{ibmReady ? `Real hardware${status.ibm_backend ? `: ${status.ibm_backend}` : ", least busy device"}; waits in IBM's queue` : "Needs IBM_QUANTUM_TOKEN in .env"}</small></span>
                </label>
              </fieldset>
              <label className="field shots-field">
                <span>Shots <HelpTip topic="quantum-optimizer" label="Shots" /></span>
                <select value={shots} onChange={(e) => setShots(Number(e.target.value))}>
                  {(status?.shot_choices || [1000]).map((value) => <option key={value} value={value}>{value.toLocaleString()}</option>)}
                </select>
                <small>How many times the final circuit is run and measured.</small>
              </label>
              <button type="button" className="primary" disabled={busy || ibmBlocked} onClick={run}>
                {busy ? <Loader2 size={14} className="spin" /> : <Play size={14} />} Run
              </button>
            </div>
            {target === "ibm" && !ibmReady && (
              <p className="small muted">To use real hardware: create a free account on IBM Quantum Platform, create an API key, add
                {" "}<code>IBM_QUANTUM_TOKEN=…</code> to <code>.env</code> and restart the API. The free plan gives 10 minutes of quantum time a month; one run here uses a few seconds.</p>
            )}
            {target === "ibm" && ibmReady && !approver && <p className="small bad">Sign in on the Human approval tab first: hardware runs use the team's IBM minutes.</p>}
            {error && <p className="error">{error}</p>}
            {runs?.length > 0 && (
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Where</th><th>Shots</th><th>Found the best plan?</th><th>Shots on the best plan</th><th>Shots for 99% sure</th><th>Compiled circuit</th><th>Time</th></tr></thead>
                  <tbody>{runs.map((r) => <RunRow key={r.id} run={r} />)}</tbody>
                </table>
              </div>
            )}
            {latest && <QiskitResultViz run={latest} />}
            {latest && <RunDetail run={latest} />}
          </>
        )}
      </div>
    </section>
  );
}

export { QiskitCard };
