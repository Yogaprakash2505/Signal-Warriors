import { useEffect, useRef, useState } from "react";
import { BookOpen, Bot, LoaderCircle, MessageCircle, Send, User, X } from "lucide-react";

const INITIAL_MESSAGE = {
  role: "assistant",
  content: "Hi! I’m the Signal Warriors project assistant. Ask about the use case, the dashboard, KPI limits, the demo data, AI, quantum, security or how to run it. I answer from project files and show my sources.",
  sources: [],
};

const SUGGESTED_QUESTIONS = [
  "Explain the use case",
  "Where is AI used, and which model powers it?",
  "How are incidents detected?",
  "Is the telemetry live?",
  "How do I run the project?",
];

function formatErrorDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      if (typeof item === "string") return item;
      if (!item || typeof item !== "object") return String(item);
      const location = Array.isArray(item.loc) ? item.loc.join(".") : "";
      const message = typeof item.msg === "string" ? item.msg : "";
      return [location, message].filter(Boolean).join(": ") || JSON.stringify(item);
    }).filter(Boolean).join("; ");
  }
  if (detail && typeof detail === "object") {
    for (const key of ["message", "msg", "detail"]) {
      if (typeof detail[key] === "string") return detail[key];
    }
    return JSON.stringify(detail);
  }
  return "";
}

async function submitQuestion(payload) {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = formatErrorDetail(result.detail);
    throw new Error(detail || `Assistant request failed (${response.status}).`);
  }
  if (typeof result.answer !== "string") {
    throw new Error("The project assistant returned an invalid response.");
  }
  return result;
}

function ProjectAssistant({ open, onClose, towerId, selectedRow }) {
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    inputRef.current?.focus();
    function onKeyDown(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [messages, busy]);

  async function ask(question) {
    const text = question.trim();
    if (!text || busy) return;

    const history = messages
      .slice(-8)
      .map(({ role, content }) => ({ role, content: content.slice(0, 1500) }));
    setMessages((current) => [...current, { role: "user", content: text }]);
    setDraft("");
    setError("");
    setBusy(true);

    try {
      const result = await submitQuestion({
        question: text,
        history,
        tower_id: towerId,
        selected_row: selectedRow,
      });
      setMessages((current) => [...current, {
        role: "assistant",
        content: result.answer,
        sources: result.sources || [],
        grounded: result.grounded,
        notice: result.notice,
      }]);
    } catch (cause) {
      setError(cause.message);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  if (!open) return null;

  return (
    <div className="chat-layer">
      <button className="chat-backdrop" type="button" onClick={onClose} aria-label="Close project assistant" />
      <aside className="chat-drawer" role="dialog" aria-modal="true" aria-labelledby="project-chat-title">
        <header className="chat-header">
          <div className="chat-avatar"><Bot size={20} /></div>
          <div className="chat-title">
            <h2 id="project-chat-title">Project assistant</h2>
            <span><i /> Grounded in project files</span>
          </div>
          <button className="chat-close" type="button" onClick={onClose} aria-label="Close assistant"><X size={19} /></button>
        </header>

        <div className="chat-context">
          <span>Context</span>
          <strong>{towerId ? towerId.replace("-", " ").toUpperCase() : "Project knowledge"}</strong>
          {selectedRow !== null && selectedRow !== undefined && <strong>KPI row {selectedRow + 1}</strong>}
        </div>

        <div className="chat-messages" aria-live="polite">
          {messages.map((message, index) => (
            <div className={`chat-message-row ${message.role === "user" ? "chat-user-row" : ""}`} key={`${index}-${message.role}`}>
              {message.role === "assistant" && <span className="message-avatar"><Bot size={15} /></span>}
              <div className={`chat-bubble ${message.role === "user" ? "chat-user-bubble" : "chat-assistant-bubble"}`}>
                {message.notice && <div className="chat-notice" role="status">{message.notice}</div>}
                <p>{message.content}</p>
                {message.sources?.length > 0 && (
                  <details className="message-sources">
                    <summary><BookOpen size={13} /> Sources ({message.sources.length})</summary>
                    <div className="source-list">
                      {message.sources.map((source) => (
                        <div className="source-item" key={`${source.id}-${source.title}`}>
                          <strong>[{source.id}] {source.title}</strong>
                          {source.paths.map((path) => <code key={path}>{path}</code>)}
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
              {message.role === "user" && <span className="message-avatar user-message-avatar"><User size={14} /></span>}
            </div>
          ))}
          {messages.length === 1 && (
            <div className="suggested-questions">
              <span>TRY ASKING</span>
              {SUGGESTED_QUESTIONS.map((question) => (
                <button type="button" key={question} onClick={() => ask(question)} disabled={busy}>
                  {question}
                </button>
              ))}
            </div>
          )}
          {busy && (
            <div className="chat-message-row">
              <span className="message-avatar"><Bot size={15} /></span>
              <div className="chat-thinking"><LoaderCircle size={15} /> Checking project knowledge…</div>
            </div>
          )}
          {error && <div className="chat-error" role="alert">{error}</div>}
          <div ref={messagesEndRef} />
        </div>

        <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); ask(draft); }}>
          <textarea
            ref={inputRef}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                ask(draft);
              }
            }}
            placeholder="Ask anything about this project…"
            maxLength={1500}
            rows={2}
            disabled={busy}
            aria-label="Your question"
          />
          <div className="composer-bottom">
            <span>Project facts only · AI can still make mistakes</span>
            <button type="submit" disabled={busy || !draft.trim()} aria-label="Send question">
              {busy ? <LoaderCircle size={17} className="chat-spinner" /> : <Send size={16} />}
            </button>
          </div>
        </form>
      </aside>
    </div>
  );
}

function AssistantLauncher({ onClick }) {
  return (
    <button className="assistant-launcher" type="button" onClick={onClick} aria-label="Ask about this project" aria-haspopup="dialog">
      <MessageCircle size={20} aria-hidden="true" />
      <span>Ask about this project</span>
    </button>
  );
}

export { AssistantLauncher, ProjectAssistant };
