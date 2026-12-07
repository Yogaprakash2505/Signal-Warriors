import { useState } from "react";
import { ArrowLeft, BookOpen, CircleHelp, ExternalLink } from "lucide-react";
import { HELP_ORDER, HELP_TOPICS } from "./helpContent.js";

function HelpTip({ topic, label }) {
  const [open, setOpen] = useState(false);
  const content = HELP_TOPICS[topic];
  if (!content) return null;
  return (
    <span
      className="help-tip"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
    >
      <button type="button" className="help-icon" aria-label={`What is ${label || content.title}?`} aria-expanded={open}>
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
      <a className="help-back" href="#/help"><ArrowLeft size={13} /> Key concepts</a>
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
      <div className="help-intro">
        <BookOpen size={20} />
        <div>
          <h1>Key concepts</h1>
          <p>The essential points about KPI analysis, AI, quantum optimization, security, and network planning.</p>
        </div>
      </div>
      <div className="help-grid">
        {HELP_ORDER.map((id) => (
          <a key={id} className="help-card" href={`#/help/${id}`}>
            <strong>{HELP_TOPICS[id].title}</strong>
            <span>{HELP_TOPICS[id].short}</span>
          </a>
        ))}
      </div>
    </div>
  );
}

export { HelpPage, HelpTip, SectionTitle };
