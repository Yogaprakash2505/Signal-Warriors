import { useEffect, useState } from "react";
import { api } from "./api.js";

// Plain-language names for the 15 KPIs of the 8-location data set.
// `worse` is the bad direction. There are no hand-written limits: the learned
// limit of each KPI comes from the anomaly model (GET /api/kpis).
const KPIS = [
  { key: "Signal", name: "Signal strength", short: "Signal", unit: "dBm", worse: "<", digits: 1, meaning: "How strong the signal is. Closer to 0 is stronger." },
  { key: "Download", name: "Download speed", short: "Download", unit: "Mbps", worse: "<", digits: 0, meaning: "How fast data reaches the phone." },
  { key: "Upload", name: "Upload speed", short: "Upload", unit: "Mbps", worse: "<", digits: 0, meaning: "How fast data leaves the phone." },
  { key: "Latency", name: "Delay", short: "Latency", unit: "ms", worse: ">", digits: 1, meaning: "Time for data to travel across the network." },
  { key: "Jitter", name: "Jitter", short: "Jitter", unit: "ms", worse: ">", digits: 2, meaning: "How much the delay jumps around. High jitter breaks up calls." },
  { key: "Ping", name: "Internet ping", short: "Ping", unit: "ms", worse: ">", digits: 0, meaning: "Time to reach a server on the internet and come back." },
  { key: "Congestion", name: "Congestion", short: "Load", unit: "of 3", worse: ">", digits: 1, meaning: "How busy the cell is: 1 low, 2 medium, 3 high." },
  { key: "Dropped", name: "Dropped connections", short: "Dropped", unit: "%", worse: ">", digits: 0, meaning: "Share of measurements that lost the connection." },
  { key: "Handovers", name: "Handovers", short: "Handovers", unit: "", worse: ">", digits: 1, meaning: "How often the phone switched cells. Too many means unstable coverage." },
  { key: "Video", name: "Video quality", short: "Video", unit: "of 5", worse: "<", digits: 1, meaning: "Video streaming quality from 1 (poor) to 5 (best)." },
  { key: "VoNR", name: "Voice over 5G", short: "VoNR", unit: "%", worse: null, digits: 0, meaning: "Share of phones with 5G voice switched on. For information only." },
  { key: "Temperature", name: "Phone temperature", short: "Temp", unit: "°C", worse: null, digits: 1, meaning: "Temperature of the phone. For information only." },
  { key: "Battery", name: "Phone battery", short: "Battery", unit: "%", worse: null, digits: 0, meaning: "Battery level of the phone. For information only." },
  { key: "DataUsed", name: "Data used", short: "Data", unit: "MB", worse: null, digits: 0, meaning: "Data used in the session. For information only." },
  { key: "Duration", name: "Connected time", short: "Time", unit: "min", worse: null, digits: 0, meaning: "How long the phone was connected. For information only." },
];
const KPI_BY_KEY = Object.fromEntries(KPIS.map((kpi) => [kpi.key, kpi]));
const JUDGED = KPIS.filter((kpi) => kpi.worse);

let learned = {}; // key -> {limit, sample_limit, normal, range, sample_range}

// Loads the learned limits once and re-renders the page when they arrive.
function useLearnedKpis() {
  const [ready, setReady] = useState(Object.keys(learned).length > 0);
  useEffect(() => {
    if (ready) return undefined;
    let timer;
    let alive = true;
    const load = () => api("/api/kpis")
      .then((data) => { if (alive) { learned = Object.fromEntries(data.kpis.map((item) => [item.key, item])); setReady(true); } })
      .catch(() => { if (alive) timer = setTimeout(load, 2000); });
    load();
    return () => { alive = false; clearTimeout(timer); };
  }, [ready]);
  return ready;
}

const learnedFor = (key) => learned[key] || null;

// level "window": a 15-measurement average. level "sample": one phone measurement.
function limitOf(key, level = "window") {
  const entry = learned[key];
  return entry ? (level === "sample" ? entry.sample_limit : entry.limit) : null;
}

// Past its learned limit: only about 1 in 10 past values were this bad.
function isBad(key, value, level = "window") {
  const worse = KPI_BY_KEY[key]?.worse;
  const limit = limitOf(key, level);
  if (!worse || limit == null || value == null) return false;
  return worse === "<" ? value < limit : value > limit;
}

function fmt(key, value) {
  if (!Number.isFinite(value)) return "—";
  return value.toFixed(KPI_BY_KEY[key]?.digits ?? 1);
}

function ruleText(key) {
  const kpi = KPI_BY_KEY[key];
  const entry = learned[key];
  if (!kpi?.worse || !entry) return "for information";
  return `normally ${fmt(key, entry.normal)}, unusual ${kpi.worse === "<" ? "below" : "above"} ${fmt(key, entry.limit)}${kpi.unit ? ` ${kpi.unit}` : ""}`;
}

export { fmt, isBad, JUDGED, KPI_BY_KEY, KPIS, learnedFor, limitOf, ruleText, useLearnedKpis };
