import { useMemo, useState } from "react";

const SERIES = { aer: ["Qiskit Aer", "xp-s1"], ibm: ["IBM hardware", "xp-s2"], noise_model: ["Simulated chip noise (not IBM hardware)", "xp-s3"] };
const pct = (value, digits = 1) => `${(100 * value).toFixed(digits)}%`;
const TOP = 8;

// Share of shots per answer, for every backend that really has a result.
function Distribution({ runs, exact, distance }) {
  const series = Object.keys(SERIES).filter((key) => runs[key]);
  const totals = Object.fromEntries(series.map((key) => [key, Object.values(runs[key].counts).reduce((a, b) => a + b, 0)]));
  const share = (key, bits) => (runs[key].counts[bits] || 0) / totals[key];
  // Sort here: JavaScript reorders keys that look like numbers.
  const common = Object.entries(runs.aer.counts).sort((a, b) => b[1] - a[1]).map(([bits]) => bits);
  const answers = [...new Set([exact, ...common])].slice(0, TOP);
  const top = Math.max(...answers.flatMap((bits) => series.map((key) => share(key, bits))), 0.01);
  const rest = 1 - answers.reduce((sum, bits) => sum + share("aer", bits), 0);
  return (
    <figure className="xp-dist">
      <figcaption><b>What was measured</b><span>Share of shots per answer, qubit 0 first</span></figcaption>
      <ul className="xp-legend">{series.map((key) => <li key={key}><i className={SERIES[key][1]} /> {SERIES[key][0]}</li>)}<li><b className="xp-star">★</b> exact best answer</li></ul>
      <div className="xp-dist-rows">
        {answers.map((bits) => (
          <div key={bits} className={bits === exact ? "best" : ""}>
            <code>{bits === exact && <b className="xp-star" title="Exact best answer">★</b>}{bits}</code>
            <div>{series.map((key) => <span key={key} title={`${SERIES[key][0]}: ${pct(share(key, bits), 2)}`}><i className={SERIES[key][1]} style={{ width: `${(82 * share(key, bits)) / top}%` }} /><small>{pct(share(key, bits))}</small></span>)}</div>
          </div>
        ))}
      </div>
      <p className="small muted">{rest > 0.0005 && `${pct(rest)} of the Aer shots gave other answers. `}{distance != null && `Distance between Aer and IBM: ${distance} (0 = the same, 1 = nothing in common). `}{!runs.ibm && "No IBM bars: no hardware run exists for this case."}</p>
    </figure>
  );
}

// The real circuit in blocks: which qubit is which decision, and which pairs are linked.
function CircuitPicture({ reference, circuit, plan }) {
  const n = reference.qubits;
  const pairs = useMemo(() => reference.quadratic.flatMap((row, a) => row.map((v, b) => [a, b, v]).filter(([, , v]) => Math.abs(v) > 1e-12)), [reference]);
  const row = 25, left = 290, gap = 3.4, block = pairs.length * gap + 12;
  const step = 26 + block + 32 + block * 1 + 14;
  const width = left + 44 + 2 * step + 56, height = n * row + 40;
  const y = (q) => 34 + q * row;
  const box = (x, q, text, cls = "") => <g key={`${x}-${q}`}><rect className={`xp-gate ${cls}`} x={x} y={y(q) - 9} width={24} height={18} rx={3} /><text className="xp-gate-t" x={x + 12} y={y(q) + 4}>{text}</text></g>;
  const links = (x, cls) => pairs.map(([a, b], i) => <g key={`${x}-${a}-${b}`} className={cls}><line x1={x + i * gap} x2={x + i * gap} y1={y(a)} y2={y(b)} /><circle cx={x + i * gap} cy={y(a)} r={1.7} /><circle cx={x + i * gap} cy={y(b)} r={1.7} /></g>);
  return (
    <div className="xp-circuit">
      <h4>The circuit: one qubit is one decision</h4>
      <div className="xp-circuit-scroll" role="region" aria-label="Circuit picture" tabIndex={0}>
        <svg viewBox={`0 0 ${width} ${height}`} style={{ minWidth: Math.min(width, 860) }} role="img" aria-label={`Circuit with ${n} qubits and ${pairs.length} linked pairs, two steps, then measurement`}>
          {reference.variables.map((v, q) => (
            <g key={q}><text className="xp-wire-t" x={0} y={y(q) + 4}>q{q} {v.label.length > 38 ? `${v.label.slice(0, 37)}…` : v.label}<title>{v.label}: {v.detail}</title></text>
              <line className="xp-wire" x1={left} x2={width - 34} y1={y(q)} y2={y(q)} />{box(left + 6, q, "RY")}
              <text className={`xp-out ${plan[q] === "1" ? "on" : ""}`} x={width - 14} y={y(q) + 5}>{plan[q]}</text><rect className="xp-gate m" x={width - 52} y={y(q) - 9} width={24} height={18} rx={3} /><text className="xp-gate-t" x={width - 40} y={y(q) + 4}>M</text></g>
          ))}
          {[0, 1].map((s) => {
            const x = left + 44 + s * step;
            return <g key={s}><rect className="xp-step" x={x - 6} y={18} width={step - 6} height={height - 24} rx={8} /><text className="xp-step-t" x={x} y={13}>Step {s + 1}</text>
              {reference.variables.map((_, q) => <g key={q}>{box(x, q, "RZ")}</g>)}{links(x + 32, "xp-zz")}
              {reference.variables.map((_, q) => <g key={q}>{box(x + 26 + block + 2, q, "RX", "x")}</g>)}{links(x + 26 + block + 34, "xp-cd")}</g>;
          })}
        </svg>
      </div>
      <ul className="xp-legend"><li><i className="xp-l-zz" /> problem links ({pairs.length} pairs)</li><li><i className="xp-l-cd" /> counterdiabatic links (two per pair)</li><li><b>M</b> measure</li><li><b>1</b> do it, <b>0</b> do not</li></ul>
      <p className="small muted">{circuit.two_qubit_gates} two-qubit gates, depth {circuit.depth}. Rewritten for the gates of an IBM chip: {circuit.native_two_qubit_gates} two-qubit gates, depth {circuit.native_depth}, before moving qubits around on the chip.</p>
    </div>
  );
}

