import { Check, X } from "lucide-react";
import { TableScroll } from "../ui.jsx";
import { SectionTitle } from "../help/Help.jsx";

const Yes = ({ ok, yes = "Yes", no = "No" }) => <span className={ok ? "ok" : "bad"}>{ok ? <Check size={14} aria-hidden="true" /> : <X size={14} aria-hidden="true" />} {ok ? yes : no}</span>;
const when = (value) => new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

function Forecast({ data, sheets, dataset }) {
  const sheet = data.sheets.find((s) => s.dataset === dataset) || data.sheets[0];
  const name = sheets.find((s) => s.id === sheet.dataset)?.sheet;
  const a = sheet.alerts;
  return (
    <section className="panel">
      <SectionTitle eyebrow="Prediction · recorded" title={`How good is the KPI forecast? (${name})`} />
      <p className="small">The next 15-minute window is predicted by the classical forecast. No quantum method and no AI is used. Smaller errors are better.</p>
      <TableScroll label="Forecast errors">
        <table className="table"><thead><tr><th>KPI</th><th>MAE<small>average error</small></th><th>RMSE<small>big errors count more</small></th><th>“Always the average”<small>MAE</small></th><th>Better than that?</th></tr></thead>
          <tbody>{sheet.kpis.map((k) => <tr key={k.kpi}><td>{k.name}</td><td>{k.mae} {k.unit}</td><td>{k.rmse} {k.unit}</td><td>{k.simple_mae} {k.unit}</td><td>{Math.abs(k.mae - k.simple_mae) <= 0.01 * k.simple_mae ? "The same (within 1%)" : <Yes ok={k.mae < k.simple_mae} />}</td></tr>)}</tbody></table>
      </TableScroll>
      <p className="small">Early warnings on these tests: {a.correct_warnings} correct, {a.false_warnings} false, {a.missed_problems} problems missed.</p>
      <p className="small muted">The measurements in the workbooks jump up and down almost independently, so the past says little about the next window.</p>
    </section>
  );
}

function CryptoResults({ data }) {
  const { timings, sizes, integrity, environment } = data.cryptography;
  const top = Math.max(...timings.map((t) => t.median_ms));
  // log scale: scrypt is about 1,000 times slower on purpose
  const width = (ms) => (100 * Math.log10(ms / 0.01)) / Math.log10(top / 0.01);
  return (
    <section className="panel">
      <SectionTitle eyebrow={`Post-quantum cryptography · recorded ${when(data.measured_at)}`} title="How fast and how big are the locks?" topic="post-quantum-crypto" />
      <div className="xp-two">
        <figure className="xp-times"><figcaption><b>Median time</b><span>Logarithmic scale: each grid line is 10 times slower</span></figcaption>
          {timings.map((t) => <div key={t.operation}><span>{t.operation}<small>{t.algorithm} · {t.samples} samples</small></span><div className="xp-log"><i style={{ width: `${width(t.median_ms)}%` }} /></div><b>{t.median_ms < 1 ? t.median_ms.toFixed(3) : t.median_ms.toFixed(1)} ms</b></div>)}
        </figure>
        <div>
          <table className="table"><thead><tr><th>Size</th><th>Bytes</th></tr></thead><tbody>
            {[["KPI file", sizes.file_bytes], [`With ${sizes.tower_signatures} tower signatures`, sizes.signed_package_bytes], ["Sealed envelope", sizes.sealed_envelope_bytes], ["ML-KEM-768 public key", sizes.ml_kem_768_public_key], ["ML-KEM-768 capsule", sizes.ml_kem_768_capsule],
              ["X25519 public key", sizes.x25519_public_key], ["ML-DSA-65 public key", sizes.ml_dsa_65_public_key], ["ML-DSA-65 signature", sizes.ml_dsa_65_signature]].map(([k, v]) => <tr key={k}><td>{k}</td><td>{v.toLocaleString()}</td></tr>)}</tbody></table>
          <ul className="plain-list xp-integrity">{integrity.map((i) => <li key={i.test}><Yes ok={i.passed} yes="Passed" no="Failed" /> {i.test}: {i.expected}</li>)}</ul>
        </div>
      </div>
      <p className="small muted">The cryptography is real (cryptography {environment.cryptography}); the tower link is simulated on one computer. These locks protect data and signatures. They do not make radio KPIs, routing, coverage or spectrum better.</p>
    </section>
  );
}

function AttackResults({ data }) {
  return (
    <section className="panel">
      <SectionTitle eyebrow={`Attack lab · recorded ${when(data.measured_at)}`} title="Results of every attack"><a className="ghost small-btn" href="#/lab">Try them in the Attack lab</a></SectionTitle>
      <TableScroll label="Attack results">
        <table className="table xp-attacks"><thead><tr><th>Attack</th><th>Stopped?</th><th>What happened</th><th>What stopped it</th><th>Honest limit</th></tr></thead>
          <tbody>{data.attacks.map((a) => <tr key={a.id}><td><b>{a.name}</b></td><td><Yes ok={a.stopped} /></td><td>{a.summary}</td><td>{a.defence}</td><td>{a.limit}</td></tr>)}</tbody></table>
      </TableScroll>
      <p className="small muted">All attacks ran inside the lab with throw-away keys. No real system or network was attacked.</p>
    </section>
  );
}

function Inventory({ sheets }) {
  return (
    <section className="panel">
      <SectionTitle eyebrow="Data" title="Workbooks and sheets" />
      <TableScroll label="Workbook inventory">
        <table className="table"><thead><tr><th>Workbook</th><th>Sheet</th><th>Rows</th><th>Columns</th><th>Missing / invalid</th><th>Used?</th><th>Why</th></tr></thead>
          <tbody>{sheets.map((s) => <tr key={s.id}><td>{s.workbook}</td><td>{s.sheet}</td><td>{s.rows.toLocaleString()}</td><td>{s.columns}</td><td>{s.missing_values} / {s.invalid_values}</td><td><Yes ok={s.included} yes="All 4 goals" no="Skipped" /></td><td>{s.reason}{s.note && <small>{s.note}</small>}</td></tr>)}</tbody></table>
      </TableScroll>
    </section>
  );
}

export { AttackResults, CryptoResults, Forecast, Inventory };
