import { useState } from "react";
import { ArrowLeft, BookOpen, CircleHelp, ExternalLink } from "lucide-react";
import { HELP_ORDER, HELP_TOPICS } from "./helpContent.js";

// "?" icon. Hover or focus shows a short explanation and a link to the full page.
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
            Full explanation: why, how to read it, rows, columns and every term <ExternalLink size={11} />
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
      <a className="help-back" href="#/help"><ArrowLeft size={13} /> All help topics</a>
      <h1>{topic.title}</h1>
      <p className="help-lead">{topic.short}</p>
      <h3>Why this section exists</h3>
      <p>{topic.why}</p>
      <h3>How to read it</h3>
      <ol>{topic.how.map((step) => <li key={step}>{step}</li>)}</ol>
      {topic.rows && (<><h3>What each row is</h3><p>{topic.rows}</p></>)}
      {topic.columns && (
        <>
          <h3>{topic.rows ? "What each column means" : "Parts"}</h3>
          <table className="help-table">
            <thead><tr><th>{topic.rows ? "Column" : "Part"}</th><th>Meaning</th></tr></thead>
            <tbody>{topic.columns.map((item) => <tr key={item.name}><td><strong>{item.name}</strong></td><td>{item.meaning}</td></tr>)}</tbody>
          </table>
        </>
      )}
      <h3>Every term explained</h3>
      <dl className="help-terms">
        {topic.terms.map((item) => (
          <div key={item.term}><dt>{item.term}</dt><dd>{item.definition}</dd></div>
        ))}
      </dl>
    </article>
  );
}

function HelpPage({ topicId }) {
  if (topicId) return <div className="page help-page"><TopicPage id={topicId} /></div>;
  const glossary = new Map();
  HELP_ORDER.forEach((id) => HELP_TOPICS[id].terms.forEach((item) => {
    if (!glossary.has(item.term)) glossary.set(item.term, item.definition);
  }));
  return (
    <div className="page help-page">
      <div className="help-intro">
        <BookOpen size={20} />
        <div>
          <h1>Help and glossary</h1>
          <p>Every section of the dashboard has a <CircleHelp size={13} /> icon. Hover it for a short explanation, or open the full page below.</p>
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
      <h2 className="glossary-title">A to Z glossary</h2>
      <dl className="help-terms glossary">
        {[...glossary.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([term, definition]) => (
          <div key={term}><dt>{term}</dt><dd>{definition}</dd></div>
        ))}
      </dl>
    </div>
  );
}

export { HelpPage, HelpTip, SectionTitle };
