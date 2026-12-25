"""LangGraph workflow for one incident.

    analyzer -> optimizer (AI solution) --\
             -> quantum  (BF-DCQO solution) --> comparison -> reviewer

Human approval, the engineer's work and the brief happen after this graph,
driven by people through the Human approval tab (see agents/operations.py).
A "request changes" decision re-enters the graph at the optimizer.
"""

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph


class IncidentState(TypedDict, total=False):
    incident_id: str
    reading: Any
    worst: Any
    detection: Any
    trend: list
    mix: dict
    problem: Any
    human_feedback: str | None
    analysis: Any
    ai: Any
    quantum: Any
    comparison: Any
    reviewer: Any


def build_incident_graph(agents: dict, start: str = "analyzer"):
    async def analyze(state: IncidentState):
        output = await agents["AnalyzerAgent"].run({
            "incident_id": state["incident_id"],
            "reading": state["reading"],
            "worst": state["worst"],
            "detection": state["detection"],
            "trend": state.get("trend", []),
            "mix": state.get("mix", {}),
        }, run_id=state["incident_id"])
        return {"analysis": output}

    async def optimize(state: IncidentState):
        output = await agents["OptimizerAgent"].run({
            "incident_id": state["incident_id"],
            "detection": state["detection"],
            "analysis": state["analysis"],
            "problem": state["problem"],
            "human_feedback": state.get("human_feedback"),
        }, run_id=state["incident_id"])
        return {"ai": output}

    async def quantum(state: IncidentState):
        output = await agents["QuantumAgent"].run({
            "incident_id": state["incident_id"],
            "problem": state["problem"],
        }, run_id=state["incident_id"])
        return {"quantum": output}

    async def compare(state: IncidentState):
        output = await agents["ComparisonAgent"].run({
            "incident_id": state["incident_id"],
            "problem": state["problem"],
            "ai": state["ai"],
            "quantum": state["quantum"],
        }, run_id=state["incident_id"])
        return {"comparison": output}

    async def review(state: IncidentState):
        output = await agents["ReviewerAgent"].run({
            "incident_id": state["incident_id"],
            "reading": state["reading"],
            "detection": state["detection"],
            "analysis": state["analysis"],
            "ai": state["ai"],
            "quantum": state["quantum"],
            "comparison": state["comparison"],
        }, run_id=state["incident_id"])
        return {"reviewer": output}

    graph = StateGraph(IncidentState)
    graph.add_node("optimizer", optimize)
    graph.add_node("comparison", compare)
    graph.add_node("reviewer", review)
    if start == "analyzer":
        graph.add_node("analyzer", analyze)
        graph.add_node("quantum", quantum)
        graph.set_entry_point("analyzer")
        graph.add_edge("analyzer", "optimizer")
        graph.add_edge("analyzer", "quantum")
        graph.add_edge(["optimizer", "quantum"], "comparison")
    elif start == "optimizer":
        # Rework after "request changes": the analysis and quantum result are
        # kept (the quantum problem does not depend on the human comment).
        graph.set_entry_point("optimizer")
        graph.add_edge("optimizer", "comparison")
    else:
        raise ValueError(f"Unknown start node {start}")
    graph.add_edge("comparison", "reviewer")
    graph.add_edge("reviewer", END)
    return graph.compile()
