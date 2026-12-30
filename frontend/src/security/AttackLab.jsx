import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity, AlertTriangle, ArrowRight, Atom, Check, ClipboardX, Clock, FileLock2, Fingerprint, Gauge,
  KeyRound, Lock, LockOpen, Pause, Play, Radio, RefreshCw, Repeat, Server, ShieldAlert, ShieldCheck,
  ShieldOff, Swords, TowerControl, UserX, Users, X, Zap,
} from "lucide-react";
import { api } from "../api.js";
import { fmt as fmtKpi, KPIS, learnedFor } from "../kpi.js";
import { BitGrid, classicalParts, EncryptionWalkthrough, EnvelopeMap, hybridParts, Scorecard, ThresholdSim } from "./LabVisuals.jsx";
import "./lab.css";

const KPI_INFO = Object.fromEntries(KPIS.map((kpi) => [kpi.key, { label: kpi.name, unit: kpi.unit }]));

const ATTACKS = [
  {
    id: "ddos", icon: Zap, name: "DDoS flood", short: "Thousands of fake requests per second",
    scenario: "A botnet of hacked cameras and routers floods the NOC gateway, so the real tower reports cannot get in and problems go unseen.",
    attack: "Every bot sends many fake KPI envelopes per second. Most are junk; some look exactly like real ones.",
    defence: "Rate limits drop floods at the edge, a quick format check drops junk, registered towers get their own lane, and only what is left gets the PQC check.",
    pqc: "PQC does not stop a flood by itself. It makes sure no fake file that slips through is ever believed.",
    tone: "red",
  },
  {
    id: "tamper", icon: ClipboardX, name: "Change a value", short: "Edit a KPI to hide a problem",
    scenario: "An attacker wants the NOC to think a broken tower is healthy, so nobody repairs it.",
    attack: "Change any of the 15 values in a report on its way to the NOC, in three different ways.",
    defence: "AES-256-GCM notices any changed byte. The ML-DSA-65 signature breaks if any value changes after the tower signed.",
    pqc: "ML-KEM-768 protects the key for AES-GCM; ML-DSA-65 is the tower's quantum-safe signature.",
    tone: "amber",
  },
  {
    id: "replay", icon: Repeat, name: "Replay", short: "Send an old, healthy report again",
    scenario: "The attacker recorded a healthy report from earlier and sends it again to cover a new problem.",
    attack: "Re-send a genuine, correctly signed and locked report a second time.",
    defence: "Each report carries a number and a time inside the signature. Used numbers and old reports are refused.",
    pqc: "Shows that crypto alone is not enough: the signed number makes the signature useful.",
    tone: "blue",
  },
  {
    id: "impersonate", icon: UserX, name: "Fake tower", short: "Pretend to be Tokyo",
    scenario: "The attacker builds their own report and claims it comes from a real tower.",
    attack: "Lock the report with the NOC's public key (anyone can) and sign it with the attacker's own ML-DSA key.",
    defence: "The NOC checks the signature only against the key registered for that tower.",
    pqc: "ML-DSA-65 signatures cannot be forged, even with a quantum computer.",
    tone: "purple",
  },
  {
    id: "harvest", icon: Atom, name: "Harvest now, decrypt later", short: "Record today, break it with a quantum computer",
    scenario: "A spy records the encrypted reports today and waits for a big quantum computer.",
    attack: "We give the attacker what Shor's algorithm would give: the X25519 secret. Then they try to open the files.",
    defence: "The hybrid lock also needs the ML-KEM-768 secret, which quantum computers are not known to break.",
    pqc: "This is the main reason for PQC: the old lock opens, the hybrid lock does not.",
    tone: "purple",
  },
  {
    id: "downgrade", icon: ShieldOff, name: "Downgrade", short: "Force the weaker, old lock",
    scenario: "Instead of breaking the new lock, the attacker tries to make the tower use the old one.",
    attack: "Send a classical X25519-only envelope, or cut the ML-KEM part out of a hybrid one.",
    defence: "The gateway accepts only the hybrid ML-KEM-768 + X25519 format. Removing a part breaks the AES-GCM tag.",
    pqc: "A strong lock is useless if it can be switched off. The policy keeps it on.",
    tone: "amber",
  },
  {
    id: "brute", icon: KeyRound, name: "Guess the code", short: "Try many approver codes",
    scenario: "The attacker wants to approve a dangerous plan by guessing a person's sign-in code.",
    attack: "Try many random codes, as fast as possible.",
    defence: "Codes are stored as slow scrypt fingerprints. After 5 wrong codes the role is locked for 60 seconds.",
    pqc: "Approvals are then signed with ML-DSA-65, so a decision cannot be faked later either.",
    tone: "red",
  },
  {
    id: "steal", icon: Users, name: "Steal an approver's key", short: "One stolen key tries to approve",
    scenario: "The attacker steals one engineer's laptop with their signing key and code, and wants to approve a dangerous plan on a high-severity incident.",
    attack: "Approve with the stolen key alone, vote twice, add a vote from their own key, reuse an old vote, or swap the plan.",
    defence: "High-severity plans need signed votes from 2 of 3 different people. Only keys in the group list signed by the ML-DSA-87 root count, and each vote is tied to one incident and one plan.",
    pqc: "Idea from threshold ML-DSA research: no single key can approve. Votes are real ML-DSA-65; merging them into one signature is shown as a simulation.",
    tone: "purple",
  },
  {
    id: "audit", icon: FileLock2, name: "Rewrite history", short: "Change or delete an audit record",
    scenario: "After a bad decision, someone wants to change who approved it.",
    attack: "Change one record and delete the newest record in a copy of the audit trail.",
    defence: "Every record is signed and holds the SHA3-256 fingerprint of the one before; the record count is signed too.",
    pqc: "The signatures are ML-DSA-65, so they stay valid against future quantum computers.",
    tone: "blue",
  },
];

const GATES = [
  { id: "Rate limit", icon: Gauge, sub: "too many?" },
  { id: "Quick check", icon: Activity, sub: "right format?" },
  { id: "Open the lock", icon: Lock, sub: "ML-KEM + AES-GCM" },
  { id: "Check the signature", icon: Fingerprint, sub: "ML-DSA-65" },
  { id: "Check it is new", icon: Clock, sub: "number + time" },
];

const fmt = (value, digits = 0) => (Number.isFinite(value) ? value.toLocaleString("en-IN", { maximumFractionDigits: digits }) : "—");

function useLab(path) {
  const [state, setState] = useState({ busy: false, data: null, error: "", runId: 0 });
  const run = async (body) => {
    setState((s) => ({ ...s, busy: true, error: "" }));
    try {
      const data = await api(path, { method: "POST", body: body || {} });
      setState((s) => ({ busy: false, data, error: "", runId: s.runId + 1 }));
    } catch (err) {
      setState((s) => ({ ...s, busy: false, error: err.message }));
    }
  };
  return { ...state, run };
}

