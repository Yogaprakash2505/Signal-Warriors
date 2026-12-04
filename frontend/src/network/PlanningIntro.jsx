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
        <h1>What is this tab? <HelpTip topic="network-planning" label="Network planning" /></h1>
        <p>The <a href="#/ops">Operations dashboard</a> fixes a problem at <b>one tower, right now</b>. Network planning looks at the
          <b> whole network</b>: where traffic should flow, where to build towers, and which frequencies each cell should use.
          The map of sites and links is made up (synthetic) for the demo. Pick a <b>scenario</b> (flood, stadium event, fibre cut, interference) to test bigger events; each tool gives a classical plan and, on request, a <b>quantum answer</b> checked against the exact best.</p>
      </div>
      <div className="plan-tools">
        {TOOLS.map(({ icon: Icon, title, text, fix }) => (
          <div key={title} className="plan-tool">
            <b><Icon size={15} /> {title}</b>
            <p>{text}</p>
            <small>Plans the fix <em>“{fix}”</em> that the agents can choose. Classical and quantum answers side by side.</small>
          </div>
        ))}
      </div>
    </section>
  );
}

export { PlanningIntro };
