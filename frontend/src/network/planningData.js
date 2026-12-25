import { useEffect, useState } from "react";

async function getJson(path) {
  const response = await fetch(path);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status}).`;
    throw new Error(detail);
  }
  return body;
}

function useNetworkData(path) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const [reloadKey, setReloadKey] = useState(0);
  useEffect(() => {
    if (!path) return undefined;
    let active = true;
    setState((current) => ({ ...current, loading: true, error: "" }));
    getJson(path)
      .then((data) => { if (active) setState({ data, loading: false, error: "" }); })
      .catch((cause) => { if (active) setState({ data: null, loading: false, error: cause.message }); });
    return () => { active = false; };
  }, [path, reloadKey]);
  return { ...state, reload: () => setReloadKey((key) => key + 1) };
}

const pct = (value, digits = 0) => (Number.isFinite(value) ? `${(value * 100).toFixed(digits)}%` : "—");
const num = (value, digits = 0) => (Number.isFinite(value) ? value.toFixed(digits) : "—");
const calmMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function utilisationColor(value) {
  if (value > 0.9) return "#d9543f";
  if (value > 0.7) return "#e0963f";
  if (value > 0.001) return "#2f9e7f";
  return "#b8c4d0";
}

export { calmMotion, getJson, num, pct, useNetworkData, utilisationColor };