function StartButton({ busy, onClick, label = "Start attack" }) {
  return (
    <button type="button" className="lab-start" disabled={busy} onClick={onClick}>
      {busy ? <RefreshCw size={16} className="spin" /> : <Swords size={16} />} {busy ? "Attacking…" : label}
    </button>
  );
}

// One packet travelling through the gates; it stops at the gate that blocked it.
function GateRail({ checks, delay = 0, withRate = false }) {
  const byName = Object.fromEntries((checks || []).map((c) => [c.check, c]));
  const gates = GATES.filter((g) => withRate || g.id !== "Rate limit");
  const blockedAt = gates.findIndex((g) => byName[g.id] && !byName[g.id].ok);
  const reached = blockedAt === -1 ? gates.length : blockedAt;
  return (
    <div className="rail" style={{ "--d": `${delay}ms` }}>
      <span className="rail-src"><Radio size={14} /></span>
      {gates.map((gate, i) => {
        const check = byName[gate.id];
        const state = !check ? "skip" : check.ok ? "pass" : "fail";
        const Icon = gate.icon;
        return (
          <span key={gate.id} className={`gate gate-${state}`} style={{ "--i": i }} title={check?.detail || "not reached"}>
            <i className="gate-line" />
            <span className="gate-box"><Icon size={14} />{state === "pass" && <Check size={11} className="gate-mark" />}{state === "fail" && <X size={11} className="gate-mark" />}</span>
            <small>{gate.id}<em>{gate.sub}</em></small>
          </span>
        );
      })}
      {blockedAt === -1 && <i className="gate-line" style={{ "--i": gates.length }} />}
      <span className={`rail-end ${blockedAt === -1 ? "end-ok" : "end-bad"}`} style={{ "--i": reached }}>
        {blockedAt === -1 ? <><ShieldCheck size={15} /> Accepted</> : <><ShieldAlert size={15} /> Blocked</>}
      </span>
    </div>
  );
}

function Tag({ accepted, at }) {
  return accepted
    ? <span className="lab-tag tag-pass"><Check size={13} /> Accepted</span>
    : <span className="lab-tag tag-stop"><ShieldCheck size={13} /> Stopped at: {at}</span>;
}

function CheckList({ checks }) {
  return (
    <ol className="checklist">
      {checks.map((c) => (
        <li key={c.check} className={c.ok ? "ck-ok" : "ck-bad"}>
          {c.ok ? <Check size={14} /> : <X size={14} />}
          <div><b>{c.check}</b> <span className="algo">{c.algorithm}</span><p>{c.detail}</p></div>
          <small>{fmt(c.ms, 2)} ms</small>
        </li>
      ))}
    </ol>
  );
}

function Attempt({ attempt, index, children }) {
  const [open, setOpen] = useState(false);
  return (
    <article className={`attempt ${attempt.accepted ? "attempt-ok" : "attempt-bad"}`} style={{ "--d": `${index * 450}ms` }}>
      <header>
        <span className="attempt-n">{index + 1}</span>
        <div><h4>{attempt.title}</h4>{attempt.how && <p>{attempt.how}</p>}</div>
        <Tag accepted={attempt.accepted} at={attempt.blocked_by} />
      </header>
      <GateRail checks={attempt.checks} delay={index * 450} />
      {children}
      <button type="button" className="link small" onClick={() => setOpen(!open)}>{open ? "Hide" : "Show"} every check and its time</button>
      {open && <CheckList checks={attempt.checks} />}
    </article>
  );
}

