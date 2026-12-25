import { useEffect, useRef, useState } from "react";
import {
  ArrowDown, ArrowRight, Atom, Check, ChevronLeft, ChevronRight, Eye, FileText, Fingerprint, KeyRound,
  Lock, Mail, Pause, Play, Radio, RefreshCw, Server, ShieldCheck, Shuffle, TriangleAlert, X, Zap,
} from "lucide-react";
import { api } from "../api.js";
import { KPIS } from "../kpi.js";

const fmt = (value, digits = 0) => (Number.isFinite(value) ? value.toLocaleString("en-IN", { maximumFractionDigits: digits }) : "—");
const LABELS = Object.fromEntries(KPIS.map((kpi) => [kpi.key, kpi.name]));
const PART_STYLE = {
  "Label": "p-label", "X25519 public part": "p-x", "ML-KEM-768 capsule": "p-kem", "Nonce": "p-nonce",
  "Encrypted report + signature": "p-ct", "AES-GCM tag": "p-tag", "Encrypted report": "p-ct",
};

// Parts of the hybrid envelope, from its total size.
function hybridParts(total) {
  return [
    { name: "Label", bytes: 4 }, { name: "X25519 public part", bytes: 32 }, { name: "ML-KEM-768 capsule", bytes: 1088 },
    { name: "Nonce", bytes: 12 }, { name: "Encrypted report + signature", bytes: total - 1152 }, { name: "AES-GCM tag", bytes: 16 },
  ];
}

function classicalParts(total) {
  return [
    { name: "Label", bytes: 4 }, { name: "X25519 public part", bytes: 32 }, { name: "Nonce", bytes: 12 },
    { name: "Encrypted report + signature", bytes: total - 64 }, { name: "AES-GCM tag", bytes: 16 },
  ];
}

// A bar of the bytes that travel, one coloured block per part.
function EnvelopeMap({ parts, flip, marks = {}, caption }) {
  const total = parts.reduce((sum, p) => sum + p.bytes, 0);
  let start = 0;
  const placed = parts.map((p) => { const item = { ...p, start }; start += p.bytes; return item; });
  const flipPart = flip == null ? null : placed.find((p) => flip >= p.start && flip < p.start + p.bytes);
  return (
    <figure className="env">
      <div className="env-bar">
        {placed.map((p) => (
          <span key={p.name} className={`env-part ${PART_STYLE[p.name] || ""} ${marks[p.name] ? `mark-${marks[p.name]}` : ""}`}
            style={{ flexGrow: Math.max(p.bytes, total * 0.035) }} title={`${p.name}: ${fmt(p.bytes)} bytes`}>
            {marks[p.name] === "broken" && <X size={14} />}
            {marks[p.name] === "safe" && <Lock size={13} />}
            {p === flipPart && (
              <i className="env-flip" style={{ left: `${((flip - p.start) / p.bytes) * 100}%` }}><Zap size={13} /></i>
            )}
          </span>
        ))}
      </div>
      <div className="env-legend">
        {placed.map((p) => (
          <span key={p.name}><i className={PART_STYLE[p.name]} /> {p.name} <b>{fmt(p.bytes)} B</b></span>
        ))}
      </div>
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}

// Bits of two fingerprints; the cells that differ light up.
function BitGrid({ a, b, label }) {
  const bits = (hex) => [...hex].flatMap((c) => parseInt(c, 16).toString(2).padStart(4, "0").split(""));
  const x = bits(a); const y = bits(b);
  const changed = x.filter((bit, i) => bit !== y[i]).length;
  return (
    <figure className="bitgrid-wrap">
      <div className="bitgrid" style={{ gridTemplateColumns: "repeat(32, 1fr)" }}>
        {x.map((bit, i) => <i key={i} className={bit !== y[i] ? "flip" : bit === "1" ? "one" : ""} style={{ "--i": i }} />)}
      </div>
      <figcaption><b>{changed}</b> of {x.length} bits changed {label}</figcaption>
    </figure>
  );
}

// Hex that "scrambles" into place.
function Scramble({ text, delay = 0, className = "" }) {
  const [shown, setShown] = useState(text.replace(/./g, "·"));
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setShown(text); return undefined; }
    let frame = 0;
    const hex = "0123456789abcdef";
    const timer = setInterval(() => {
      frame += 1;
      const fixed = Math.floor((frame - delay / 40) * 1.5);
      setShown([...text].map((c, i) => (i < fixed ? c : hex[Math.floor(Math.random() * 16)])).join(""));
      if (fixed >= text.length) clearInterval(timer);
    }, 40);
    return () => clearInterval(timer);
  }, [text, delay]);
  return <code className={`scramble ${className}`}>{shown}</code>;
}

