import { useCallback, useEffect, useRef, useState } from "react";
import { BookOpen, Database, FlaskConical, LayoutDashboard, Menu, RadioTower, Share2, ShieldCheck, Sparkles, Swords, UserCheck, X } from "lucide-react";
import { AssistantLauncher, ProjectAssistant } from "./ProjectAssistant.jsx";
import { NetworkPlanning } from "./network/NetworkPlanning.jsx";
import { OperationsDashboard } from "./ops/OperationsDashboard.jsx";
import { ApprovalsPage } from "./approvals/ApprovalsPage.jsx";
import { HelpPage } from "./help/Help.jsx";
import { TowerDataPage } from "./data/TowerDataPage.jsx";
import { PlanningIntro } from "./network/PlanningIntro.jsx";
import { SecurityPage } from "./security/SecurityPage.jsx";
import { AttackLab } from "./security/AttackLab.jsx";
import { ExperimentsPage } from "./experiments/ExperimentsPage.jsx";
import { useApprover, usePolling } from "./api.js";
import { Home } from "./home/Home.jsx";
import { useLearnedKpis } from "./kpi.js";
import { ThemeSwitch } from "./theme.jsx";

// Hash routes: #/home (default), #/ops[/INC-0001], #/approvals[/INC-0001], #/data, #/planning, #/experiments, #/security, #/lab[/attack], #/help[/topic]
function parseHash() {
  const [, page = "home", id = null] = window.location.hash.replace(/^#/, "").split("/");
  return { page: ["home", "ops", "approvals", "data", "planning", "experiments", "security", "lab", "help"].includes(page) ? page : "home", id };
}

function useRoute() {
  const [route, setRoute] = useState(parseHash);
  useEffect(() => {
    let lastPage = parseHash().page;
    const onChange = () => {
      const next = parseHash();
      if (next.page !== lastPage) window.scrollTo(0, 0); // switching an attack or incident keeps the scroll position
      lastPage = next.page;
      setRoute(next);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

const SECTIONS = [
  { id: "home", label: "Live home", icon: Sparkles },
  { id: "ops", label: "Operations", icon: LayoutDashboard },
  { id: "approvals", label: "Human approval", icon: UserCheck },
  { id: "data", label: "Location data", icon: Database },
  { id: "planning", label: "Network planning", icon: Share2 },
  { id: "experiments", label: "Quantum experiments", icon: FlaskConical },
  { id: "security", label: "Quantum security", icon: ShieldCheck },
  { id: "lab", label: "Attack lab", icon: Swords },
  { id: "help", label: "Key concepts", icon: BookOpen },
];

function Brand() {
  return (
    <a className="brand" href="#/home" title="HybridQuantumAI_5g6g_KPI_Prediction_routing">
      <span className="brand-mark"><RadioTower size={20} aria-hidden="true" /></span>
      <span className="brand-text"><strong>Signal Warriors</strong><small>HybridQuantumAI 5G/6G KPI prediction &amp; routing</small></span>
    </a>
  );
}

function Connection({ status, error }) {
  if (error) return <span className="conn conn-down" role="status"><i /> API unavailable</span>;
  if (!status) return <span className="conn conn-wait" role="status"><i /> Connecting to the API…</span>;
  return <span className="conn conn-ok" role="status"><i /> API connected</span>;
}

function Sidebar({ route, pending, status, error, open, onClose }) {
  const approver = useApprover();
  const closeRef = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    closeRef.current?.focus();
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  return (
    <aside className={`sidebar ${open ? "open" : ""}`} id="main-nav" aria-label="Sections">
      <div className="brand-row">
        <Brand />
        <button ref={closeRef} type="button" className="drawer-close" onClick={onClose} aria-label="Close menu"><X size={20} /></button>
      </div>
      <nav aria-label="Main">
        <p className="nav-label">Sections</p>
        <ul className="nav-list">
          {SECTIONS.map(({ id, label, icon: Icon }) => (
            <li key={id}>
              <a className="nav-link" href={`#/${id}`} aria-current={route.page === id ? "page" : undefined} onClick={onClose}>
                <Icon size={18} aria-hidden="true" /> {label}
                {id === "approvals" && pending > 0 && <span className="nav-count" aria-label={`${pending} waiting for approval`}>{pending}</span>}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <div className="sidebar-foot">
        <ThemeSwitch />
        <Connection status={status} error={error} />
        <div className="who">
          {approver ? <><span>Signed in as</span><b>{approver.name}</b></> : <><span>Not signed in</span><a href="#/approvals" onClick={onClose}>Sign in to approve</a></>}
        </div>
        <p className="demo-note">KPI data from 8 locations, replayed. The live feed is simulated. Quantum results are simulated, except the recorded IBM runs. Plans are advisory.</p>
      </div>
    </aside>
  );
}

function App() {
  useLearnedKpis();
  const route = useRoute();
  const { data: status, error, reload } = usePolling("/api/ops/status", 2000);
  const [chatOpen, setChatOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const menuRef = useRef(null);
  const pending = status?.pending_approvals || 0;
  const closeNav = useCallback(() => {
    if (!navOpen) return;
    setNavOpen(false);
    menuRef.current?.focus();
  }, [navOpen]);
  useEffect(() => { setNavOpen(false); }, [route.page]);
  const current = SECTIONS.find((item) => item.id === route.page);
  return (
    <div className="shell">
      <a className="skip-link" href="#main" onClick={(event) => { event.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to content</a>
      <header className="mobile-bar">
        <button ref={menuRef} type="button" className="menu-button" onClick={() => setNavOpen(true)} aria-expanded={navOpen} aria-controls="main-nav" aria-label={`Open menu. Current section: ${current.label}`}>
          <Menu size={22} />
        </button>
        <Brand />
        <ThemeSwitch compact />
        {pending > 0 && <a className="mobile-pending" href="#/approvals"><UserCheck size={14} aria-hidden="true" /> {pending}<span className="sr-only"> waiting for approval</span></a>}
      </header>
      {navOpen && <button type="button" className="nav-backdrop" aria-label="Close menu" onClick={closeNav} />}
      <Sidebar route={route} pending={pending} status={status} error={error} open={navOpen} onClose={closeNav} />
      <main id="main" tabIndex={-1}>
        {error && <div className="banner-error" role="alert"><b>Cannot reach the API.</b> {error}. Start it with <code>python run.py</code>, then this page reconnects by itself.</div>}
        {route.page === "home" && <Home status={status} />}
        {route.page === "ops" && <OperationsDashboard status={status} reloadStatus={reload} incidentId={route.id} />}
        {route.page === "approvals" && <ApprovalsPage incidentId={route.id} onChange={reload} />}
        {route.page === "data" && <TowerDataPage />}
        {route.page === "planning" && <div className="page"><PlanningIntro /><NetworkPlanning /></div>}
        {route.page === "experiments" && <ExperimentsPage />}
        {route.page === "security" && <SecurityPage />}
        {route.page === "lab" && <AttackLab attackId={route.id} />}
        {route.page === "help" && <HelpPage topicId={route.id} />}
      </main>
      <AssistantLauncher onClick={() => setChatOpen(true)} />
      <ProjectAssistant open={chatOpen} onClose={() => setChatOpen(false)} towerId={null} selectedRow={null} />
    </div>
  );
}

export default App;
