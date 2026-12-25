import { useState } from "react";
import { ArrowLeft, ArrowRight, Atom, CircleHelp, Database, ExternalLink, LayoutDashboard, Lightbulb } from "lucide-react";
import { HELP_ORDER, HELP_TOPICS } from "./helpContent.js";

function HelpTip({ topic, label }) {
  const [open, setOpen] = useState(false);
  const content = HELP_TOPICS[topic];
  if (!content) return null;
  const onKeyDown = (event) => { if (event.key === "Escape") setOpen(false); };
  return (
    <span
      className="help-tip"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
      onKeyDown={onKeyDown}
    >
      <button type="button" className="help-icon" aria-label={`What is ${typeof label === "string" ? label : content.title}?`} aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        <CircleHelp size={14} />
      </button>
      {open && (
        <span className="help-pop" role="tooltip">
          <strong>{content.title}</strong>
          <span>{content.short}</span>
          <a href={`#/help/${topic}`}>
            Key details <ExternalLink size={11} />
          </a>
        </span>
      )}
    </span>
  );
}

function SectionTitle({ eyebrow, title, topic, children }) {
  return (
    <div className="section-title">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2>{title} <HelpTip topic={topic} label={title} /></h2>
      </div>
      {children && <div className="section-actions">{children}</div>}
    </div>
  );
}

function TopicPage({ id }) {
  const topic = HELP_TOPICS[id];
  if (!topic) return <p>Unknown help topic.</p>;
  return (
    <article className="help-article">
      <nav className="help-nav" aria-label="Back">
        <a className="help-back" href="#/help"><ArrowLeft size={15} /> All key concepts</a>
        <a className="help-back" href="#/ops"><LayoutDashboard size={15} /> Back to Operations</a>
      </nav>
      <h1>{topic.title}</h1>
      <p className="help-lead">{topic.short}</p>
      {topic.formula && <pre className="help-formula">{topic.formula}</pre>}
      {topic.sections.map((section) => (
        <section key={section.title}>
          <h3>{section.title}</h3>
          {section.body && <p>{section.body}</p>}
          {section.bullets && <ul>{section.bullets.map((item) => <li key={item}>{item}</li>)}</ul>}
        </section>
      ))}
    </article>
  );
}

function HelpPage({ topicId }) {
  if (topicId) return <div className="page help-page"><TopicPage id={topicId} /></div>;
  return (
    <div className="page help-page">
      {/* Written out here rather than with PageHeader: ui.jsx imports this file, so importing it back would make a cycle. */}
      <header className="page-header">
        <span className="eyebrow">Learn</span>
        <h1>Key concepts</h1>
        <p>Short, plain-English explanations of KPI analysis, AI, quantum optimization, security and network planning. The <CircleHelp size={15} aria-label="help" /> buttons across the app open the same topics.</p>
        <div className="labels">
          <span className="label-chip label-demo"><Database size={13} aria-hidden="true" /> Demo CSV data · 8 locations</span>
          <span className="label-chip label-quantum"><Atom size={13} aria-hidden="true" /> Quantum is simulated on a normal computer</span>
          <span className="label-chip label-advisory"><Lightbulb size={13} aria-hidden="true" /> Advisory only · no real equipment changed</span>
        </div>
      </header>
      <div className="help-grid">
        {HELP_ORDER.map((id) => (
          <a key={id} className="help-card" href={`#/help/${id}`}>
            <strong>{HELP_TOPICS[id].title} <ArrowRight size={16} aria-hidden="true" /></strong>
            <span>{HELP_TOPICS[id].short}</span>
          </a>
        ))}
      </div>
    </div>
  );
}

export { HelpPage, HelpTip, SectionTitle };