function TowerSelect({ towers, value, onChange }) {
  return (
    <label className="field">
      <span>Tower</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {(towers || [{ id: "tokyo", name: "Tokyo" }]).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
      </select>
    </label>
  );
}

function Health({ health, label }) {
  if (!health) return null;
  return (
    <div className={`health h-${health.severity}`}>
      <small>{label}</small>
      <b>{health.severity === "healthy" ? "Healthy" : `${health.severity} problem`}</b>
      <span>{health.problems.length ? health.problems.join(", ") : "no rule broken"}</span>
    </div>
  );
}

function ErrorLine({ error }) {
  return error ? <p className="error">{error}</p> : null;
}

/* ---------------- DDoS ---------------- */
const TICK_MS = 70;

function sampleFates(tick, protectedMode) {
  const fates = protectedMode
    ? [["rate", tick.rate_limited], ["quick", tick.quick_dropped], ["crypto", tick.crypto_rejected]]
    : [["overload", tick.overloaded], ["server", tick.crypto_rejected]];
  const total = fates.reduce((sum, [, n]) => sum + n, 0);
  if (!total) return [];
  const picks = [];
  fates.forEach(([fate, n]) => { if (n > 0) picks.push(fate); }); // every kind at least once
  const extra = Math.min(16, Math.ceil(tick.bot_sent / 40));
  for (let i = 0; i < extra; i += 1) {
    let r = Math.random() * total;
    for (const [fate, n] of fates) { r -= n; if (r <= 0) { picks.push(fate); break; } }
  }
  return picks;
}

function FloodCanvas({ result, mode, runKey, onTick }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !result) return undefined;
    const data = result[mode];
    const protectedMode = mode === "protected";
    const ctx = canvas.getContext("2d");
    let width = 0; let height = 0;
    const resize = () => {
      const ratio = window.devicePixelRatio || 1;
      width = canvas.clientWidth; height = canvas.clientHeight;
      canvas.width = width * ratio; canvas.height = height * ratio;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const geo = () => ({
      walls: [0.36, 0.5, 0.64].map((f) => f * width),
      server: [0.8 * width, 0.97 * width],
      towersY: [0.2, 0.4, 0.6, 0.8].map((f) => f * height),
    });
    let particles = [];
    let spawned = 0;
    let shown = -1;
    let frame;
    const start = performance.now();
    const ticks = data.ticks;

    const spawn = (index) => {
      const g = geo();
      const tick = ticks[index];
      sampleFates(tick, protectedMode).forEach((fate) => {
        const stop = { rate: g.walls[0], quick: g.walls[1], crypto: g.walls[2], overload: g.server[0] - 4, server: g.server[0] + 30 }[fate];
        particles.push({ x: Math.random() * width * 0.12, y: 14 + Math.random() * (height - 28), stop, kind: "bot", fate, life: 1, born: performance.now() + Math.random() * TICK_MS });
      });
      for (let t = 0; t < tick.tower_sent; t += 1) {
        const lost = t < tick.tower_lost;
        particles.push({ x: width * 0.07, y: g.towersY[t % 4], stop: lost ? g.server[0] - 4 : g.server[0] + 52, kind: "tower", fate: lost ? "lost" : "ok", life: 1, born: performance.now() });
      }
    };

    const draw = () => {
      const now = performance.now(); // the frame time can be a little earlier than `start`
      const g = geo();
      const current = Math.max(0, Math.min(ticks.length - 1, Math.floor((now - start) / TICK_MS)));
      while (spawned <= current && spawned < ticks.length) { spawn(spawned); spawned += 1; }
      if (current !== shown) { shown = current; onTick(current); }
      ctx.clearRect(0, 0, width, height);
      // walls
      const names = width < 640 ? ["Rate", "Quick", "PQC"] : ["Rate limit", "Quick check", "PQC check"];
      names.forEach((name, i) => {
        const x = g.walls[i];
        ctx.save();
        if (protectedMode) {
          const glow = ctx.createLinearGradient(x - 10, 0, x + 10, 0);
          glow.addColorStop(0, "#5ae6c100"); glow.addColorStop(0.5, i === 2 ? "#a78bfa66" : "#5ae6c155"); glow.addColorStop(1, "#5ae6c100");
          ctx.fillStyle = glow; ctx.fillRect(x - 10, 18, 20, height - 26);
          ctx.fillStyle = i === 2 ? "#a78bfa" : "#5ae6c1"; ctx.fillRect(x - 1.5, 18, 3, height - 26);
        } else {
          ctx.setLineDash([4, 5]); ctx.strokeStyle = "#ffffff30"; ctx.beginPath(); ctx.moveTo(x, 18); ctx.lineTo(x, height - 8); ctx.stroke();
        }
        ctx.restore();
        ctx.fillStyle = protectedMode ? "#d6fff3" : "#7f8ea3";
        ctx.font = "600 11px 'DM Sans', sans-serif"; ctx.textAlign = "center";
        ctx.fillText(name, x, 12);
        if (!protectedMode) { ctx.fillStyle = "#ff8a7a"; ctx.fillText("OFF", x, height - 2 > 30 ? 26 : 12); }
      });
      // server and queue
      const [sx, ex] = g.server;
      const tick = ticks[current];
      const fill = Math.min(1, tick.queue / result.queue_limit);
      ctx.fillStyle = "#132840"; ctx.strokeStyle = fill > 0.8 ? "#ff6b5e" : "#3d5a7a"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.roundRect(sx, 20, ex - sx, height - 30, 10); ctx.fill(); ctx.stroke();
      ctx.fillStyle = fill > 0.8 ? "#ff6b5e55" : "#5ae6c133";
      ctx.fillRect(sx + 4, height - 14 - (height - 38) * fill, ex - sx - 8, (height - 38) * fill);
      ctx.fillStyle = "#e8f0fa"; ctx.textAlign = "center"; ctx.font = "700 12px 'Space Grotesk', sans-serif";
      ctx.fillText("NOC", (sx + ex) / 2, 40);
      ctx.font = "500 10px 'DM Sans', sans-serif"; ctx.fillStyle = "#9fb3c8";
      ctx.fillText(width < 640 ? `${tick.queue}/${result.queue_limit}` : `queue ${tick.queue}/${result.queue_limit}`, (sx + ex) / 2, 54);
      // tower sources
      g.towersY.forEach((y, i) => {
        ctx.fillStyle = "#103a2f"; ctx.strokeStyle = "#2fbf8f"; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.roundRect(width * 0.035, y - 9, 22, 18, 4); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#bff5e3"; ctx.font = "700 9px 'DM Sans', sans-serif"; ctx.fillText(`T${i + 1}`, width * 0.035 + 11, y + 3);
      });
      // particles
      particles = particles.filter((p) => p.life > 0);
      particles.forEach((p) => {
        if (now < p.born) return;
        const speed = (p.kind === "tower" ? 0.32 : 0.42) * width / 1000 * 16;
        if (p.x < p.stop) p.x = Math.min(p.stop, p.x + (reduced ? speed * 4 : speed));
        else p.life -= p.fate === "ok" ? 0.03 : 0.06;
        const dead = p.x >= p.stop && !["ok", "server"].includes(p.fate);
        const r = p.kind === "tower" ? 5 : 2.6;
        ctx.globalAlpha = Math.max(0, p.life);
        if (dead) {
          ctx.strokeStyle = p.fate === "lost" ? "#ffcf5c" : "#ff6b5e"; ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.arc(p.x, p.y, r + (1 - p.life) * 12, 0, Math.PI * 2); ctx.stroke();
        }
        ctx.fillStyle = p.kind === "tower" ? (p.fate === "lost" ? "#ffcf5c" : "#2fe0a5") : "#ff5d5d";
        ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
        if (p.kind === "tower") { ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.2; ctx.stroke(); }
        ctx.globalAlpha = 1;
      });
      if (spawned < ticks.length || particles.length) frame = requestAnimationFrame(draw);
      else onTick(ticks.length - 1, true);
    };
    frame = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(frame); observer.disconnect(); };
  }, [result, mode, runKey]); // eslint-disable-line react-hooks/exhaustive-deps
  return <canvas ref={ref} className="flood-canvas" aria-label="Animation of the flood: red dots are attack requests, green dots are tower reports" />;
}

function sumTicks(ticks, upTo) {
  const total = { bot_sent: 0, tower_sent: 0, rate_limited: 0, quick_dropped: 0, crypto_rejected: 0, overloaded: 0, accepted: 0, tower_lost: 0 };
  for (let i = 0; i <= upTo && i < ticks.length; i += 1) Object.keys(total).forEach((k) => { total[k] += ticks[i][k]; });
  return total;
}

function FloodChart({ ticks, upTo, protectedMode }) {
  const max = Math.max(...ticks.map((t) => t.bot_sent + t.tower_sent), 1);
  const parts = protectedMode
    ? [["rate_limited", "#f59e0b"], ["quick_dropped", "#facc15"], ["crypto_rejected", "#a78bfa"], ["accepted", "#2fe0a5"]]
    : [["overloaded", "#ff5d5d"], ["crypto_rejected", "#7f8ea3"], ["accepted", "#2fe0a5"]];
  return (
    <svg className="flood-chart" viewBox="0 0 400 70" preserveAspectRatio="none" aria-hidden="true">
      {ticks.slice(0, upTo + 1).map((t, i) => {
        let y = 70;
        return parts.map(([key, color]) => {
          const h = (t[key] / max) * 66;
          y -= h;
          return h > 0 ? <rect key={`${i}${key}`} x={i * 4} y={y} width="3.2" height={Math.max(h, key === "accepted" ? 3 : 0)} fill={color} /> : null;
        });
      })}
    </svg>
  );
}