function hexBlocks(hex, count) {
  const out = [];
  for (let i = 0; i < count; i += 1) out.push(parseInt(hex.slice((i * 2) % hex.length, (i * 2) % hex.length + 2), 16) || 0);
  return out;
}

function ByteCloud({ hex, bytes, tone }) {
  const cells = Math.min(240, Math.ceil(bytes / 14));
  return (
    <div className={`bytecloud bc-${tone}`} aria-hidden="true">
      {hexBlocks(hex, cells).map((v, i) => <i key={i} style={{ opacity: 0.25 + (v / 255) * 0.75, "--i": i }} />)}
    </div>
  );
}

function ReportText({ text }) {
  const parts = [];
  const rest = text;
  const regex = /"([A-Z][A-Za-z]+)":(-?[\d.]+)/g;
  let last = 0; let match;
  while ((match = regex.exec(rest)) !== null) {
    parts.push(rest.slice(last, match.index));
    parts.push(<mark key={match.index}>"{match[1]}":<b>{match[2]}</b></mark>);
    last = match.index + match[0].length;
  }
  parts.push(rest.slice(last));
  return <pre className="report-text">{parts}</pre>;
}

const STEPS = [
  { title: "The values", icon: Radio },
  { title: "Write the report", icon: FileText },
  { title: "Fingerprint", icon: Fingerprint },
  { title: "Tower signs", icon: KeyRound },
  { title: "Two secrets, one key", icon: Atom },
  { title: "Encrypt", icon: Shuffle },
  { title: "The envelope", icon: Mail },
  { title: "NOC opens it", icon: Server },
];