function Learning({ run }) {
  if (!run.learning?.length) return null;
  return (
    <div className="xp-learning">
      <h4>Learning rounds on Aer</h4>
      <div className="xp-learn-bars">{run.learning.map((r) => <div key={r.round} title={`Round ${r.round}: ${pct(r.best_answer_share)} of shots hit the best answer`}><small>{pct(r.best_answer_share, 0)}</small><i style={{ height: `${Math.max(2, 64 * r.best_answer_share)}px` }} /><span>{r.round}</span></div>)}</div>
      <p className="small muted">Share of shots that hit the best answer in each round. The run itself never sees this number; it only sees its own best scores.</p>
    </div>
  );
}

function Matrix({ rows, goals, sheets, choice, onPick }) {
  const [backend, setBackend] = useState("aer");
  const [shots, setShots] = useState(1024);
  const find = (goal, dataset, qubits) => rows.find((r) => r.goal === goal && r.dataset === dataset && r.qubits === qubits && r.shots === shots);
  const name = (s) => (Object.keys(s.locations).length > 1 ? "All 8" : s.sheet);
  return (
    <>
      <div className="xp-matrix-tools">
        <div className="segmented small-seg" role="group" aria-label="Backend">{[["aer", "Aer"], ["ibm", "IBM"]].map(([id, text]) => <button key={id} type="button" className={backend === id ? "active" : ""} aria-pressed={backend === id} onClick={() => setBackend(id)}>{text}</button>)}</div>
        <div className="segmented small-seg" role="group" aria-label="Shots">{[256, 512, 1024].map((s) => <button key={s} type="button" className={shots === s ? "active" : ""} aria-pressed={shots === s} onClick={() => setShots(s)}>{s} shots</button>)}</div>
        <span className="small muted">Each cell: share of shots with the best answer. Stronger colour is better. Click a cell to open it.</span>
      </div>
      <div className="table-wrap" role="region" aria-label="Experiment matrix" tabIndex={0}>
        <table className="xp-matrix">
          <thead><tr><th>Goal</th><th>Qubits</th>{sheets.map((s) => <th key={s.id}>{name(s)}</th>)}</tr></thead>
          <tbody>{Object.keys(goals).flatMap((goal) => [9, 12].map((qubits) => (
            <tr key={goal + qubits}>{qubits === 9 && <th rowSpan={2} scope="rowgroup">{goals[goal].title}</th>}<th scope="row">{qubits}</th>
              {sheets.map((s) => {
                const cell = find(goal, s.id, qubits);
                const value = cell?.[`${backend}_success_probability`];
                const active = choice.goal === goal && choice.dataset === s.id && choice.qubits === qubits && choice.shots === shots;
                return <td key={s.id}><button type="button" className={`${value == null ? "none" : ""} ${active ? "active" : ""}`} style={value == null ? undefined : { "--p": `${Math.round(10 + 80 * value)}%` }} data-strong={value > 0.85 || undefined}
                  aria-label={`${goals[goal].title}, ${name(s)}, ${qubits} qubits, ${shots} shots: ${value == null ? "pending" : pct(value, 0)}`} onClick={() => onPick({ goal, dataset: s.id, qubits, shots })}>{value == null ? "–" : pct(value, value > 0 && value < 0.095 ? 1 : 0)}{value != null && !cell[`${backend}_equals_exact`] && <sup>*</sup>}</button></td>;
              })}</tr>)))}</tbody>
        </table>
      </div>
      <p className="small muted">{backend === "ibm" && rows.every((r) => !r.ibm_run) ? "All IBM cells are pending: no hardware run exists." : "* the best measured answer was not the exact best."}</p>
    </>
  );
}

export { CircuitPicture, Distribution, Learning, Matrix };