function DdosLab() {
  const lab = useLab("/api/lab/ddos");
  const [bots, setBots] = useState(500);
  const [rate, setRate] = useState(10);
  const [mode, setMode] = useState("unprotected");
  const [tick, setTick] = useState(-1);
  const [done, setDone] = useState(false);
  const [replayKey, setReplayKey] = useState(0);
  const result = lab.data;
  useEffect(() => { if (result) { setMode("unprotected"); setTick(-1); setDone(false); } }, [lab.runId]); // eslint-disable-line react-hooks/exhaustive-deps
  const onTick = (index, finished) => { setTick(index); if (finished) setDone(true); };
  const show = (next) => { setMode(next); setTick(-1); setDone(false); setReplayKey((k) => k + 1); };
  const data = result?.[mode];
  const live = data && tick >= 0 ? sumTicks(data.ticks, tick) : null;
  const log = data ? data.log.filter((entry) => entry.t <= (tick + 1) * result.tick) : [];
  const perSecond = bots * rate;

  return (
    <div className="lab-body">
      <div className="lab-controls">
        <label className="field grow">
          <span>Bots <b>{fmt(bots)}</b></span>
          <input type="range" min="10" max="2000" step="10" value={bots} onChange={(e) => setBots(Number(e.target.value))} />
        </label>
        <label className="field grow">
          <span>Requests per bot per second <b>{rate}</b></span>
          <input type="range" min="1" max="20" value={rate} onChange={(e) => setRate(Number(e.target.value))} />
        </label>
        <div className="flood-size"><small>Attack size</small><b>{fmt(perSecond)}</b><span>requests / second</span></div>
        <StartButton busy={lab.busy} onClick={() => lab.run({ bots, rate_per_bot: rate })} label="Start DDoS attack" />
      </div>
      <ErrorLine error={lab.error} />
      {!result && <p className="note">The flood runs twice on the same random traffic: first with the shields <b>off</b>, then <b>on</b>. The server can serve {fmt(250)} requests per second, like a small edge server.</p>}
      {result && (
        <>
          <div className="flood-tabs" role="tablist">
            <button type="button" role="tab" aria-selected={mode === "unprotected"} className={mode === "unprotected" ? "active off" : ""} onClick={() => show("unprotected")}><ShieldOff size={15} /> 1. Shields off</button>
            <button type="button" role="tab" aria-selected={mode === "protected"} className={mode === "protected" ? "active on" : ""} onClick={() => show("protected")}><ShieldCheck size={15} /> 2. Shields on</button>
            <button type="button" className="replay" onClick={() => show(mode)}><Play size={14} /> Replay</button>
          </div>
          <div className={`flood-stage ${mode}`}>
            <div className="flood-legend">
              <span><i className="lg-bot" /> attack request (sample)</span>
              <span><i className="lg-tower" /> real tower report</span>
              <span><i className="lg-lost" /> report lost</span>
              <span className="t">t = {fmt(Math.max(tick + 1, 0) * result.tick, 1)} s / {result.seconds} s</span>
            </div>
            <FloodCanvas result={result} mode={mode} runKey={`${lab.runId}-${replayKey}`} onTick={onTick} />
            <FloodChart ticks={data.ticks} upTo={tick} protectedMode={mode === "protected"} />
          </div>
          <div className="flood-stats">
            <Stat label="Attack requests" value={live?.bot_sent} tone="red" />
            {mode === "protected" ? (
              <>
                <Stat label="Stopped by rate limit" value={live?.rate_limited} tone="amber" sub="at the edge, no crypto" />
                <Stat label="Stopped by quick check" value={live?.quick_dropped} tone="yellow" sub="junk bytes" />
                <Stat label="Refused by PQC check" value={live?.crypto_rejected} tone="purple" sub="AES-GCM tag wrong" />
              </>
            ) : (
              <>
                <Stat label="Dropped: server full" value={live?.overloaded} tone="red" sub={`queue max ${result.queue_limit}`} />
                <Stat label="Server busy with fakes" value={live?.crypto_rejected} tone="grey" sub="wasted work" />
              </>
            )}
            <Stat label="Tower reports delivered" value={live ? `${live.accepted} / ${live.tower_sent}` : null} tone="green" sub={live?.tower_lost ? `${live.tower_lost} lost` : "none lost"} />
          </div>
          <div className="flood-bottom">
            <LogTerminal log={log} total={data.log.length} mode={mode} />
            {done && mode === "unprotected" && (
              <div className="flood-next">
                <AlertTriangle size={20} />
                <div><b>Only {result.unprotected.tower_delivery}% of tower reports got through.</b> The server spent its time on fakes. Now switch the shields on.</div>
                <button type="button" className="lab-start small" onClick={() => show("protected")}><ShieldCheck size={15} /> Shields on</button>
              </div>
            )}
          </div>
          {(done || mode === "protected") && <FloodSummary result={result} />}
        </>
      )}
    </div>
  );
}

function LogTerminal({ log, total, mode }) {
  const box = useRef(null);
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, [log.length]);
  return (
    <div className="terminal">
      <header><i /><i /><i /><span>noc-gateway.log · shields {mode === "protected" ? "on" : "off"}</span><em>{log.length} / {total} lines</em></header>
      <ul ref={box}>
        {log.length === 0 && <li className="log-wait">$ waiting for traffic…</li>}
        {log.map((entry, i) => <li key={`${entry.t}-${i}`} className={`log-${entry.kind}`}><code>[{fmt(entry.t, 1).padStart(4, " ")}s]</code> {entry.text}</li>)}
        <li className="cursor">▋</li>
      </ul>
    </div>
  );
}

function Stat({ label, value, sub, tone }) {
  return (
    <div className={`stat stat-${tone}`}>
      <small>{label}</small>
      <b>{typeof value === "number" ? (value >= 1e9 ? `${fmt(value / 1e9)} billion` : fmt(value)) : value ?? "—"}</b>
      {sub && <span>{sub}</span>}
    </div>
  );
}

function FloodSummary({ result }) {
  const rows = [
    ["Tower reports delivered", `${result.unprotected.tower_delivery}%`, `${result.protected.tower_delivery}%`],
    ["Average wait of a tower report", result.unprotected.tower_delay_ms == null ? "—" : `${fmt(result.unprotected.tower_delay_ms)} ms`, `${fmt(result.protected.tower_delay_ms)} ms`],
    ["Requests that reached the server", fmt(result.unprotected.totals.real_checks), fmt(result.protected.totals.real_checks)],
    ["Fake files believed", "0", "0"],
  ];
  return (
    <div className="compare">
      <h4>Result of the same {fmt(result.bots * result.rate_per_bot * result.seconds)} attack requests</h4>
      <div className="compare-grid">
        <span />
        <b className="c-off"><ShieldOff size={14} /> Shields off</b>
        <b className="c-on"><ShieldCheck size={14} /> Shields on</b>
        {rows.map(([label, off, on]) => (
          <div className="compare-row" key={label}><span>{label}</span><b className="c-off">{off}</b><b className="c-on">{on}</b></div>
        ))}
      </div>
      <p className="small">
        <b>How it works:</b> each unknown address may send {result.limits.per_address} request per second and all unknown addresses together {result.limits.all_unknown}.
        Registered towers get their own lane ({result.limits.per_tower} per second each) and go first. Even with shields off, <b>no fake file was believed</b>:
        the PQC checks refused every one. But a flood does not need to be believed; it only needs to keep the real reports out. That is why the cheap shields come <b>before</b> the expensive PQC check.
        The server ran {fmt(result.protected.totals.real_checks)} real ML-KEM / AES-GCM / ML-DSA checks in {fmt(result.protected.real_crypto_ms, 1)} ms with shields on.
      </p>
    </div>
  );
}

