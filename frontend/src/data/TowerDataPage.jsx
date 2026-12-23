import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CloudLightning, Check, ChevronLeft, ChevronRight, FileSpreadsheet, RadioTower } from "lucide-react";
import { PageHeader, TableScroll } from "../ui.jsx";
import { SectionTitle } from "../help/Help.jsx";
import { api, windowTime } from "../api.js";
import { fmt, isBad, KPIS } from "../kpi.js";

const TOWER_FILES = {
  "tower-1": "data/telecom_kpi.csv",
  "tower-2": "data/telecom_kpi - Tower2.csv",
  "tower-3": "data/telecom_kpi - Tower3.csv",
  "tower-4": "data/telecom_kpi - Tower4.csv",
};
const PAGE = 25;

function useJson(path) {
  const [state, setState] = useState({ data: null, error: "" });
  useEffect(() => {
    if (!path) return undefined;
    let alive = true;
    setState({ data: null, error: "" });
    api(path).then((data) => alive && setState({ data, error: "" })).catch((err) => alive && setState({ data: null, error: err.message }));
    return () => { alive = false; };
  }, [path]);
  return state;
}

function KpiHeader() {
  return KPIS.map((k) => (
    <th key={k.key} title={k.meaning}>{k.name}<small>{k.short}{k.unit ? ` · ${k.unit}` : ""}{k.rule ? ` · bad ${k.rule[0]} ${k.rule[1]}` : ""}</small></th>
  ));
}

function KpiCells({ values }) {
  return KPIS.map((k) => {
    const bad = isBad(k.key, values[k.key]);
    return <td key={k.key} className={bad ? "bad cell-bad" : ""} title={bad ? `${k.name} is outside its limit` : undefined}>{fmt(k.key, values[k.key])}</td>;
  });
}

function Kind({ children, badge }) {
  return <h4 className="data-kind">{children} <span className="badge">{badge}</span></h4>;
}

function Pager({ page, pages, setPage }) {
  return (
    <nav className="pager" aria-label="Table pages">
      <button type="button" className="ghost" disabled={page === 0} onClick={() => setPage(page - 1)}><ChevronLeft size={15} /> Previous</button>
      <span aria-live="polite">Page <b>{page + 1}</b> of {pages || 1}</span>
      <button type="button" className="ghost" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Next <ChevronRight size={15} /></button>
    </nav>
  );
}

