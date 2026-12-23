import { MapPin, Radio, Route } from "lucide-react";
import { PageHeader } from "../ui.jsx";

const TOOLS = [
  { icon: Route, title: "Routing & congestion", text: "Finds the best path for traffic between sites and shows which links are overloaded.", fix: "Reroute traffic" },
  { icon: MapPin, title: "Tower placement", text: "Suggests where new towers add the most coverage. Disaster mode assumes some towers are down and plans emergency cover.", fix: "Add a small cell" },
  { icon: Radio, title: "Spectrum allocation", text: "Gives each cell a frequency band so neighbouring cells do not interfere with each other.", fix: "Change sub-band" },
];

function PlanningIntro() {
  return (
    <>
      <PageHeader eyebrow="Network optimisation" title="Network planning" topic="network-planning" labels={["advisory", "demo", "quantum"]}>
        Routing, tower-placement and spectrum plans built from demo KPIs and a synthetic network layout. Compare the
        classical plan with an optional simulated-quantum answer. Nothing is applied to a real network.
      </PageHeader>
      <div className="tool-cards">
        {TOOLS.map(({ icon: Icon, title, text, fix }) => (
          <div key={title} className="tool-card">
            <b><Icon aria-hidden="true" /> {title}</b>
            <p>{text}</p>
            <small>Related incident action: <em>{fix}</em></small>
          </div>
        ))}
      </div>
    </>
  );
}

export { PlanningIntro };
