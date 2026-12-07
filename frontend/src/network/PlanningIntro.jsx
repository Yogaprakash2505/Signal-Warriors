import { MapPin, Radio, Route } from "lucide-react";
import { HelpTip } from "../help/Help.jsx";

const TOOLS = [
  { icon: Route, title: "Routing & congestion", text: "Finds the best path for traffic between sites and shows which links are overloaded.", fix: "Reroute traffic" },
  { icon: MapPin, title: "Tower placement", text: "Suggests where new towers give the most coverage. Disaster mode assumes some towers are down and plans emergency cover.", fix: "Add a small cell" },
  { icon: Radio, title: "Spectrum allocation", text: "Gives each cell a frequency band so neighbouring cells do not interfere with each other.", fix: "Change sub-band" },
];

function PlanningIntro() {
  return (
    <section className="panel start-here">
      <div className="start-intro">
        <h1>Network planning <HelpTip topic="network-planning" label="Network planning" /></h1>
        <p>Advisory routing, tower-placement, and spectrum plans use demo KPIs and a synthetic network layout. No plan is applied to a real network.</p>
      </div>
      <div className="plan-tools">
        {TOOLS.map(({ icon: Icon, title, text, fix }) => (
          <div key={title} className="plan-tool">
            <b><Icon size={15} /> {title}</b>
            <p>{text}</p>
            <small>Related incident action: <em>{fix}</em></small>
          </div>
        ))}
      </div>
    </section>
  );
}

export { PlanningIntro };
