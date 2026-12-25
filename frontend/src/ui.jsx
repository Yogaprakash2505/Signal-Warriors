import { Atom, Database, Info, Lightbulb, ShieldCheck } from "lucide-react";
import { HelpTip } from "./help/Help.jsx";

// Honest labels used across pages, so demo data and simulations are always named the same way.
const LABELS = {
  demo: { icon: Database, className: "label-demo", text: "Demo CSV data · 8 locations" },
  window: { icon: Info, className: "label-demo", text: "1 file = 15-minute window" },
  quantum: { icon: Atom, className: "label-quantum", text: "Quantum is simulated on a normal computer" },
  experiments: { icon: Atom, className: "label-quantum", text: "Aer is a simulator · IBM is real hardware" },
  advisory: { icon: Lightbulb, className: "label-advisory", text: "Advisory only · no real equipment changed" },
  local: { icon: ShieldCheck, className: "label-safe", text: "Tower link simulated locally" },
  copy: { icon: ShieldCheck, className: "label-safe", text: "Runs on a copy · live data untouched" },
};

function LabelChip({ kind, text }) {
  const label = LABELS[kind];
  const Icon = label.icon;
  return <span className={`label-chip ${label.className}`}><Icon size={13} aria-hidden="true" /> {text || label.text}</span>;
}

function PageHeader({ eyebrow, title, topic, children, labels = [] }) {
  return (
    <header className="page-header">
      {eyebrow && <span className="eyebrow">{eyebrow}</span>}
      <h1>{title} {topic && <HelpTip topic={topic} label={title} />}</h1>
      {children && <p>{children}</p>}
      {labels.length > 0 && <div className="labels">{labels.map((kind) => <LabelChip key={kind} kind={kind} />)}</div>}
    </header>
  );
}

// A table that scrolls on its own, so wide tables never push the page sideways.
function TableScroll({ label, tall = false, children }) {
  return (
    <>
      <div className={`table-wrap ${tall ? "tall" : ""}`} role="region" aria-label={label} tabIndex={0}>{children}</div>
      <p className="scroll-hint">Swipe the table sideways to see every column.</p>
    </>
  );
}

export { LabelChip, PageHeader, TableScroll };
