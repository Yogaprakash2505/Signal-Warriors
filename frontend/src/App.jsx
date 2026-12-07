import { useEffect, useState } from "react";
import { BookOpen, Database, LayoutDashboard, Share2, ShieldCheck, UserCheck } from "lucide-react";
import { AssistantLauncher, ProjectAssistant } from "./ProjectAssistant.jsx";
import { NetworkPlanning } from "./network/NetworkPlanning.jsx";
import { OperationsDashboard } from "./ops/OperationsDashboard.jsx";
import { ApprovalsPage } from "./approvals/ApprovalsPage.jsx";
import { HelpPage, HelpTip } from "./help/Help.jsx";
import { TowerDataPage } from "./data/TowerDataPage.jsx";
import { PlanningIntro } from "./network/PlanningIntro.jsx";
import { SecurityPage } from "./security/SecurityPage.jsx";
import { usePolling } from "./api.js";

// Hash routes: #/ops[/INC-0001], #/approvals[/INC-0001], #/data, #/planning, #/security, #/help[/topic]
function parseHash() {
  const [, page = "ops", id = null] = window.location.hash.replace(/^#/, "").split("/");
  return { page: ["ops", "approvals", "data", "planning", "security", "help"].includes(page) ? page : "ops", id };
}

function useRoute() {
  const [route, setRoute] = useState(parseHash);
  useEffect(() => {
    const onChange = () => { setRoute(parseHash()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

function App() {
  const route = useRoute();
  const { data: status, error, reload } = usePolling("/api/ops/status", 2000);
  const [chatOpen, setChatOpen] = useState(false);
  const pending = status?.pending_approvals || 0;
  const tabs = [
    { id: "ops", label: "Operations dashboard", icon: LayoutDashboard },
    { id: "approvals", label: "Human approval", icon: UserCheck, count: pending },
    { id: "data", label: "Tower data", icon: Database },
    { id: "planning", label: "Network planning", icon: Share2 },
    { id: "security", label: "Quantum security", icon: ShieldCheck },
    { id: "help", label: "Help & glossary", icon: BookOpen },
  ];
  return (
    <div className="shell">
      <header className="topbar">
        <a className="brand" href="#/ops">
          <span className="brand-mark">SW</span>
          <span><strong>Signal Warriors</strong><small>5G KPI operations · AI vs quantum</small></span>
        </a>
        <nav className="tabs" aria-label="Main">
          {tabs.map(({ id, label, icon: Icon, count }) => (
            <a key={id} href={`#/${id}`} className={route.page === id ? "tab active" : "tab"} aria-current={route.page === id ? "page" : undefined}>
              <Icon size={15} /> {label}{count ? <span className="count">{count}</span> : null}
            </a>
          ))}
        </nav>
        <span className="topbar-help">New here? <HelpTip topic="overview" label="this dashboard" /></span>
      </header>
      {error && <div className="banner-error">Cannot reach the API: {error}. Start it with <code>python run.py</code>.</div>}
      <main>
        {route.page === "ops" && <OperationsDashboard status={status} reloadStatus={reload} incidentId={route.id} />}
        {route.page === "approvals" && <ApprovalsPage incidentId={route.id} onChange={reload} />}
        {route.page === "data" && <TowerDataPage />}
        {route.page === "planning" && <div className="page"><PlanningIntro /><NetworkPlanning /></div>}
        {route.page === "security" && <SecurityPage />}
        {route.page === "help" && <HelpPage topicId={route.id} />}
      </main>
      <AssistantLauncher onClick={() => setChatOpen(true)} />
      <ProjectAssistant open={chatOpen} onClose={() => setChatOpen(false)} towerId={null} selectedRow={null} />
    </div>
  );
}

export default App;