function StepBody({ step, w }) {
  switch (step) {
    case 0:
      return (
        <>
          <p className="wt-say">{w.tower} measured these 15 values in the last 15 minutes. Right now anyone on the cable could read and change them.</p>
          <div className="kpi-tiles">
            {Object.entries(w.kpis).map(([k, v], i) => <span key={k} style={{ "--i": i }}><small>{LABELS[k]}</small><b>{fmt(v, 2)}</b><em>{k}</em></span>)}
          </div>
        </>
      );
    case 1:
      return (
        <>
          <p className="wt-say">The tower writes the values into one report, with its name, a <b>report number</b> (42) and the <b>time</b>. The number and time stop replays later. {fmt(w.report_bytes)} bytes.</p>
          <ReportText text={w.report_text} />
        </>
      );
    case 2:
      return (
        <>
          <p className="wt-say"><b>SHA3-256</b> turns the report into a 64-character fingerprint. Change the report even a little and the fingerprint is completely different.</p>
          <code className="big-hash">{w.hash.hex.match(/.{1,16}/g).join(" ")}</code>
          <BitGrid a={w.hash.hex} b={w.hash.nudged_hex} label={`when Signal strength changes by only 0.1 (${fmt(w.kpis.Signal, 1)} → ${fmt(w.kpis.Signal + 0.1, 1)})`} />
        </>
      );
    case 3:
      return (
        <>
          <p className="wt-say">The tower signs the report with its private <b>ML-DSA-65</b> key. Only this tower has that key. Everybody can check the signature with the tower's public key <code>{w.signature.fingerprint}</code>.</p>
          <div className="wt-row">
            <div className="wt-box"><small>Report</small><b>{fmt(w.report_bytes)} bytes</b></div>
            <ArrowRight className="wt-arrow" />
            <div className="wt-box wt-purple"><KeyRound size={18} /><small>Tower's private key</small><b>ML-DSA-65</b></div>
            <ArrowRight className="wt-arrow" />
            <div className="wt-box wt-grow"><small>Signature: {fmt(w.signature.bytes)} bytes</small><ByteCloud hex={w.signature.preview} bytes={w.signature.bytes} tone="purple" /><code>{w.signature.preview.slice(0, 48)}…</code></div>
          </div>
        </>
      );
    case 4:
      return (
        <>
          <p className="wt-say">The tower makes a fresh secret key for this one report, using <b>two</b> methods with the NOC's public keys. A thief would need <b>both</b> secrets.</p>
          <div className="secrets">
            <div className="wt-box wt-purple"><Atom size={18} /><small>ML-KEM-768 (new, quantum-safe)</small><b>capsule {fmt(w.mlkem.capsule_bytes)} B</b><ByteCloud hex={w.mlkem.capsule_preview} bytes={w.mlkem.capsule_bytes} tone="purple" /><span>secret <code>{w.mlkem.secret}</code></span></div>
            <div className="wt-box wt-blue"><KeyRound size={18} /><small>X25519 (today's method)</small><b>public part 32 B</b><code className="tiny">{w.x25519.ephemeral_hex.slice(0, 32)}…</code><span>secret <code>{w.x25519.secret}</code></span></div>
            <div className="mix"><ArrowDown /><b>HKDF mixes both</b><ArrowDown /></div>
            <div className="wt-box wt-green key-box"><Lock size={20} /><small>AES-256 key for this report</small><b><code>{w.key}</code> (32 bytes, never sent)</b></div>
          </div>
        </>
      );
    case 5:
      return (
        <>
          <p className="wt-say"><b>AES-256-GCM</b> scrambles every byte of the report and signature with that key. Here is each value before and after; these are the real bytes that travel. The last value is the <b>tag</b>: a seal that breaks if any byte changes.</p>
          <div className="cipher-table">
            <div className="ct-head"><span>Value</span><span>Plain bytes</span><span /><span>Encrypted bytes on the cable</span></div>
            {w.values.map((v, i) => (
              <div className="ct-row" key={v.name} style={{ "--i": i }}>
                <span><b>{LABELS[v.name]}</b><code>{v.plain}</code></span>
                <code className="plain-hex">{v.plain_hex}</code>
                <ArrowRight size={14} />
                <Scramble text={v.cipher_hex} delay={i * 120} />
              </div>
            ))}
            <div className="ct-row tag-row"><span><b>AES-GCM tag</b><small>the seal</small></span><span /><Lock size={14} /><Scramble text={w.tag} delay={1000} className="tag-hex" /></div>
          </div>
        </>
      );
    case 6:
      return (
        <>
          <p className="wt-say">Everything is packed into one envelope of <b>{fmt(w.envelope.bytes)} bytes</b>. This is all a spy on the cable can see:</p>
          <EnvelopeMap parts={w.envelope.parts} />
          <div className="spy">
            <div><small><Eye size={13} /> Before (readable)</small><code>{w.ciphertext.plain_preview.match(/.{1,2}/g).map((h) => { const c = parseInt(h, 16); return c >= 32 && c < 127 ? String.fromCharCode(c) : "·"; }).join("")}</code></div>
            <div><small><Eye size={13} /> On the cable (what the spy sees)</small><code className="noise">{w.ciphertext.preview.match(/.{1,2}/g).map((h) => { const c = parseInt(h, 16); return c >= 33 && c < 127 ? String.fromCharCode(c) : "▒"; }).join("")}</code></div>
          </div>
        </>
      );
    default:
      return (
        <>
          <p className="wt-say">The NOC uses its two <b>private</b> keys to rebuild the same AES key, opens the envelope, checks the seal, the tower's signature and the report number. Real result on this computer:</p>
          <ul className="open-checks">
            {w.opened.checks.map((c, i) => (
              <li key={c.check} className={c.ok ? "ok" : "bad"} style={{ "--i": i }}>{c.ok ? <Check size={15} /> : <X size={15} />}<b>{c.check}</b><span>{c.algorithm}</span><em>{fmt(c.ms, 2)} ms</em></li>
            ))}
          </ul>
          <div className={`opened ${w.opened.accepted ? "ok" : "bad"}`}>{w.opened.accepted ? <ShieldCheck size={20} /> : <TriangleAlert size={20} />}{w.opened.accepted ? "Report accepted: the values are exactly what the tower measured." : "Report refused."}</div>
          <Timings t={w.timings_ms} />
        </>
      );
  }
}

function Timings({ t }) {
  const rows = [["Fingerprint", t.hash], ["Sign", t.sign], ["ML-KEM", t.mlkem], ["X25519", t.x25519], ["HKDF", t.hkdf], ["AES-GCM", t.aes], ["NOC opens + checks", t.open]];
  const max = Math.max(...rows.map((r) => r[1]), 0.001);
  return (
    <div className="timings">
      <small>Time for each step on this computer (milliseconds)</small>
      {rows.map(([name, ms]) => <div key={name}><span>{name}</span><i style={{ width: `${(ms / max) * 100}%` }} /><b>{fmt(ms, 3)}</b></div>)}
    </div>
  );
}

function EncryptionWalkthrough({ towers }) {
  const [tower, setTower] = useState("tokyo");
  const [w, setW] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const chips = useRef(null);
  const load = async (id = tower) => {
    setBusy(true); setError("");
    try { setW(await api("/api/lab/encrypt", { method: "POST", body: { tower_id: id } })); setStep(0); } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!playing) return undefined;
    const timer = setTimeout(() => { if (step < STEPS.length - 1) setStep(step + 1); else setPlaying(false); }, 3200);
    return () => clearTimeout(timer);
  }, [playing, step]);
  useEffect(() => { chips.current?.children[step]?.scrollIntoView?.({ block: "nearest", inline: "center", behavior: "smooth" }); }, [step]);
  const Icon = STEPS[step].icon;
  return (
    <section className="panel walkthrough">
      <header className="wt-head">
        <div>
          <span className="eyebrow">REAL BYTES · ML-DSA-65 · ML-KEM-768 + X25519 · AES-256-GCM</span>
          <h2><Lock size={20} /> How a report is locked, step by step</h2>
        </div>
        <div className="wt-controls">
          <select value={tower} onChange={(e) => { setTower(e.target.value); load(e.target.value); }} aria-label="Tower">
            {(towers || [{ id: "tokyo", name: "Tokyo" }]).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          <button type="button" className="ghost" onClick={() => load()} disabled={busy}><RefreshCw size={14} className={busy ? "spin" : ""} /> Lock a new report</button>
          <button type="button" className="primary" onClick={() => { if (step === STEPS.length - 1) setStep(0); setPlaying(!playing); }} disabled={!w}>{playing ? <><Pause size={14} /> Pause</> : <><Play size={14} /> Play all steps</>}</button>
        </div>
      </header>
      {error && <p className="error">{error}</p>}
      <ol className="wt-steps" ref={chips}>
        {STEPS.map((s, i) => {
          const StepIcon = s.icon;
          return (
            <li key={s.title}>
              <button type="button" className={`${i === step ? "active" : ""} ${i < step ? "done" : ""}`} onClick={() => { setPlaying(false); setStep(i); }}>
                <span>{i < step ? <Check size={14} /> : <StepIcon size={14} />}</span><small>{i + 1}</small>{s.title}
              </button>
            </li>
          );
        })}
      </ol>
      <div className="wt-progress"><i style={{ width: `${((step + 1) / STEPS.length) * 100}%` }} /></div>
      {w ? (
        <div className="wt-card" key={`${step}-${w.hash.hex}`}>
          <h3><span><Icon size={18} /></span> {step + 1}. {STEPS[step].title}</h3>
          <StepBody step={step} w={w} />
          <div className="wt-nav">
            <button type="button" className="ghost" disabled={step === 0} onClick={() => { setPlaying(false); setStep(step - 1); }}><ChevronLeft size={15} /> Back</button>
            <button type="button" className="primary" disabled={step === STEPS.length - 1} onClick={() => { setPlaying(false); setStep(step + 1); }}>Next <ChevronRight size={15} /></button>
          </div>
        </div>
      ) : <p className="note">{busy ? "Locking a report…" : ""}</p>}
    </section>
  );
}