/* ---------------- value tampering ---------------- */
function TamperLab({ towers }) {
  const lab = useLab("/api/lab/tamper");
  const [tower, setTower] = useState("tokyo");
  const [parameter, setParameter] = useState("Download");
  const current = towers?.find((t) => t.id === tower)?.kpis;
  const [value, setValue] = useState(700);
  const [more, setMore] = useState([]); // further values: [{ key, value }]
  const normal = (p) => Number(fmtKpi(p, learnedFor(p)?.normal ?? 0)); // what a normal location would report
  const pick = (p) => {
    setParameter(p);
    setValue(normal(p));
    setMore((rows) => rows.filter((row) => row.key !== p));
  };
  const pickTower = (id) => {
    setTower(id);
    setMore([]);
  };
  const free = Object.keys(KPI_INFO).filter((k) => k !== parameter && !more.some((row) => row.key === k));
  const problemKeys = towers?.find((t) => t.id === tower)?.problem_keys || [];
  const editRow = (i, change) => setMore((rows) => rows.map((row, n) => (n === i ? { ...row, ...change } : row)));
  const hideAll = () => {
    const [first, ...rest] = problemKeys;
    setParameter(first);
    setValue(normal(first));
    setMore(rest.map((key) => ({ key, value: normal(key) })));
  };
  const start = () => lab.run({
    tower_id: tower, parameter, value: Number(value),
    more: Object.fromEntries(more.map((row) => [row.key, Number(row.value)])),
  });
  const r = lab.data;
  const hidden = r ? r.health_before.problems.filter((p) => !r.health_after.problems.includes(p)) : [];
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <TowerSelect towers={towers} value={tower} onChange={pickTower} />
        <label className="field">
          <span>Value to change</span>
          <select value={parameter} onChange={(e) => pick(e.target.value)}>
            {Object.entries(KPI_INFO).map(([k, info]) => <option key={k} value={k}>{info.label} ({k})</option>)}
          </select>
        </label>
        <div className="field change-to">
          <span>Real value → attacker's value</span>
          <div>
            <b className="real-v">{current ? fmt(current[parameter], 2) : "…"}</b>
            <ArrowRight size={15} />
            <input type="number" step="any" value={value} onChange={(e) => setValue(e.target.value)} aria-label="Attacker's value" />
            <small>{KPI_INFO[parameter].unit}</small>
          </div>
        </div>
        <StartButton busy={lab.busy} onClick={start} />
        <div className="more-values">
          {more.map((row, i) => (
            <div className="more-row" key={row.key}>
              <select value={row.key} aria-label={`Further value ${i + 1}`} onChange={(e) => editRow(i, { key: e.target.value, value: normal(e.target.value) })}>
                {Object.entries(KPI_INFO).filter(([k]) => k === row.key || free.includes(k)).map(([k, info]) => <option key={k} value={k}>{info.label} ({k})</option>)}
              </select>
              <b className="real-v">{current ? fmt(current[row.key], 2) : "…"}</b>
              <ArrowRight size={15} />
              <input type="number" step="any" value={row.value} onChange={(e) => editRow(i, { value: e.target.value })} aria-label={`Attacker's value for ${KPI_INFO[row.key].label}`} />
              <small>{KPI_INFO[row.key].unit}</small>
              <button type="button" className="more-btn" onClick={() => setMore((rows) => rows.filter((_, n) => n !== i))} aria-label={`Remove ${KPI_INFO[row.key].label}`}>Remove</button>
            </div>
          ))}
          <div className="more-actions">
            <button type="button" className="more-btn" disabled={!free.length} onClick={() => setMore((rows) => [...rows, { key: free[0], value: normal(free[0]) }])}>+ Add another value</button>
            <button type="button" className="more-btn" disabled={!problemKeys.length} onClick={hideAll}>Fill in a healthy lie</button>
            <small>The second button sets every bad value to a normal one. Then press Start attack.</small>
          </div>
        </div>
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <div className="goal">
            <Health health={r.health_before} label={`${r.tower} really is`} />
            <div className="goal-arrow"><UserX size={18} /><span>attacker wants the NOC to see</span><ArrowRight size={18} /></div>
            <Health health={r.health_after} label={`with ${r.changes.map((c) => `${c.parameter} = ${fmt(c.after, 2)}`).join(", ")}`} />
          </div>
          {r.attempts.map((attempt, i) => (
            <Attempt key={attempt.id} attempt={attempt} index={i}>
              {attempt.id === "wire" && (
                <EnvelopeMap parts={hybridParts(r.envelope_bytes)} flip={r.flipped_at}
                  caption={<><Zap size={12} /> The changed byte, inside the encrypted {r.parameter} value. The AES-GCM tag at the end no longer fits.</>} />
              )}
              {attempt.hash_before && (
                <div className="hashes">
                  <span>SHA3-256 the tower signed <code>{attempt.hash_before}…</code></span>
                  <span>SHA3-256 after the change <code className="bad-hash">{attempt.hash_after}…</code></span>
                  <BitGrid a={attempt.hash_before} b={attempt.hash_after} label="in the fingerprint, so the old signature no longer fits" />
                </div>
              )}
            </Attempt>
          ))}
          <Verdict ok>
            Three attacks, three blocks. The NOC kept the real {r.changes.length > 1 ? "values" : "value"} <b>{r.changes.map((c) => `${c.parameter} = ${fmt(c.before, 2)}`).join(", ")}</b>
            {hidden.length ? <>, so {hidden.length > 1 ? "the problems" : "the problem"} “{hidden.join(", ")}” {hidden.length > 1 ? "were" : "was"} <b>not</b> hidden.</> : "."}
          </Verdict>
        </div>
      )}
    </div>
  );
}

function Verdict({ ok, children }) {
  return <div className={`lab-verdict ${ok ? "lv-ok" : "lv-bad"}`}>{ok ? <ShieldCheck size={22} /> : <AlertTriangle size={22} />}<p>{children}</p></div>;
}

/* ---------------- replay ---------------- */
function ReplayLab({ towers }) {
  const lab = useLab("/api/lab/replay");
  const [tower, setTower] = useState("tokyo");
  const r = lab.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <TowerSelect towers={towers} value={tower} onChange={setTower} />
        <StartButton busy={lab.busy} onClick={() => lab.run({ tower_id: tower })} />
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <ol className="story">
            {r.events.map((e, i) => (
              <li key={e.minute} className={`story-step ${e.who}`} style={{ "--d": `${i * 500}ms` }}>
                <span className="story-time">minute {e.minute}</span>
                <div className="story-card">
                  <header>
                    {e.who === "attacker" ? <UserX size={16} /> : <TowerControl size={16} />}
                    <b>{e.what}</b>
                    <Tag accepted={e.accepted} at={e.blocked_by} />
                  </header>
                  <div className="story-meta">
                    <span>report number <b>{e.seq}</b></span>
                    {e.health && <span>content: <b className={`sev-${e.health.severity}`}>{e.health.severity}</b></span>}
                  </div>
                  <GateRail checks={e.checks} delay={i * 500} />
                  {!e.accepted && <p className="why">{e.checks.at(-1).detail}</p>}
                </div>
              </li>
            ))}
          </ol>
          <Verdict ok>
            The replayed report was <b>perfectly locked and signed</b>: it really came from the tower. Only the signed report number shows it is old.
            Without that check the NOC would believe “{r.without_check.severity}” while {r.tower} really is “{r.real_state.severity}”.
          </Verdict>
        </div>
      )}
    </div>
  );
}

