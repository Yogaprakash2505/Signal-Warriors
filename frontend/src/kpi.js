// Plain-language names, units and alert limits for the 8 KPIs.
const KPIS = [
  { key: "RSRP", name: "Signal strength", short: "RSRP", unit: "dBm", rule: null, digits: 0, meaning: "How strong the signal is. Closer to 0 is stronger." },
  { key: "RSRQ", name: "Signal quality", short: "RSRQ", unit: "dB", rule: ["<", -15], digits: 1, meaning: "Quality of the signal after interference. Bad when below -15." },
  { key: "SINR", name: "Interference", short: "SINR", unit: "dB", rule: ["<", 5], digits: 1, meaning: "Signal compared with interference and noise. Bad when below 5." },
  { key: "Latency", name: "Delay", short: "Latency", unit: "ms", rule: [">", 100], digits: 0, meaning: "Time for data to travel. Bad when above 100 ms." },
  { key: "PacketLoss", name: "Packet loss", short: "Loss", unit: "%", rule: [">", 5], digits: 1, meaning: "Data that never arrives. Bad when above 5%." },
  { key: "Throughput", name: "Speed", short: "Throughput", unit: "Mbps", rule: ["<", 20], digits: 0, meaning: "Data speed for users. Bad when below 20 Mbps." },
  { key: "CQI", name: "Channel quality", short: "CQI", unit: "", rule: ["<", 5], digits: 1, meaning: "Radio channel quality reported by phones (0-15). Bad when below 5." },
  { key: "Congestion", name: "Congestion", short: "Load", unit: "", rule: [">", 1], digits: 2, meaning: "How busy the cell is. Bad when above 1." },
];
const KPI_BY_KEY = Object.fromEntries(KPIS.map((kpi) => [kpi.key, kpi]));

function isBad(key, value) {
  const rule = KPI_BY_KEY[key]?.rule;
  if (!rule || value == null) return false;
  return rule[0] === "<" ? value < rule[1] : value > rule[1];
}

function fmt(key, value) {
  if (!Number.isFinite(value)) return "—";
  return value.toFixed(KPI_BY_KEY[key]?.digits ?? 1);
}

function ruleText(key) {
  const kpi = KPI_BY_KEY[key];
  if (!kpi?.rule) return "no alert rule";
  return `bad when ${kpi.rule[0] === "<" ? "below" : "above"} ${kpi.rule[1]}${kpi.unit ? ` ${kpi.unit}` : ""}`;
}

export { fmt, isBad, KPI_BY_KEY, KPIS, ruleText };