function TowerCsv() {
  const [tower, setTower] = useState("tower-1");
  const [onlyBad, setOnlyBad] = useState(false);
  const [page, setPage] = useState(0);
  const { data, error } = useJson(`/api/towers/${tower}/snapshot`);
  useEffect(() => setPage(0), [tower, onlyBad]);
  const rows = useMemo(() => (data?.records || []).filter((r) => !onlyBad || r.issues.length), [data, onlyBad]);
  const pages = Math.ceil(rows.length / PAGE);
  return (
    <section className="panel">
      <SectionTitle eyebrow="Source data" title="Tower CSV files" />
      <div className="tower-pick" role="group" aria-label="Choose a tower">
        {Object.keys(TOWER_FILES).map((id) => (
          <button key={id} type="button" aria-pressed={tower === id} className={tower === id ? "chosen" : ""} onClick={() => setTower(id)}>
            <RadioTower size={14} /> Tower 0{id.slice(-1)}
          </button>
        ))}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!data && !error && <p className="note" role="status">Loading tower file…</p>}
      {data && (
        <>
          <div className="facts">
            <span>File <code>{TOWER_FILES[tower]}</code></span>
            <span>Area <b>{data.tower.area}</b></span>
            <span>Rows <b>{data.rows_total}</b> (each row = 15 minutes)</span>
            <span>Rows with a problem <b>{data.incident_count}</b></span>
            <span>Average delay <b>{data.averages.latency} ms</b></span>
            <span>Average speed <b>{data.averages.throughput} Mbps</b></span>
          </div>
          <label className="check"><input type="checkbox" checked={onlyBad} onChange={(e) => setOnlyBad(e.target.checked)} /> Show only rows with a problem ({data.incident_count})</label>
          <p className="small muted"><AlertTriangle size={13} /> Values marked ▲ in red are outside their limit. Each column title shows the limit.</p>
          <Kind badge="Source rows">Rows from the CSV ({rows.length})</Kind>
          <TableScroll label={`Tower 0${tower.slice(-1)} KPI rows`}>
            <table className="table data-table">
              <thead><tr><th>Row</th><th>Time (IST)</th><KpiHeader /><th>Problems</th></tr></thead>
              <tbody>
                {rows.slice(page * PAGE, page * PAGE + PAGE).map((r) => (
                  <tr key={r.row_index}>
                    <td>{r.row_index + 1}</td>
                    <td>{windowTime(r.data.timestamp)}</td>
                    <KpiCells values={r.data} />
                    <td>{r.issues.length ? <span className={`pill sev-${r.severity}`}><AlertTriangle size={12} aria-hidden="true" /> {r.issues.length}</span> : <span className="ok"><Check size={13} /> none</span>}
                      {r.issues.length > 0 && <small>{r.issues.join(", ")}</small>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
          <Pager page={page} pages={pages} setPage={setPage} />
        </>
      )}
    </section>
  );
}

function CaptureFiles() {
  const { data: files } = useJson("/api/ops/batches");
  const [selected, setSelected] = useState(null);
  const [towerFilter, setTowerFilter] = useState("all");
  useEffect(() => { if (!selected && files?.length) setSelected(files[0].file); }, [files, selected]);
  const { data: batch, error } = useJson(selected ? `/api/ops/batches/${selected}` : null);
  const samples = (batch?.rows || []).filter((r) => towerFilter === "all" || r.tower_id === towerFilter);
  return (
    <section className="panel">
      <SectionTitle eyebrow="What the agents read" title="15-minute capture files" />
      <p className="small muted">These are the files the Operations dashboard processes, one every 15 minutes (or every 20 seconds in Fast demo).
        Each holds one sample per minute for every tower. The agents use the <b>average</b> of each tower's 15 samples.</p>
      <div className="file-browser">
        <ul className="file-list" aria-label="Capture files">
          {(files || []).map((f) => (
            <li key={f.file}>
              <button type="button" className={selected === f.file ? "selected" : ""} aria-pressed={selected === f.file} onClick={() => setSelected(f.file)}>
                <FileSpreadsheet size={13} /> {f.file}{f.processed && <span className="badge badge-ai">processed</span>}
              </button>
            </li>
          ))}
        </ul>
        <div className="file-view">
          {error && <p className="error" role="alert">{error}</p>}
          {!batch && !error && <p className="note" role="status">Loading file…</p>}
          {batch && (
            <>
              <h3>{batch.file} <small className="muted">window starting {windowTime(batch.window_start)}</small></h3>
              <Kind badge="Averaged">Average per tower · what the agents use</Kind>
              <TableScroll label="Average per tower">
                <table className="table data-table">
                  <thead><tr><th>Tower</th><th>Samples</th><KpiHeader /><th>Problems</th></tr></thead>
                  <tbody>
                    {batch.averages.map((a) => (
                      <tr key={a.tower_id}><td><b>{a.tower_name}</b></td><td>{a.samples}</td><KpiCells values={a} />
                        <td>{a.flags.length ? <><AlertTriangle size={13} className="bad" aria-hidden="true" /> <small>{a.flags.join(", ")}</small></> : <span className="ok"><Check size={13} /> none</span>}</td></tr>
                    ))}
                  </tbody>
                </table>
              </TableScroll>
              <Kind badge="Source rows">Raw per-minute samples ({samples.length})</Kind>
              <div className="tower-pick small-pick" role="group" aria-label="Filter samples by tower">
                {["all", "tower-1", "tower-2", "tower-3", "tower-4"].map((id) => (
                  <button key={id} type="button" aria-pressed={towerFilter === id} className={towerFilter === id ? "chosen" : ""} onClick={() => setTowerFilter(id)}>
                    {id === "all" ? "All towers" : `Tower 0${id.slice(-1)}`}
                  </button>
                ))}
              </div>
              <TableScroll label="Per-minute samples" tall>
                <table className="table data-table">
                  <thead><tr><th>Minute</th><th>Tower</th><KpiHeader /></tr></thead>
                  <tbody>
                    {samples.map((r, i) => (
                      <tr key={i}><td>{new Date(r.timestamp).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata", hour12: false })}</td><td>{r.tower_id.replace("tower-", "Tower 0")}</td><KpiCells values={r} /></tr>
                    ))}
                  </tbody>
                </table>
              </TableScroll>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function ScenarioFiles() {
  const { data: items } = useJson("/api/network/scenarios");
  const files = (items || []).filter((item) => item.kpi_file);
  const [selected, setSelected] = useState(null);
  useEffect(() => { if (!selected && files.length) setSelected(files[0].id); }, [files, selected]);
  const { data, error } = useJson(selected ? `/api/network/scenarios/${selected}` : null);
  const failed = new Set(files.find((item) => item.id === selected)?.failed_towers || []);
  return (
    <section className="panel">
      <SectionTitle eyebrow="Planning scenarios" title="Scenario KPI files" />
      <p className="small muted">The tower CSVs only describe everyday incidents. These files describe bigger events for the
        <a href="#/planning"> Network planning</a> tab: 2 hours (8 rows of 15 minutes) for every tower, same columns as the tower CSVs.</p>
      <div className="tower-pick" role="group" aria-label="Choose a scenario">
        {files.map((item) => (
          <button key={item.id} type="button" aria-pressed={selected === item.id} className={selected === item.id ? "chosen" : ""} onClick={() => setSelected(item.id)}>
            <CloudLightning size={14} /> {item.name}
          </button>
        ))}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {data && (
        <>
          <p className="scenario-story">{data.story} File <code>data/scenarios/{data.kpi_file}</code>.</p>
          <Kind badge="Scenario data · averaged">Average per tower · what the planners use</Kind>
          <TableScroll label="Scenario average per tower">
            <table className="table data-table">
              <thead><tr><th>Tower</th><KpiHeader /></tr></thead>
              <tbody>
                {Object.entries(data.averages).map(([towerId, values]) => (
                  <tr key={towerId} className={failed.has(towerId) ? "row-failed" : ""}>
                    <td><b>{towerId.replace("tower-", "Tower 0")}</b>{failed.has(towerId) && <small className="bad">✕ down</small>}</td><KpiCells values={values} />
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
          <Kind badge="Scenario data">All rows ({data.rows.length})</Kind>
          <TableScroll label="All scenario rows" tall>
            <table className="table data-table">
              <thead><tr><th>Time (IST)</th><th>Tower</th><KpiHeader /></tr></thead>
              <tbody>
                {data.rows.map((row, index) => (
                  <tr key={index} className={failed.has(row.tower_id) ? "row-failed" : ""}>
                    <td>{windowTime(row.timestamp)}</td><td>{row.tower_id.replace("tower-", "Tower 0")}</td><KpiCells values={row} />
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
        </>
      )}
    </section>
  );
}

function TowerDataPage() {
  const [view, setView] = useState("towers");
  return (
    <div className="page">
      <PageHeader eyebrow="Data" title="Tower data" topic="kpi-analysis" labels={["demo", "window"]}>
        The demo KPI files behind the dashboard: each tower's CSV, the 15-minute capture files the agents read, and the
        scenario files used for network planning.
      </PageHeader>
      <div className="subtabs" role="group" aria-label="Data view">
        {[["towers", RadioTower, "Tower CSV files"], ["files", FileSpreadsheet, "15-minute capture files"], ["scenarios", CloudLightning, "Scenario files"]].map(([id, Icon, label]) => (
          <button key={id} type="button" aria-pressed={view === id} className={view === id ? "chosen" : ""} onClick={() => setView(id)}><Icon size={15} /> {label}</button>
        ))}
      </div>
      {view === "towers" && <TowerCsv />}
      {view === "files" && <CaptureFiles />}
      {view === "scenarios" && <ScenarioFiles />}
    </div>
  );
}

export { TowerDataPage };