/* ---------------- fake tower ---------------- */
function ImpersonateLab({ towers }) {
  const lab = useLab("/api/lab/impersonate");
  const [tower, setTower] = useState("tokyo");
  const r = lab.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <TowerSelect towers={towers} value={tower} onChange={setTower} />
        <StartButton busy={lab.busy} onClick={() => lab.run({ tower_id: tower })} />
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <div className="fingerprints">
            <div className="fp fp-ok"><TowerControl size={18} /><small>Key registered for {r.tower}</small><code>{r.registered_fingerprint}</code></div>
            <span className="fp-vs">≠</span>
            <div className="fp fp-bad"><UserX size={18} /><small>Attacker's own ML-DSA-65 key</small><code>{r.attacker_fingerprint}</code></div>
          </div>
          {r.attempts.map((attempt, i) => <Attempt key={attempt.title} attempt={attempt} index={i} />)}
          <Verdict ok>
            The attacker <b>could</b> lock a file for the NOC, because the NOC's lock key is public. That is why locking alone proves nothing.
            The signature proves who sent it, and only {r.tower} holds the matching private key.
          </Verdict>
        </div>
      )}
    </div>
  );
}

/* ---------------- harvest now, decrypt later ---------------- */
function HarvestLab({ towers }) {
  const lab = useLab("/api/lab/harvest");
  const [tower, setTower] = useState("tokyo");
  const r = lab.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <TowerSelect towers={towers} value={tower} onChange={setTower} />
        <StartButton busy={lab.busy} onClick={() => lab.run({ tower_id: tower })} label="Record now, attack later" />
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <div className="hndl-steps">
            <div style={{ "--d": "0ms" }}><span>Today</span><b>Spy records the locked report</b><small>{fmt(r.recorded_bytes.old)} bytes (old lock), {fmt(r.recorded_bytes.new)} bytes (hybrid)</small></div>
            <ArrowRight size={18} />
            <div style={{ "--d": "400ms" }}><span>Some year later</span><b>Big quantum computer runs Shor's algorithm</b><small>X25519 is broken: the attacker now knows that secret</small></div>
            <ArrowRight size={18} />
            <div style={{ "--d": "800ms" }}><span>Then</span><b>The attacker tries to open both files</b><small>real AES-256-GCM attempts on this computer</small></div>
          </div>
          <div className="hndl">
            <div className="hndl-col bad" style={{ "--d": "1200ms" }}>
              <h4><LockOpen size={18} /> Old lock: X25519 only</h4>
              <p className="big-verdict">OPENED in {fmt(r.old_lock.ms, 2)} ms</p>
              <EnvelopeMap parts={classicalParts(r.recorded_bytes.old)} marks={{ "X25519 public part": "broken" }} caption="Only one secret protects it, and it is broken." />
              <p className="small">Everything inside is exposed:</p>
              <div className="leak">
                {Object.entries(r.old_lock.stolen_kpis).map(([k, v]) => <span key={k}><small>{KPI_INFO[k].label}</small><b>{fmt(v, 2)}</b></span>)}
              </div>
            </div>
            <div className="hndl-col good" style={{ "--d": "1600ms" }}>
              <h4><Lock size={18} /> Hybrid lock: ML-KEM-768 + X25519</h4>
              <p className="big-verdict">STILL LOCKED</p>
              <EnvelopeMap parts={hybridParts(r.recorded_bytes.new)} marks={{ "X25519 public part": "broken", "ML-KEM-768 capsule": "safe" }} caption="X25519 is broken, but the ML-KEM-768 capsule still guards the key." />
              <p className="small">The attacker knows the X25519 secret, but the key also needs the ML-KEM-768 secret.
                We tried {fmt(r.new_lock.guesses)} random guesses in {fmt(r.new_lock.ms)} ms: <b>0 opened</b>.
                There are {r.new_lock.space}, more than the atoms in the universe.</p>
              <div className="leak locked">{Object.keys(KPI_INFO).map((k) => <span key={k}><small>{KPI_INFO[k].label}</small><b>●●●</b></span>)}</div>
            </div>
          </div>
          <Verdict ok>Data recorded today stays private later. This is why the tower link uses the hybrid lock now, before big quantum computers exist.</Verdict>
        </div>
      )}
    </div>
  );
}

/* ---------------- downgrade ---------------- */
function DowngradeLab({ towers }) {
  const lab = useLab("/api/lab/downgrade");
  const [tower, setTower] = useState("tokyo");
  const r = lab.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <TowerSelect towers={towers} value={tower} onChange={setTower} />
        <StartButton busy={lab.busy} onClick={() => lab.run({ tower_id: tower })} />
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          {r.attempts.map((attempt, i) => (
            <Attempt key={attempt.title} attempt={attempt} index={i}>
              <EnvelopeMap parts={i === 0 ? classicalParts(attempt.bytes) : i === 1 ? hybridParts(attempt.bytes + 1088).filter((p) => p.name !== "ML-KEM-768 capsule") : hybridParts(attempt.bytes)}
                marks={i === 0 ? { "X25519 public part": "broken" } : {}} caption={`${fmt(attempt.bytes)} bytes sent`} />
            </Attempt>
          ))}
          <Verdict ok>The old lock is refused by policy before any work is done, and a hybrid envelope with a missing part cannot be opened.</Verdict>
        </div>
      )}
    </div>
  );
}

/* ---------------- guessing the code ---------------- */
function BruteLab() {
  const lab = useLab("/api/lab/brute-force");
  const [guesses, setGuesses] = useState(20);
  const r = lab.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <label className="field grow">
          <span>Attacker's guesses <b>{guesses}</b></span>
          <input type="range" min="6" max="40" value={guesses} onChange={(e) => setGuesses(Number(e.target.value))} />
        </label>
        <StartButton busy={lab.busy} onClick={() => lab.run({ guesses })} />
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <div className="tries">
            {r.attempts.map((a, i) => (
              <span key={a.n} className={`try try-${a.outcome} ${a.who.startsWith("real") ? "try-real" : ""}`} style={{ "--d": `${i * 70}ms` }} title={`${a.who}: ${a.detail} (${fmt(a.ms, 1)} ms)`}>
                {a.outcome === "locked" ? <Lock size={13} /> : a.outcome === "accepted" ? <Check size={13} /> : <X size={13} />}
                <small>{a.who.startsWith("real") ? "real" : a.n}</small>
              </span>
            ))}
          </div>
          <div className="try-legend">
            <span><i className="try-wrong" /> wrong code (real scrypt check, ~{fmt(r.attempts[0].ms)} ms)</span>
            <span><i className="try-locked" /> refused: role locked</span>
            <span><i className="try-real" /> the real person with the right code</span>
          </div>
          <div className="flood-stats">
            <Stat label="Possible codes" value={r.possible_codes} tone="blue" sub="8 characters from 31" />
            <Stat label="Guesses allowed" value={`${r.max_failed} per ${r.lockout_seconds} s`} tone="amber" />
            <Stat label="Years to try half" value={r.years_for_half} tone="green" sub="at the fastest allowed speed" />
          </div>
          <Verdict ok>
            After {r.max_failed} wrong codes the role is locked. Even the right code waits {r.lockout_seconds} seconds. Honest note: this also means an attacker can lock out a real person for a minute; a real system would add an alert and a second factor.
          </Verdict>
        </div>
      )}
    </div>
  );
}