/* ---------- how strong is each shield ---------- */
const SCORES = {
  ddos: {
    rows: [
      { shield: "Rate limit per address", odds: "Each unknown address: 1 request per second. All unknown addresses together: 40 per second.", rule: true },
      { shield: "Own lane for towers", odds: "Registered towers skip the queue, so their reports never wait behind fakes.", rule: true },
      { shield: "Quick format check", odds: "Junk is dropped in microseconds, before any crypto work.", rule: true },
      { shield: "PQC check (AES-GCM tag)", odds: "A fake envelope passes with a chance of 1 in 3.4 × 10³⁸.", bits: 128, qsafe: true },
    ],
    weak: "A flood bigger than the network link itself must be stopped before it reaches the NOC, by the internet provider (scrubbing). The lab protects the server, not the cable.",
  },
  tamper: {
    rows: [
      { shield: "AES-256-GCM tag", odds: "A changed byte goes unnoticed with a chance of 1 in 3.4 × 10³⁸ per try.", bits: 128, qsafe: true },
      { shield: "ML-DSA-65 signature", odds: "Forging it is as hard as breaking AES-192 (NIST security level 3).", bits: 192, qsafe: true },
      { shield: "SHA3-256 fingerprint", odds: "Finding another report with the same fingerprint takes about 2¹²⁸ tries.", bits: 128, qsafe: true },
    ],
    weak: "If a tower itself is hacked, it can sign false values. Signatures prove who sent a report, not that the tower is honest.",
  },
  replay: {
    rows: [
      { shield: "Signed report number", odds: "Every repeat is caught (100%), because the number is inside the signature.", rule: true },
      { shield: "5-minute time window", odds: "Reports older than 5 minutes are refused, even if the number looks new.", rule: true },
      { shield: "ML-DSA-65 signature", odds: "The number and time cannot be changed without breaking the signature.", bits: 192, qsafe: true },
    ],
    weak: "The last report number is kept in memory. A real system stores it, so a restart cannot reset it.",
  },
  impersonate: {
    rows: [
      { shield: "Ed25519 (used today, for comparison)", odds: "A large quantum computer running Shor's algorithm could forge it.", bits: 0, qsafe: false },
      { shield: "ML-DSA-65 signature", odds: "Forging needs the tower's private key. No known attack, also with quantum computers.", bits: 192, qsafe: true },
      { shield: "Key registry", odds: "Only the 4 registered towers have a key. Any other name is refused.", rule: true },
    ],
    weak: "In this demo all private keys sit on one computer. In a real network each key stays inside its own tower.",
  },
  harvest: {
    rows: [
      { shield: "X25519 alone (today)", odds: "Broken by Shor's algorithm on a large quantum computer. Recorded files open.", bits: 0, qsafe: false },
      { shield: "ML-KEM-768", odds: "NIST security level 3. No known quantum attack.", bits: 192, qsafe: true },
      { shield: "Hybrid: both together", odds: "Safe as long as at least ONE of the two holds.", bits: 192, qsafe: true },
    ],
    weak: "ML-KEM is new (2024). The hybrid design is the insurance: if a flaw is ever found in it, X25519 still protects against today's computers.",
  },
  downgrade: {
    rows: [
      { shield: "Hybrid-only policy", odds: "The old X25519-only format is refused every time (100%).", rule: true },
      { shield: "Both parts bound into the key", odds: "Removing the ML-KEM capsule breaks the AES-GCM tag.", bits: 128, qsafe: true },
    ],
    weak: "The policy is only as good as its rollout: every tower must be updated before the old format can be switched off everywhere.",
  },
  brute: {
    rows: [
      { shield: "Code length", odds: "31⁸ = 853 billion possible codes (about 40 bits). This is the weakest part.", bits: 40, qsafe: null },
      { shield: "Lock after 5 wrong codes", odds: "5 tries per minute: about 162,270 years to try half the codes.", rule: true },
      { shield: "scrypt (slow fingerprint)", odds: "About 37 ms per guess, even with a stolen code file: about 500 years per processor core.", rule: true },
    ],
    weak: "Short codes are fine with a lock, but not if the code file is stolen and attacked with many graphics cards. Real systems add longer passwords and a second factor.",
  },
  audit: {
    rows: [
      { shield: "ML-DSA-65 on every record", odds: "A changed record no longer fits its signature.", bits: 192, qsafe: true },
      { shield: "SHA3-256 chain", odds: "Each record holds the fingerprint of the one before; changing or removing one breaks the chain.", bits: 128, qsafe: true },
      { shield: "Signed record count", odds: "Deleting the newest record is caught too.", rule: true },
      { shield: "2-of-3 witness checkpoints (ML-DSA-87)", odds: "Even with the stolen system key, records under a checkpoint cannot be deleted.", bits: 256, qsafe: true },
    ],
    weak: "Records added after the latest witness checkpoint are protected only by the system key's signed count until the next checkpoint (one window). In this demo the witness keys sit on the same server; a real NOC would run each witness on its own machine.",
  },
  steal: {
    rows: [
      { shield: "2 of 3 different people", odds: "One stolen key or code gives 1 vote. The plan needs 2 votes from 2 different members.", rule: true },
      { shield: "ML-DSA-65 on every vote", odds: "A vote cannot be forged, copied to another incident or moved to another plan.", bits: 192, qsafe: true },
      { shield: "ML-DSA-87 root signs the group", odds: "Only the 3 keys the root signed are counted. The attacker's own key is ignored.", bits: 256, qsafe: true },
    ],
    weak: "If an attacker steals 2 of the 3 keys, they can approve. Keep each key on a separate device, and renew keys on a schedule. The 'one combined signature' picture is a simulation: no audited threshold ML-DSA library exists yet.",
  },
};

