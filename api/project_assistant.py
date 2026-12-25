import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd

from agents.kpi_catalog import JUDGED_KEYS, KPI_BY_KEY, KPI_KEYS
from agents.kpi_model import judge
from api.data_sources import DATA_DIR, TOWERS

from config.settings import API_ERRORS, describe_status_error, generate_text, get_configured_model, provider_label

KNOWLEDGE_BASE_FILE = Path(__file__).resolve().parents[1] / "knowledge_base" / "project_knowledge.json"
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "can", "do", "does", "for",
    "from", "how", "i", "in", "is", "it", "me", "of", "on", "or", "please",
    "current", "tell", "that", "the", "this", "to", "was", "what", "when", "where",
    "which", "who", "why", "with", "you", "your",
}
BROAD_QUESTIONS = (
    "everything",
    "full use case",
    "overview",
    "about this project",
    "about the project",
    "about this use case",
    "about the use case",
    "what is this",
    "what can this",
    "what does this",
    "what does the project",
    "what data",
    "which data",
    "what datasets",
    "which datasets",
    "explain the project",
    "explain this project",
    "explain the use case",
    "features",
    "tell me about",
)
BROAD_FACT_IDS = {
    "overview",
    "workflow",
    "agent-pipeline",
    "architecture",
    "telemetry",
    "kpi-detection",
    "live-telemetry",
    "ai-and-routing",
    "project-chatbot",
    "safety-and-limitations",
    "setup",
    "dashboard-ui",
}


GREETING = re.compile(
    r"^(?:hi|hello|hey|hii+|good (?:morning|afternoon|evening)|thanks|thank you|ok|okay)[\s!.?]*$",
    re.IGNORECASE,
)
FALLBACK_SENTENCES = 5
MIN_FALLBACK_SENTENCES = 3


def _terms(text: str) -> set[str]:
    return {
        term
        for term in re.findall(r"[a-z0-9]+", text.casefold())
        if len(term) > 2 and term not in STOP_WORDS
    }


def load_knowledge_base() -> list[dict[str, Any]]:
    with KNOWLEDGE_BASE_FILE.open(encoding="utf-8") as file:
        knowledge = json.load(file)
    if not isinstance(knowledge, list) or not all(isinstance(item, dict) for item in knowledge):
        raise ValueError("Project knowledge base must be a JSON array of fact records.")
    return knowledge


def _dataset_facts(tower_id: str | None, selected_row: int | None) -> list[dict[str, Any]]:
    facts = []
    for location_id, location in TOWERS.items():
        frame = pd.read_csv(location["file"])
        verdicts = [judge(row) for row in frame[KPI_KEYS].to_dict("records")]
        means = frame.mean(numeric_only=True)
        flagged = sum(bool(verdict["bad_kpis"]) for verdict in verdicts)
        source = location["file"].relative_to(DATA_DIR.parent).as_posix()
        averages = ", ".join(f"{KPI_BY_KEY[key].name} {means[key]:.1f} {KPI_BY_KEY[key].unit}".strip() for key in JUDGED_KEYS)
        facts.append({
            "id": f"snapshot-{location_id}",
            "title": f"Current CSV summary for {location['name']}",
            "keywords": [location_id, location["name"], location["area"], "dataset csv snapshot average incidents count records"],
            "sources": [source, "agents/kpi_model.py"],
            "content": (
                f"{location['name']} ({location['area']}) has {len(frame)} KPI windows, each the average of 15 "
                f"measurements from the workbook. The anomaly model finds {flagged} of them unusual enough to be a "
                f"problem. Averages: {averages}. The windows are played on a demo schedule; the original measurement "
                "times are kept in the capture files. The data has no subscriber counts, SLA impact or coordinates."
            ),
        })
        if location_id == tower_id and selected_row is not None:
            if selected_row >= len(frame):
                raise ValueError(f"Selected record {selected_row + 1} does not exist in {location['name']}.")
            row, verdict = frame.iloc[selected_row], verdicts[selected_row]
            metrics = ", ".join(f"{key}={row[key]:g}" for key in KPI_KEYS)
            issues = ", ".join(KPI_BY_KEY[key].label for key in verdict["bad_kpis"]) or "nothing unusual enough to act on"
            facts.append({
                "id": f"selected-record-{location_id}-{selected_row}",
                "title": f"Selected KPI record {selected_row + 1} from {location['name']}",
                "keywords": [location_id, location["name"], f"record {selected_row + 1}", f"row {selected_row + 1}",
                             "selected incident KPI values issue"],
                "sources": [source, "agents/kpi_model.py"],
                "content": (
                    f"{location['name']} CSV record {selected_row + 1} has {metrics}. The anomaly model rates it worse "
                    f"than {verdict['risk']}% of past windows and points at: {issues}. The record number is its "
                    "one-based position in the CSV; the API row_index is zero-based."
                ),
            })
    return facts


