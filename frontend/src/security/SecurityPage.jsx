import { useState } from "react";
import { AlertTriangle, Bot, Check, FileLock2, FlaskConical, KeyRound, Link2, Loader2, LockKeyhole, PenLine, RadioTower, ShieldCheck, UserCheck, Users, X } from "lucide-react";
import { PageHeader, TableScroll } from "../ui.jsx";
import { SectionTitle } from "../help/Help.jsx";
import { api, clock, usePolling } from "../api.js";

const RISKS = [
  {
    part: "Subscriber identity (SUCI)",
    today: "ECIES with X25519 (profile A) or P-256 (profile B) hides the permanent ID (SUPI)",
    threat: "Shor's algorithm breaks elliptic curves. Recorded SUCIs could later reveal who was where.",
    risk: "high",
    fix: "Concealment with ML-KEM (hybrid with X25519), under study in 3GPP",
    here: "Same hybrid method as the tower link on this page",
  },
  {
    part: "Core network interfaces (SBA, N32 between operators)",
    today: "TLS 1.3 with elliptic-curve key exchange; RSA/ECDSA certificates",
    threat: "Shor's algorithm: recorded sessions can be decrypted later (harvest now, decrypt later).",
    risk: "high",
    fix: "Hybrid TLS key exchange X25519MLKEM768 now; ML-DSA certificates later",
    here: "",
  },
  {
    part: "Backhaul and transport (IPsec / IKEv2)",
    today: "Diffie-Hellman or elliptic-curve key exchange",
    threat: "Shor's algorithm: recorded backhaul traffic, like the KPI files, can be decrypted later.",
    risk: "high",
    fix: "IKEv2 with an extra ML-KEM exchange (RFC 9370)",
    here: "KPI files from towers use ML-KEM-768 + X25519",
  },
  {
    part: "Software, configuration and O&M signatures",
    today: "RSA or ECDSA signatures and certificates",
    threat: "Shor's algorithm would let an attacker forge updates or approvals. Needs a quantum computer at attack time.",
    risk: "medium",
    fix: "ML-DSA (FIPS 204) or SLH-DSA (FIPS 205)",
    here: "Every plan and approval is signed with ML-DSA-65",
  },
  {
    part: "Subscriber authentication (5G-AKA)",
    today: "Shared 128-bit secret key K in the SIM; MILENAGE or TUAK",
    threat: "Grover's algorithm only halves the effective key length; 128-bit is still considered strong.",
    risk: "low",
    fix: "256-bit K (TUAK already supports it)",
    here: "",
  },
  {
    part: "Radio encryption and integrity (NEA / NIA)",
    today: "128-bit SNOW 3G, AES and ZUC",
    threat: "Grover's algorithm, as above.",
    risk: "low",
    fix: "256-bit algorithms such as AES-256 and ZUC-256, being added by 3GPP",
    here: "",
  },
];