function Scorecard({ attackId }) {
  const score = SCORES[attackId];
  if (!score) return null;
  return (
    <div className="scorecard">
      <h3><ShieldCheck size={17} /> How strong is each shield?</h3>
      <div className="sc-scale"><span>0</span><span>64 bits: weak</span><span>128: strong today</span><span>192: NIST level 3</span><span>256</span></div>
      {score.rows.map((row, i) => (
        <div key={row.shield} className="sc-row" style={{ "--i": i }}>
          <div className="sc-name">
            <b>{row.shield}</b>
            {row.qsafe === true && <span className="qs qs-yes"><Atom size={11} /> quantum-safe</span>}
            {row.qsafe === false && <span className="qs qs-no"><Atom size={11} /> broken by quantum</span>}
            {row.rule && <span className="qs qs-rule"><Check size={11} /> rule, always applied</span>}
          </div>
          {row.bits != null ? (
            <div className="sc-bar"><i className={row.bits === 0 ? "zero" : row.bits < 64 ? "low" : "high"} style={{ width: `${Math.max(row.bits / 256, 0.015) * 100}%` }} /><b>{row.bits === 0 ? "0 bits against quantum" : `${row.bits} bits`}</b></div>
          ) : <div className="sc-bar rule"><i style={{ width: "100%" }} /><b>100% of cases</b></div>}
          <p>{row.odds}</p>
        </div>
      ))}
      <p className="sc-note"><b>Every extra bit doubles the work.</b> 128 bits means more tries than all computers on Earth could make before the Sun burns out.</p>
      <div className="weak"><TriangleAlert size={16} /><p><b>Honest weak point:</b> {score.weak}</p></div>
    </div>
  );
}