/* ---------------- steal one approver's key ---------------- */
const QUORUM_PEOPLE = [
  { role: "noc_shift_manager", name: "Meera", title: "Shift manager" },
  { role: "duty_engineer", name: "Arjun", title: "Duty engineer" },
  { role: "rf_engineer", name: "Kavya", title: "RF engineer" },
];

function VoteMeter({ valid, needed }) {
  return (
    <span className={`vm ${valid >= needed ? "vm-ok" : "vm-bad"}`} aria-label={`${valid} of ${needed} valid votes`}>
      {Array.from({ length: needed }, (_, i) => <i key={i} className={i < valid ? "on" : ""} />)}
      <b>{valid} / {needed}</b>
    </span>
  );
}

function QuorumAttempt({ attempt, index }) {
  const [open, setOpen] = useState(false);
  const votes = attempt.checks.filter((c) => c.check.startsWith("Vote from"));
  return (
    <article className={`attempt ${attempt.accepted ? "attempt-ok" : "attempt-bad"}`} style={{ "--d": `${index * 350}ms` }}>
      <header>
        <span className="attempt-n">{index + 1}</span>
        <div><h4>{attempt.title}</h4><p>{attempt.how}</p></div>
        {attempt.accepted ? <span className="lab-tag tag-pass"><Check size={13} /> Approved</span>
          : <span className="lab-tag tag-stop"><ShieldCheck size={13} /> Refused</span>}
      </header>
      <div className="qa-row">
        <div className="qa-votes">
          {votes.map((v, i) => (
            <span key={i} className={`qa-vote ${v.ok ? "ok" : "bad"}`} title={v.detail}>
              {v.ok ? <Check size={12} /> : <X size={12} />} {v.check.replace("Vote from ", "")}
            </span>
          ))}
        </div>
        <VoteMeter valid={attempt.valid} needed={attempt.needed} />
      </div>
      {!attempt.accepted && <p className="why">{(votes.find((v) => !v.ok) || attempt.checks.find((c) => !c.ok))?.detail}</p>}
      <button type="button" className="link small" onClick={() => setOpen(!open)}>{open ? "Hide" : "Show"} every check</button>
      {open && <CheckList checks={attempt.checks.map((c) => ({ ...c, ms: attempt.ms / attempt.checks.length }))} />}
    </article>
  );
}

function StealKeyLab() {
  const lab = useLab("/api/lab/steal-key");
  const [stolen, setStolen] = useState("duty_engineer");
  const r = lab.data;
  const oldRule = r?.attempts[0];
  const attempts = r?.attempts.slice(1) || [];
  const blocked = attempts.filter((a) => !a.accepted && !a.title.startsWith("Control")).length;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <label className="field">
          <span>Whose key is stolen?</span>
          <select value={stolen} onChange={(e) => setStolen(e.target.value)}>
            {QUORUM_PEOPLE.map((p) => <option key={p.role} value={p.role}>{p.name} ({p.title})</option>)}
          </select>
        </label>
        <StartButton busy={lab.busy} onClick={() => lab.run({ stolen })} />
      </div>
      <div className="qg">
        <div className="qg-root"><KeyRound size={16} /><b>Root key</b><small>ML-DSA-87 · signs the group list and the rule "2 of 3"</small></div>
        <div className="qg-people">
          {QUORUM_PEOPLE.map((p) => (
            <span key={p.role} className={`qg-person ${p.role === stolen ? "stolen" : ""}`}>
              {p.role === stolen ? <UserX size={18} /> : <Fingerprint size={18} />}
              <b>{p.name}</b><small>{p.title}</small>
              <em>{p.role === stolen ? "key stolen" : "own device"}</em>
            </span>
          ))}
          <span className="qg-person attacker"><Swords size={18} /><b>Attacker</b><small>own ML-DSA-65 key</small><em>not in the group</em></span>
        </div>
      </div>
      <ErrorLine error={lab.error} />
      {r && (
        <div key={lab.runId} className="lab-result">
          <div className="hndl">
            <div className="hndl-col bad">
              <h4><ShieldOff size={16} /> Old rule: 1 approver</h4>
              <p className="big-verdict">{oldRule.accepted ? "Approved" : "Refused"}</p>
              <small>The stolen key alone approved the plan. One laptop was enough.</small>
            </div>
            <div className="hndl-col good">
              <h4><ShieldCheck size={16} /> New rule: 2 of 3</h4>
              <p className="big-verdict">{blocked} of {attempts.length - 1} blocked</p>
              <small>Only two real people, each with their own key, could approve.</small>
            </div>
          </div>
          {attempts.map((a, i) => <QuorumAttempt key={a.title} attempt={a} index={i} />)}
          <div className="flood-stats">
            <Stat label="Votes needed" value="2 of 3" tone="blue" sub="different people" />
            <Stat label="Group list signature" value={`${fmt(r.policy.root_signature_bytes)} B`} tone="green" sub="ML-DSA-87 root" />
            <Stat label="Approval today" value={`${fmt(r.sizes.real_list.bytes)} B`} tone="amber" sub="2 × ML-DSA-65 (real)" />
          </div>
          <Verdict ok>
            With {r.stolen_name}'s key the attacker gets <b>one</b> vote. Every trick to make it count twice was caught by a real ML-DSA check. The same 2-of-3 rule now protects every high-severity incident on the Human approval page.
          </Verdict>
          <ThresholdSim sizes={r.sizes} signed={attempts[attempts.length - 1]?.voters} />
        </div>
      )}
    </div>
  );
}

