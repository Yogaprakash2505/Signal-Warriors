import { useState } from "react";
import { KeyRound, LogOut, ShieldCheck } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";
import { api, setApprover, useApprover } from "../api.js";

const SUPERVISOR = "noc_shift_manager";

// Can the signed-in person act for this role? The shift manager may act on anything.
function canActAs(approver, role) {
  return Boolean(approver && (approver.role === role || approver.role === SUPERVISOR));
}

function SignIn({ team }) {
  const approver = useApprover();
  const [role, setRole] = useState("noc_shift_manager");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (approver) {
    return (
      <section className="panel sign-in signed">
        <ShieldCheck size={18} />
        <div>
          <b>Signed in as {approver.name}</b> <span className="muted">({approver.title})</span>
          <small>Your decisions are signed with your ML-DSA-65 key · fingerprint <code>{approver.fingerprint}</code> · <a href="#/security">see the signed audit trail</a></small>
        </div>
        <button type="button" className="ghost small-btn" onClick={() => setApprover(null)}><LogOut size={12} /> Sign out</button>
      </section>
    );
  }
  const submit = async (event) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const person = await api("/api/security/login", { method: "POST", body: { role, code } });
      setApprover({ ...person, code });
      setCode("");
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <form className="panel sign-in" onSubmit={submit}>
      <KeyRound size={18} />
      <div className="sign-in-fields">
        <b>Sign in to approve or update work <HelpTip topic="approver-sign-in" /></b>
        <small className="muted">Every decision is checked against your approver code and signed with your post-quantum key.</small>
        <div className="sign-in-row">
          <select value={role} onChange={(e) => setRole(e.target.value)} aria-label="Team member">
            {Object.entries(team || {}).map(([key, person]) => <option key={key} value={key}>{person.name} · {person.title}</option>)}
          </select>
          <input type="password" value={code} onChange={(e) => setCode(e.target.value)} placeholder="Approver code, e.g. K7QM-2PXD"
            maxLength={20} autoComplete="off" aria-label="Approver code" />
          <button type="submit" className="primary small-btn" disabled={busy || !code.trim()}>Sign in</button>
        </div>
        {error && <p className="error">{error}</p>}
      </div>
    </form>
  );
}

export { canActAs, SignIn };