/* Simulation: how threshold ML-DSA would merge the votes into one standard signature. */
function ThresholdSim({ sizes, signed = ["noc_shift_manager", "rf_engineer"], members }) {
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => {
    if (!playing) return undefined;
    const timer = setInterval(() => setStep((s) => (s + 1) % 4), 1600);
    return () => clearInterval(timer);
  }, [playing]);
  const people = members || [
    { role: "noc_shift_manager", name: "Meera (shift manager)" },
    { role: "duty_engineer", name: "Arjun (duty engineer)" },
    { role: "rf_engineer", name: "Kavya (RF engineer)" },
  ];
  const list = sizes?.real_list?.bytes || 6618;
  const one = sizes?.threshold_sim?.bytes || 3309;
  const n25 = sizes?.freshet_n25 || { signers: 25, needed: 17, threshold_cert_bytes: 3357, list_cert_bytes: 56259 };
  const bars = [
    { label: "Today (real): a list of 2 signatures", bytes: list, tone: "tq-list" },
    { label: "Threshold ML-DSA: 1 combined signature", bytes: one, tone: "tq-one", sim: true },
    { label: `Large group, ${n25.needed} of ${n25.signers}: a list`, bytes: n25.list_cert_bytes, tone: "tq-list" },
    { label: `Large group, ${n25.needed} of ${n25.signers}: 1 combined signature`, bytes: n25.threshold_cert_bytes, tone: "tq-one", sim: true },
  ];
  const max = Math.max(...bars.map((b) => b.bytes));
  const captions = [
    "1. Each person holds only a SHARE of the group key. Nobody holds the whole key.",
    "2. Two people use their shares to sign the same plan fingerprint.",
    "3. The two partial signatures are combined.",
    "4. Out comes ONE normal ML-DSA-65 signature. Any standard FIPS 204 checker accepts it.",
  ];
  return (
    <div className="tq">
      <div className="tq-head">
        <span className="tq-sim">SIMULATION</span>
        <h3>Next step: merge the votes into one signature</h3>
        <button type="button" className="ghost small-btn" onClick={() => setPlaying(!playing)} aria-label={playing ? "Pause animation" : "Play animation"}>
          {playing ? <Pause size={13} /> : <Play size={13} />} {playing ? "Pause" : "Play"}
        </button>
      </div>
      <div className={`tq-stage tq-s${step}`} aria-live="polite">
        <div className="tq-people">
          {people.map((p) => {
            const on = signed.includes(p.role);
            return (
              <span key={p.role} className={`tq-person ${on ? "on" : "off"}`}>
                <KeyRound size={16} /><b>{p.name.split(" ")[0]}</b><small>share {people.indexOf(p) + 1} of 3</small>
                <i className="tq-partial">{on ? "partial signature" : "not needed"}</i>
              </span>
            );
          })}
        </div>
        <div className="tq-merge"><Shuffle size={18} /><small>combine</small></div>
        <div className="tq-result"><Fingerprint size={18} /><b>1 signature</b><small>{fmt(one)} bytes · ML-DSA-65</small></div>
      </div>
      <p className="tq-caption">{captions[step]}</p>
      <div className="tq-bars">
        {bars.map((b) => (
          <div key={b.label} className="tq-bar">
            <small>{b.label}{b.sim && <em> (simulated)</em>}</small>
            <div><i className={b.tone} style={{ width: `${Math.max(2, (100 * b.bytes) / max)}%` }} /><b>{fmt(b.bytes)} B</b></div>
          </div>
        ))}
      </div>
      <p className="tq-note"><TriangleAlert size={14} /> Threshold ML-DSA comes from research (the "Freshet" note on threshold ML-DSA). It is not in any audited library yet, so this picture and the large-group sizes ({n25.signers} signers, from that note) are simulated. Every vote check in the attack above is real.</p>
    </div>
  );
}

export { BitGrid, classicalParts, EncryptionWalkthrough, EnvelopeMap, hybridParts, Scorecard, ThresholdSim };