def _score_fact(query_terms: set[str], fact: dict[str, Any]) -> int:
    query_terms = {_stem(term) for term in query_terms}
    title_terms = _stems(fact.get("title", ""))
    keyword_terms = _stems(" ".join(fact.get("keywords", [])))
    content_terms = _stems(fact.get("content", ""))
    return sum(
        4 if term in keyword_terms else 2 if term in title_terms else 1 if term in content_terms else 0
        for term in query_terms
    )


def _is_follow_up(question: str) -> bool:
    normalized = " ".join(question.casefold().split())
    return bool(
        re.match(
            r"^(?:why|how|when|where|which|what)(?:\s+(?:is|does|did|was|were|can|should)\s+(?:it|that|this|they)|\s+about\s+(?:it|that|this|the previous|the selected))?[?.!]*$",
            normalized,
        )
        or re.match(r"^(?:tell me more|explain that|go on|and then)[?.!]*$", normalized)
    )


def retrieve_facts(
    question: str,
    facts: list[dict[str, Any]],
    limit: int = 6,
) -> list[dict[str, Any]]:
    normalized_question = " ".join(question.casefold().split())
    mentioned = {key for key, item in TOWERS.items() if re.search(rf"\b{item['name']}\b", question, re.IGNORECASE)}
    if mentioned:
        # "Mumbai" should retrieve Mumbai's data, not every location's.
        facts = [
            fact for fact in facts
            if not fact["id"].startswith(("snapshot-", "selected-record-"))
            or any(fact["id"].endswith(tower_id) or f"-{tower_id}-" in fact["id"] for tower_id in mentioned)
        ]
        focused = [fact for fact in facts if fact["id"].startswith("snapshot-")]
    else:
        focused = []
    if any(phrase in normalized_question for phrase in BROAD_QUESTIONS):
        selected = [
            fact for fact in facts
            if fact["id"] in BROAD_FACT_IDS or fact["id"].startswith("snapshot-")
        ]
        return selected[:20]

    query_terms = _terms(question)
    if not query_terms:
        return []

    ranked = [
        (score, index, fact)
        for index, fact in enumerate(facts)
        if (score := _score_fact(query_terms, fact)) >= 2
    ]
    ranked.sort(key=lambda result: (-result[0], result[1]))
    results = [fact for _, _, fact in ranked[:limit]]
    for fact in reversed(focused):
        if fact in results:
            results.remove(fact)
        results.insert(0, fact)
    return results[:limit]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9`])", text) if part.strip()]


def _stem(term: str) -> str:
    for suffix in ("ation", "ing", "ion", "ed", "es", "s"):
        if term.endswith(suffix) and len(term) - len(suffix) >= 4:
            return term[: -len(suffix)]
    return term


def _stems(text: str) -> set[str]:
    return {_stem(term) for term in _terms(text)}


def fallback_answer(question: str, matches: list[dict[str, Any]], source_ids: dict[str, str]) -> str:
    """Answer from the retrieved facts' most relevant sentences, without a model."""
    query_stems = _stems(question)
    candidates = []
    for rank, fact in enumerate(matches):
        for position, sentence in enumerate(_sentences(fact.get("content", ""))):
            overlap = len(query_stems & _stems(sentence))
            candidates.append((overlap, -rank, -position, sentence, fact["id"]))
    candidates.sort(reverse=True)
    chosen = [item for item in candidates[:FALLBACK_SENTENCES] if item[0] > 0]
    if len(chosen) < MIN_FALLBACK_SENTENCES:
        # Too thin: add the best-ranked fact's opening sentences for context.
        opening = sorted((item for item in candidates if item[1] == 0), key=lambda item: -item[2])
        for item in opening:
            if len(chosen) >= MIN_FALLBACK_SENTENCES:
                break
            if item not in chosen:
                chosen.append(item)
    # Keep the original reading order: by fact rank, then position in the fact.
    chosen.sort(key=lambda item: (-item[1], -item[2]))
    return " ".join(f"{sentence} [{source_ids[fact_id]}]" for _, _, _, sentence, fact_id in chosen)


def answer_project_question(
    question: str,
    history: list[dict[str, str]],
    tower_id: str | None = None,
    selected_row: int | None = None,
) -> dict[str, Any]:
    if tower_id is not None and tower_id not in TOWERS:
        raise ValueError("Unknown tower context.")
    if GREETING.match(question.strip()):
        return {
            "answer": (
                "Hi! Ask me about the use case, AI detection, the location data, forecasting, "
                "routing, tower placement, spectrum allocation, the AI agents, or how to run the project."
            ),
            "sources": [],
            "grounded": False,
            "generation": "none",
        }

    facts = load_knowledge_base()
    model_fact = next((fact for fact in facts if fact["id"] == "ai-and-routing"), None)
    if model_fact is not None:
        model_name = get_configured_model()
        if model_name:
            model_fact["content"] += (
                f" The model ID currently configured in this backend is {model_name} "
                f"(provider: {provider_label()}; the API key is not included)."
            )
        else:
            model_fact["content"] += (
                " The exact model ID is environment-specific and is read from .env; "
                "no model ID is currently configured in this process."
            )
    facts.extend(_dataset_facts(tower_id, selected_row))
    recent_history = history[-6:]
    prior_user_questions = (
        [turn["content"] for turn in recent_history if turn["role"] == "user"][-2:]
        if _is_follow_up(question)
        else []
    )
    retrieval_question = " ".join(prior_user_questions + [question])
    matches = retrieve_facts(retrieval_question, facts)
    if not matches:
        return {
            "answer": (
                "I couldn't find that detail in the project code or knowledge base, so I don't want "
                "to guess. I can answer questions about the use case, dashboard, AI detection, "
                "CSV data, APIs, AI provider integration, routing heuristic, setup, and current limitations."
            ),
            "sources": [],
            "grounded": False,
            "generation": "none",
        }

    source_records = []
    source_ids = {}
    for index, fact in enumerate(matches, start=1):
        source_id = f"S{index}"
        source_ids[fact["id"]] = source_id
        source_records.append({
            "id": source_id,
            "title": fact["title"],
            "paths": fact.get("sources", []),
        })

    context = "\n\n".join(
        f"[{source_ids[fact['id']]}] {fact['title']}\n{fact['content']}"
        for fact in matches
    )
    conversation = "\n".join(
        f"{turn['role'].upper()}: {turn['content']}"
        for turn in recent_history
    )
    prompt = (
        f"PROJECT KNOWLEDGE (retrieved from this repository):\n{context}\n\n"
        f"RECENT CHAT (context only; not verified project evidence):\n{conversation or '(none)'}\n\n"
        f"USER QUESTION:\n{question}"
    )
    try:
        answer = generate_text(
            prompt,
            instructions=ASSISTANT_INSTRUCTIONS,
            max_output_tokens=700,
        )
    except (*API_ERRORS, RuntimeError) as exc:
        # The facts are already retrieved, so answer from them instead of failing.
        return {
            "answer": fallback_answer(retrieval_question, matches, source_ids),
            "sources": source_records,
            "grounded": True,
            "generation": "retrieval_fallback",
            "notice": f"AI is unavailable ({_failure_reason(exc)}), so this answer quotes the matching project facts.",
        }
    if not answer or not answer.strip():
        raise RuntimeError("The project assistant received an empty model response.")
    return {
        "answer": answer,
        "sources": source_records,
        "grounded": True,
        "generation": "ai",
    }


def _failure_reason(exc: Exception) -> str:
    status_code = getattr(exc, "status_code", None)
    if status_code is not None:
        return describe_status_error(status_code, getattr(exc, "message", ""))
    return str(exc).strip() or type(exc).__name__


ASSISTANT_INSTRUCTIONS = (
    "You are the HybridQuantumAI_5g6g_KPI_Prediction_routing project assistant. Use the supplied repository facts "
    "as your only evidence. Conversation history is context, not verified evidence. "
    "Do not invent project features, KPI limits, data, integrations, or operational "
    "capabilities. If the facts do not contain the answer, say the project does not document "
    "it. Clearly distinguish implemented behavior from suggestions. This is a demo using "
    "CSV windows of supplied measurements and a simulated live feed, not real radio telemetry."
    " Nothing applies changes to a live network. "
    "Be direct and clear, and cite supporting sources inline using their [S#] labels."
)