/* ---------------- audit trail ---------------- */
function AuditLab() {
  const [state, setState] = useState({ busy: false, data: null, error: "" });
  const run = async () => {
    setState({ busy: true, data: null, error: "" });
    try { setState({ busy: false, data: await api("/api/security/audit/tamper-test", { method: "POST" }), error: "" }); } catch (err) { setState({ busy: false, data: null, error: err.message }); }
  };
  const d = state.data;
  return (
    <div className="lab-body">
      <div className="lab-controls">
        <p className="small grow">Runs on a <b>copy</b> of the real audit trail. Process at least one file on the Operations dashboard first, so the trail has records.</p>
        <StartButton busy={state.busy} onClick={run} />
      </div>
      <ErrorLine error={state.error} />
      {d && !d.done && <p className="note">{d.message}</p>}
      {d?.done && (
        <div className="lab-result">
          <div className="chain">
            {[1, 2, 3, 4].map((n) => <span key={n} className={n === 2 ? "chain-bad" : ""}><FileLock2 size={16} /> Record {n}{n === 2 && <em>changed</em>}</span>)}
          </div>
          <article className="attempt attempt-bad"><header><span className="attempt-n">1</span><div><h4>Change a record</h4><p>{d.changed}</p></div><span className="lab-tag tag-stop"><ShieldCheck size={13} /> Detected</span></header><p className="why">{d.result.problems[0]?.reason}</p></article>
          <article className="attempt attempt-bad" style={{ "--d": "450ms" }}><header><span className="attempt-n">2</span><div><h4>Delete the newest record</h4><p>{d.deletion.changed}</p></div><span className={`lab-tag ${d.deletion.result.ok ? "tag-miss" : "tag-stop"}`}>{d.deletion.result.ok ? "Not detected" : <><ShieldCheck size={13} /> Detected</>}</span></header><p className="why">{d.deletion.result.problems[0]?.reason}</p></article>
          {d.stolen_key?.done && (
            <article className={`attempt ${d.stolen_key.with_witnesses.ok ? "attempt-ok" : "attempt-bad"}`} style={{ "--d": "900ms" }}>
              <header>
                <span className="attempt-n">3</span>
                <div><h4>Steal the system key, delete records, sign a new count</h4><p>{d.stolen_key.changed}.</p></div>
                <span className={`lab-tag ${d.stolen_key.with_witnesses.ok ? "tag-miss" : "tag-stop"}`}>{d.stolen_key.with_witnesses.ok ? "Not detected" : <><ShieldCheck size={13} /> Detected</>}</span>
              </header>
              <div className="hndl">
                <div className={`hndl-col ${d.stolen_key.without_witnesses.ok ? "bad" : "good"}`}>
                  <h4>Signed count only</h4>
                  <p className="big-verdict">{d.stolen_key.without_witnesses.ok ? "Fooled" : "Caught"}</p>
                  <small>The attacker holds the key, so the new count looks genuine.</small>
                </div>
                <div className={`hndl-col ${d.stolen_key.with_witnesses.ok ? "bad" : "good"}`}>
                  <h4>+ 2-of-3 witness checkpoint</h4>
                  <p className="big-verdict">{d.stolen_key.with_witnesses.ok ? "Fooled" : "Caught"}</p>
                  <small>{d.stolen_key.checkpoint.witnesses.length} ML-DSA-87 witnesses signed {d.stolen_key.checkpoint.count} records.</small>
                </div>
              </div>
              <p className="why">{d.stolen_key.with_witnesses.problems.find((p) => p.reason.includes("witness"))?.reason}</p>
            </article>
          )}
          {d.stolen_key && !d.stolen_key.done && <p className="note">{d.stolen_key.message}</p>}
          <Verdict ok>The real audit trail was not touched. <a href="#/security">See it on the Quantum security page.</a></Verdict>
        </div>
      )}
    </div>
  );
}

const PANELS = { ddos: DdosLab, tamper: TamperLab, replay: ReplayLab, impersonate: ImpersonateLab, harvest: HarvestLab, downgrade: DowngradeLab, brute: BruteLab, steal: StealKeyLab, audit: AuditLab };

function Pipeline() {
  const steps = [
    { icon: TowerControl, title: "Tower", sub: "measures 15 values" },
    { icon: Fingerprint, title: "Signs", sub: "ML-DSA-65" },
    { icon: Lock, title: "Locks", sub: "ML-KEM-768 + X25519" },
    { icon: Gauge, title: "Shields", sub: "rate limit, quick check" },
    { icon: ShieldCheck, title: "PQC checks", sub: "lock, signature, number" },
    { icon: Server, title: "NOC", sub: "agents read it" },
  ];
  return (
    <ol className="pipeline">
      {steps.map(({ icon: Icon, title, sub }, i) => (
        <li key={title} style={{ "--i": i }}><span><Icon size={18} /></span><b>{title}</b><small>{sub}</small></li>
      ))}
    </ol>
  );
}

function AttackLab({ attackId }) {
  const [towers, setTowers] = useState(null);
  const selected = ATTACKS.find((a) => a.id === attackId) || ATTACKS[0];
  useEffect(() => { api("/api/lab/towers").then(setTowers).catch(() => setTowers(null)); }, []);
  const Panel = PANELS[selected.id];
  const SelectedIcon = selected.icon;
  const tabsRef = useRef(null);
  useEffect(() => { tabsRef.current?.querySelector(".active")?.scrollIntoView?.({ block: "nearest", inline: "center" }); }, [selected.id]);
  const order = useMemo(() => ATTACKS.findIndex((a) => a.id === selected.id) + 1, [selected.id]);

  return (
    <div className="page lab">
      <section className="lab-hero">
        <div className="lab-hero-text">
          <span className="eyebrow light"><Swords size={13} /> ATTACK LAB</span>
          <h1>Try to break it.</h1>
          <p>Pick an attack and press start. Each one runs against a copy of the tower-to-NOC link with the project's <b>real</b> ML-KEM-768, ML-DSA-65, AES-256-GCM and SHA3 code, and shows which shield stopped it.</p>
          <div className="hero-chips"><span><ShieldCheck size={13} /> {ATTACKS.length} attacks</span><span><Lock size={13} /> real crypto checks</span><span><Pause size={13} /> live data untouched</span></div>
        </div>
        <Pipeline />
      </section>

      <EncryptionWalkthrough towers={towers} />

      <h2 className="lab-section-title"><Swords size={20} /> Now attack it: pick one of {ATTACKS.length} attacks</h2>
      <nav className="attack-picker" ref={tabsRef} aria-label="Attacks">
        {ATTACKS.map(({ id, icon: Icon, name, short, tone }) => (
          <a key={id} href={`#/lab/${id}`} className={`pick tone-${tone} ${id === selected.id ? "active" : ""}`} aria-current={id === selected.id ? "true" : undefined}>
            <span className="pick-icon"><Icon size={18} /></span>
            <b>{name}</b>
            <small>{short}</small>
          </a>
        ))}
      </nav>

      <section className={`panel attack-panel tone-${selected.tone}`} key={selected.id}>
        <header className="attack-head">
          <span className="attack-icon"><SelectedIcon size={24} /></span>
          <div><span className="eyebrow">ATTACK {order} OF {ATTACKS.length}</span><h2>{selected.name}</h2></div>
        </header>
        <div className="explain">
          <div><small>The story</small><p>{selected.scenario}</p></div>
          <div className="ex-attack"><small><Swords size={12} /> The attack</small><p>{selected.attack}</p></div>
          <div className="ex-defence"><small><ShieldCheck size={12} /> The defence</small><p>{selected.defence}</p></div>
          <div className="ex-pqc"><small><Atom size={12} /> Role of PQC</small><p>{selected.pqc}</p></div>
        </div>
        <Scorecard attackId={selected.id} />
        <Panel towers={towers} />
      </section>
    </div>
  );
}

export { AttackLab };