function AuditTrail() {
  const { data: records, reload } = usePolling("/api/security/audit", 3000);
  const [check, setCheck] = useState(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const run = async (kind) => {
    setBusy(kind); setError(""); setCheck(null);
    try {
      setCheck({ kind, data: await api(`/api/security/audit/${kind}`, { method: "POST" }) });
      reload();
    } catch (err) { setError(err.message); } finally { setBusy(""); }
  };
  const result = check?.kind === "verify" ? check.data : check?.data?.result;
  return (
    <section className="panel">
      <SectionTitle eyebrow="ML-DSA-65 · FIPS 204" title="Signed audit trail" topic="post-quantum-crypto" />
      <p className="small muted">Every agent plan and every human action is signed and chained to the record before it. The number of records is signed too. Change, delete or reorder any record, even the newest, and the check fails.</p>
      {records?.length > 0 && (
        <div className="audit-chain" role="img" aria-label={`The latest ${Math.min(5, records.length)} records; each one stores the SHA3-256 hash of the record before it`}>
          <p className="audit-chain-label">Latest records, oldest to newest. Each one stores the hash of the record before it (“after …”), so changing one breaks every link after it.</p>
          {records.slice(0, 5).reverse().map((r, i) => (
            <span key={r.seq} style={{ display: "contents" }}>
              {i > 0 && <Link2 size={16} className="audit-chain-link" aria-hidden="true" />}
              <span className="audit-chain-block"><b>#{r.seq} {r.action}</b><span>{r.actor}</span>
                <code>hash {r.hash.slice(0, 8)}…</code><small className="muted">after {r.prev_hash ? `${r.prev_hash.slice(0, 8)}…` : "start"}</small></span>
            </span>
          ))}
        </div>
      )}
      <div className="button-row">
        <button type="button" className="primary" disabled={busy !== ""} onClick={() => run("verify")}>
          {busy === "verify" ? <Loader2 size={15} className="spin" /> : <ShieldCheck size={15} />} {busy === "verify" ? "Checking every signature…" : "Verify all signatures"}</button>
        <button type="button" className="ghost" disabled={busy !== ""} onClick={() => run("tamper-test")}>
          {busy === "tamper-test" ? <Loader2 size={15} className="spin" /> : <FlaskConical size={15} />} {busy === "tamper-test" ? "Testing on a copy…" : "Tamper test (on a copy)"}</button>
      </div>
      {error && <p className="error" role="alert"><AlertTriangle size={16} /> {error}</p>}
      {check && (check.kind === "tamper-test" && !check.data.done ? <p className="note">{check.data.message}</p> : (
        <div className={`info-box ${result.ok ? "box-ok" : "box-bad"}`} role="status">
          {result.ok ? <Check size={16} /> : <AlertTriangle size={16} />}
          <div>
            {check.kind === "tamper-test" && <><b>Changed:</b> {check.data.changed}. {check.data.message}<br />
              <b>Also tried:</b> {check.data.deletion.changed}: {check.data.deletion.result.ok ? "not detected" : `detected (${check.data.deletion.result.problems[0].reason})`}.<br />
              {check.data.stolen_key?.done && <><b>With the stolen system key:</b> {check.data.stolen_key.changed}: {check.data.stolen_key.with_witnesses.ok ? "not detected" : `detected by the witness checkpoint (${check.data.stolen_key.with_witnesses.problems.find((p) => p.reason.includes("witness"))?.reason})`}.<br /></>}</>}
            <b>{result.summary}</b>
            {result.problems.length > 0 && <ul className="plain-list">{result.problems.map((p, i) => <li key={i}>Record #{p.seq}: {p.reason}</li>)}</ul>}
          </div>
        </div>
      ))}
      {!records?.length ? <p className="note">No records yet. Process a capture file on the Operations page.</p> : (
        <TableScroll label="Signed audit records" tall>
          <table className="table">
            <thead><tr><th>#</th><th>Time</th><th>Incident</th><th>Action</th><th>By</th><th>Details</th><th>Signed by key</th><th>Signature</th></tr></thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.seq}>
                  <td>{r.seq}</td>
                  <td>{clock(r.at)}</td>
                  <td>{r.incident_id === "-" ? "—" : <a href={`#/ops/${r.incident_id}`}>{r.incident_id}</a>}</td>
                  <td><b>{r.action}</b></td>
                  <td>{r.actor}<small>{r.signer === "system" ? "agents' key" : r.actor_role}</small></td>
                  <td><small>{[r.detail.solution && `${r.detail.solution === "ai" ? "AI" : "Quantum"} plan`, r.detail.actions?.join(", "),
                    r.detail.comment || r.detail.note, r.detail.plan_digest && `plan ${r.detail.plan_digest.slice(0, 10)}…`].filter(Boolean).join(" · ")}</small></td>
                  <td><code>{r.fingerprint}</code></td>
                  <td><small>{r.signature_bytes.toLocaleString()} bytes</small></td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
    </section>
  );
}

function GroupChecks() {
  const { data } = usePolling("/api/security/quorum", 5000);
  if (!data) return null;
  const latest = data.checkpoints[0];
  return (
    <section className="panel">
      <SectionTitle eyebrow="ML-DSA-87 root · ML-DSA-65 votes" title="No single key can approve or rewrite history" topic="post-quantum-crypto" />
      <p className="small muted">Idea from threshold ML-DSA research: split trust between several people and machines. Both checks below are real FIPS 204 signatures.</p>
      <div className="two-col">
        <div className="qbox">
          <div className="qbox-head"><span><Users size={15} /> <b>Approval group</b> · {data.rule} for high-severity incidents</span></div>
          <div className="qbox-people">
            {data.policy.members.map((m) => (
              <span key={m.role} className="qbox-person"><b>{m.name}</b><small>{m.role.replaceAll("_", " ")}</small><em><code>{m.fingerprint}</code></em></span>
            ))}
          </div>
          <p><KeyRound size={12} /> The member list and the rule are signed by the root key <code>{data.policy.root_fingerprint}</code> ({data.policy.root_algorithm}, {data.policy.signature_bytes.toLocaleString()}-byte signature). A key that is not on the list is never counted.</p>
        </div>
        <div className="qbox">
          <div className="qbox-head"><span><FileLock2 size={15} /> <b>Witness checkpoints</b> · {data.witnesses.threshold} of {data.witnesses.names.length} ({data.witnesses.algorithm})</span></div>
          {latest ? (
            <>
              <p>Latest: <b>{latest.count}</b> of {data.records} records covered, signed {clock(latest.at)} by {latest.witnesses.length} witnesses ({latest.signature_bytes.toLocaleString()} bytes) after <code>{latest.window}</code>.</p>
              <div className="qbox-people">
                {data.witnesses.names.map((w) => (
                  <span key={w} className={`qbox-person ${latest.witnesses.includes(w) ? "signed" : ""}`}><b>{w === "witness-noc" ? "NOC" : w.replace("witness-", "").replace(/^./, (c) => c.toUpperCase())}</b><small>witness</small><em>{latest.witnesses.includes(w) ? <><Check size={11} /> signed</> : "missing"}</em></span>
                ))}
              </div>
              <p>Someone who steals the agents' key still cannot delete records under a checkpoint. Records added since then wait for the next one (one 15-minute window).</p>
            </>
          ) : <p>No checkpoint yet. Process a capture file on the Operations page.</p>}
        </div>
      </div>
    </section>
  );
}

function Keys() {
  const { data } = usePolling("/api/security/keys", 60000);
  if (!data) return null;
  return (
    <section className="panel">
      <SectionTitle eyebrow="Who signs" title="Signing keys" topic="post-quantum-crypto" />
      <p className="small muted">One ML-DSA-65 key pair per person and per tower, plus one for the agents. The long-lived root and witness keys use the stronger ML-DSA-87. Private keys stay on the server in <code>data/keys/</code> (never uploaded to git); people unlock theirs with their approver code. Each key should be renewed after {data.signers[0]?.age?.limit?.toLocaleString() ?? "1,024"} fifteen-minute windows (about 10.7 days).</p>
      <TableScroll label="Signing keys">
        <table className="table">
          <thead><tr><th>Name</th><th>Role</th><th>Algorithm</th><th>Public key fingerprint</th><th>Public key size</th><th>Key age</th></tr></thead>
          <tbody>
            {data.signers.map((s) => (
              <tr key={s.role}><td><b>{s.name}</b></td><td>{s.title}</td><td><small>{s.algorithm}</small></td><td><code>{s.fingerprint}</code></td><td>{s.public_key_bytes.toLocaleString()} bytes</td>
                <td>{s.age && <span className={`key-age ${s.age.rotate_due ? "due" : ""}`} title={`${s.age.signatures_this_run} signatures since the API started`}>
                  <i style={{ width: `${Math.max(3, s.age.used_pct)}%` }} /><small>{s.age.rotate_due ? "renew now" : `${s.age.windows.toLocaleString()} of ${s.age.limit.toLocaleString()} windows`}</small></span>}</td></tr>
            ))}
            <tr><td><b>NOC receiver</b></td><td>Decrypts tower KPI files</td><td><small>ML-KEM-768 + X25519</small></td><td><code>{data.noc.fingerprint}</code></td><td>{data.noc.public_key_bytes.toLocaleString()} bytes</td><td>—</td></tr>
          </tbody>
        </table>
      </TableScroll>
    </section>
  );
}

function TowerLink() {
  const { data } = usePolling("/api/security/link", 4000);
  if (!data) return null;
  return (
    <section className="panel">
      <SectionTitle eyebrow="ML-KEM-768 + X25519 · FIPS 203" title="Encrypted tower link" topic="post-quantum-crypto" />
      <p className="small muted">Each tower signs its own samples with ML-DSA-65. The 15-minute KPI file is then encrypted for the NOC key <code>{data.noc_fingerprint}</code>. The NOC checks every signature before the agents read it. {data.algorithm}.</p>
      {!data.transfers.length ? <p className="note">No files received yet. Process a capture file on the Operations page.</p> : (
        <TableScroll label="Encrypted tower-link transfers">
          <table className="table">
            <thead><tr><th>File</th><th>Received</th><th>File size</th><th>Encrypted size</th><th>Extra bytes</th><th>Sign + encrypt</th><th>Decrypt + check</th><th>Signed by</th><th>Integrity</th></tr></thead>
            <tbody>
              {data.transfers.map((t) => (
                <tr key={t.file}>
                  <td><FileLock2 size={12} /> {t.file}</td><td>{clock(t.processed_at)}</td>
                  <td>{t.plaintext_bytes.toLocaleString()} B</td><td>{t.envelope_bytes.toLocaleString()} B</td><td>+{t.overhead_bytes.toLocaleString()} B</td>
                  <td>{t.seal_ms} ms</td><td>{t.open_ms} ms</td>
                  <td>{t.signed_by.length} sites</td>
                  <td>{t.verified ? <span className="ok"><Check size={12} /> intact</span> : <span className="bad"><X size={12} /> refused</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
    </section>
  );
}

function RiskCheck() {
  const { data: bench } = usePolling("/api/security/benchmark", 600000);
  return (
    <section className="panel">
      <SectionTitle eyebrow="5G network" title="Quantum-risk check" topic="post-quantum-crypto" />
      <p className="small muted">Which parts of a 5G network a large quantum computer would threaten, and what replaces them. NIST plans to retire RSA and elliptic-curve methods by 2035.</p>
      <TableScroll label="Quantum risk by part of 5G">
        <table className="table risk-table">
          <thead><tr><th>Part of 5G</th><th>Protected today by</th><th>Quantum threat</th><th>Risk</th><th>Post-quantum replacement</th><th>In this demo</th></tr></thead>
          <tbody>
            {RISKS.map((r) => (
              <tr key={r.part}>
                <td><b>{r.part}</b></td><td>{r.today}</td><td>{r.threat}</td>
                <td><span className={`pill risk-${r.risk}`}>{r.risk === "high" ? <AlertTriangle size={12} aria-hidden="true" /> : r.risk === "low" ? <Check size={12} aria-hidden="true" /> : null}{r.risk}</span></td>
                <td>{r.fix}</td><td>{r.here ? <span className="ok"><Check size={12} /> {r.here}</span> : <span className="muted">—</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
      <h4>Today's methods vs their replacements, measured on this computer</h4>
      {!bench && <p className="note" role="status">Measuring on this computer…</p>}
      {bench && (
        <TableScroll label="Benchmark of today's methods and replacements">
          <table className="table">
            <thead><tr><th>Job</th><th>Method</th><th>Quantum-safe</th><th>Public key</th><th>Sent each time</th><th>Speed (average of 50 runs)</th></tr></thead>
            <tbody>
              {bench.map((b) => (
                <tr key={b.algorithm}>
                  <td>{b.job}</td><td><b>{b.algorithm}</b></td>
                  <td>{b.quantum_safe ? <span className="ok"><Check size={12} /> yes</span> : <span className="bad"><X size={12} /> no</span>}</td>
                  <td>{b.public_key_bytes.toLocaleString()} B</td><td>{b.sent_bytes.toLocaleString()} B</td>
                  <td>{b.first_step} {b.first_ms} ms · {b.second_step} {b.second_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
      <p className="small muted">The post-quantum methods are about as fast; the main cost is size: keys and signatures are tens of times bigger, which matters for radio messages and small IoT devices.</p>
    </section>
  );
}

const FLOW = [
  { tone: "sf-violet", icon: PenLine, title: "1. Tower signs", text: "Each tower signs its own KPI samples.", algo: "ML-DSA-65" },
  { tone: "sf-violet", icon: LockKeyhole, title: "2. File is locked", text: "Two secrets make one key, then the file is encrypted.", algo: "ML-KEM-768 + X25519 → AES-256-GCM" },
  { tone: "sf-blue", icon: RadioTower, title: "3. NOC opens & checks", text: "A changed or forged file is refused before any agent reads it.", algo: "AES-GCM tag + signature" },
  { tone: "sf-teal", icon: Bot, title: "4. Agents & people act", text: "Plans and decisions are signed by whoever made them.", algo: "ML-DSA-65" },
  { tone: "sf-amber", icon: UserCheck, title: "5. Audit chain", text: "Each record links to the one before; verify it below.", algo: "SHA3-256 chain + signatures" },
];

function SecurityIntro() {
  return (
    <>
      <PageHeader eyebrow="Post-quantum cryptography" title="Quantum security" topic="post-quantum-crypto" labels={["local", "quantum"]}>
        A future large quantum computer could break today's public-key methods. This demo uses the NIST post-quantum
        standards, which run on ordinary computers, to protect the simulated tower-to-NOC link and every decision.
      </PageHeader>
      <ol className="sec-flow" aria-label="How data and decisions are protected">
        {FLOW.map(({ tone, icon: Icon, title, text, algo }) => (
          <li key={title} className={tone}>
            <span className="sf-icon"><Icon size={18} aria-hidden="true" /></span>
            <b>{title}</b><small>{text}</small><code>{algo}</code>
          </li>
        ))}
      </ol>
    </>
  );
}

function SecurityPage() {
  return (
    <div className="page">
      <SecurityIntro />
      <AuditTrail />
      <GroupChecks />
      <TowerLink />
      <RiskCheck />
      <Keys />
    </div>
  );
}

export { SecurityPage };
