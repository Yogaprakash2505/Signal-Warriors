import { useCallback, useEffect, useRef, useState } from "react";

// The signed-in approver lives only in this browser tab (sessionStorage).
const APPROVER_KEY = "sw-approver";
const approverListeners = new Set();

function getApprover() {
  try { return JSON.parse(sessionStorage.getItem(APPROVER_KEY)) || null; } catch { return null; }
}

function setApprover(value) {
  if (value) sessionStorage.setItem(APPROVER_KEY, JSON.stringify(value));
  else sessionStorage.removeItem(APPROVER_KEY);
  approverListeners.forEach((listener) => listener(value));
}

function useApprover() {
  const [approver, setState] = useState(getApprover);
  useEffect(() => {
    approverListeners.add(setState);
    return () => approverListeners.delete(setState);
  }, []);
  return approver;
}

// options.signed: send the approver's role and code so the server can check and sign the action.
async function api(path, options = {}) {
  const { signed, ...rest } = options;
  const headers = rest.body ? { "Content-Type": "application/json" } : {};
  if (signed) {
    const approver = getApprover();
    if (approver) Object.assign(headers, { "X-Approver-Role": approver.role, "X-Approver-Code": approver.code });
  }
  const response = await fetch(path, {
    ...rest,
    headers,
    body: rest.body ? JSON.stringify(rest.body) : undefined,
  });
  if (response.status === 401 && signed) setApprover(null);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return body;
}

// Fetch `path` now and every `intervalMs`. Returns { data, error, reload }.
function usePolling(path, intervalMs = 2500) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const alive = useRef(true);
  const load = useCallback(async () => {
    if (!path) return;
    try {
      const result = await api(path);
      if (alive.current) { setData(result); setError(""); }
    } catch (err) {
      if (alive.current) setError(err.message);
    }
  }, [path]);
  useEffect(() => {
    alive.current = true;
    setData(null);
    load();
    const timer = setInterval(load, intervalMs);
    return () => { alive.current = false; clearInterval(timer); };
  }, [load, intervalMs]);
  return { data, error, reload: load };
}

const TIME = new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
const CLOCK = new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });

function windowTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : `${TIME.format(date)} IST`;
}

function clock(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : CLOCK.format(date);
}

function num(value, digits = 0) {
  return Number.isFinite(value) ? value.toFixed(digits) : "—";
}

const STATUS_LABELS = {
  analyzing: "Analyzing",
  awaiting_approval: "Awaiting approval",
  approved: "Approved · assigned",
  in_progress: "In progress",
  resolved: "Resolved",
  rejected: "Rejected",
  error: "Error",
};

const ROLE_LABELS = {
  rf_engineer: "RF Optimisation Engineer",
  transport_engineer: "Transport / Backhaul Engineer",
  capacity_engineer: "Capacity Planning Engineer",
  noc_engineer: "NOC Engineer",
  field_engineer: "Field Operations Engineer",
};

export { api, clock, getApprover, num, ROLE_LABELS, setApprover, STATUS_LABELS, useApprover, usePolling, windowTime };
