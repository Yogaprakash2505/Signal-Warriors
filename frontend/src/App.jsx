import { useEffect, useState } from "react";
import { BookOpen, Database, LayoutDashboard, Share2, ShieldCheck, Swords, UserCheck } from "lucide-react";
import { AssistantLauncher, ProjectAssistant } from "./ProjectAssistant.jsx";
import { NetworkPlanning } from "./network/NetworkPlanning.jsx";
import { OperationsDashboard } from "./ops/OperationsDashboard.jsx";
import { ApprovalsPage } from "./approvals/ApprovalsPage.jsx";
import { HelpPage } from "./help/Help.jsx";
import { TowerDataPage } from "./data/TowerDataPage.jsx";
import { PlanningIntro } from "./network/PlanningIntro.jsx";
import { SecurityPage } from "./security/SecurityPage.jsx";
import { AttackLab } from "./security/AttackLab.jsx";
import { usePolling } from "./api.js";

// Hash routes: #/ops[/INC-0001], #/approvals[/INC-0001], #/data, #/planning, #/security, #/lab[/attack], #/help[/topic]
function parseHash() {
  const [, page = "ops", id = null] = window.location.hash.replace(/^#/, "").split("/");
  return { page: ["ops", "approvals", "data", "planning", "security", "lab", "help"].includes(page) ? page : "ops", id };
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
    { id: "lab", label: "Attack lab", icon: Swords },
    { id: "help", label: "Key concepts", icon: BookOpen },
  ];
  return (
    <div className="shell">
      <header className="topbar">
        <a className="brand" href="#/ops">
          <span className="brand-mark">HQ</span>
          <span className="brand-text"><strong title="HybridQuantumAI_5g6g_KPI_Prediction_routing">HybridQuantumAI_5g6g_KPI_Prediction_routing</strong><small>5G KPI operations · AI vs quantum</small></span>
        </a>
        <nav className="tabs" aria-label="Main">
          {tabs.map(({ id, label, icon: Icon, count }) => (
            <a key={id} href={`#/${id}`} className={route.page === id ? "tab active" : "tab"} aria-current={route.page === id ? "page" : undefined}>
              <Icon size={15} /> <span className="tab-label">{label}</span>{count ? <span className="count">{count}</span> : null}
            </a>
          ))}
        </nav>
      </header>
      {error && <div className="banner-error">Cannot reach the API: {error}. Start it with <code>python run.py</code>.</div>}
      <main>
        {route.page === "ops" && <OperationsDashboard status={status} reloadStatus={reload} incidentId={route.id} />}
        {route.page === "approvals" && <ApprovalsPage incidentId={route.id} onChange={reload} />}
        {route.page === "data" && <TowerDataPage />}
        {route.page === "planning" && <div className="page"><PlanningIntro /><NetworkPlanning /></div>}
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
