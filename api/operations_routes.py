"""Endpoints for the operations dashboard and the Human approval tab."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

import pandas as pd

from agents.action_plan import ACTIONS, CONFLICTS, KPI_LABELS
from agents.batch_source import read_batch
from agents.kpi_catalog import CONTEXT_COLUMNS, KPI_BY_KEY, KPI_KEYS
from agents.kpi_model import judge
from agents.operations import OperationsCoordinator
from api.approver_auth import require_approver

router = APIRouter(prefix="/api/ops")
coordinator = OperationsCoordinator()


class ScheduleRequest(BaseModel):
    mode: Literal["off", "demo", "real"]


class DecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "request_changes"]
    solution: Literal["ai", "quantum"] | None = None
    comment: str = Field(default="", max_length=1000)
    approver: str | None = Field(default=None, max_length=80)


class WorkRequest(BaseModel):
    status: Literal["in_progress", "resolved"]
    note: str = Field(default="", max_length=1000)
    by: str | None = Field(default=None, max_length=80)


def _summary(incident) -> dict:
    recommended = incident.comparison.recommended if incident.comparison else None
    return {
        "id": incident.id,
        "tower_id": incident.tower_id,
        "tower_name": incident.tower_name,
        "window_file": incident.window_file,
        "window_start": incident.window_start,
        "status": incident.status,
        "severity": incident.severity,
        "risk_score": incident.risk_score,
        "detection_status": incident.detection.status,
        "flags": incident.detection.flags,
        "summary": incident.detection.summary,
        "detected_by": incident.detection.generation,
        "recommended": recommended,
        "winner": incident.comparison.winner if incident.comparison else None,
        "approver_name": incident.approver_name,
        "assignee": incident.decision.assignee if incident.decision else None,
        "recurrences": len(incident.recurrences),
        "updated_at": incident.updated_at,
    }


@router.get("/status")
def ops_status():
    return coordinator.status()


@router.post("/batches/next")
async def process_next_batch():
    try:
        processed = await coordinator.process_next_batch()
    except LookupError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return processed.model_dump(mode="json")


@router.post("/schedule")
async def set_schedule(request: ScheduleRequest):
    await coordinator.set_schedule(request.mode)
    return coordinator.status()


@router.post("/reset")
async def reset(role: str = Depends(require_approver)):
    """Clears every incident, so it needs a signed-in team member. The audit trail is kept."""
    await coordinator.reset(role)
    from agents.qiskit_backend import runner  # incident ids start again at INC-0001
    runner.clear()
    return coordinator.status()


@router.get("/incidents")
def list_incidents(status: str | None = None):
    items = [
        _summary(incident) for incident in reversed(coordinator.incidents.values())
        if status is None or incident.status == status
    ]
    return items


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: str):
    try:
        return coordinator.get(incident_id).model_dump(mode="json")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/incidents/{incident_id}/decision")
async def decide(incident_id: str, request: DecisionRequest, role: str = Depends(require_approver)):
    try:
        incident = await coordinator.decide(
            incident_id, request.decision, request.solution, request.comment, request.approver, signer_role=role,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return incident.model_dump(mode="json")


@router.post("/incidents/{incident_id}/work")
async def update_work(incident_id: str, request: WorkRequest, role: str = Depends(require_approver)):
    try:
        incident = await coordinator.update_work(incident_id, request.status, request.note, request.by, signer_role=role)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return incident.model_dump(mode="json")


@router.get("/team")
def team():
    return coordinator.team


@router.get("/events")
def events(limit: int = Query(default=40, ge=1, le=300)):
    return list(coordinator.events)[:limit]


@router.get("/agents")
def agents():
    return coordinator.agent_catalog()


@router.get("/actions")
def actions():
    return {
        "kpi_labels": KPI_LABELS,
        "actions": [
            {
                "id": action.id, "title": action.title, "description": action.description,
                "owner_role": action.owner_role, "cost": action.cost, "risk": action.risk,
                "effects": action.effects,
            }
            for action in ACTIONS
        ],
        "conflicts": [{"pair": sorted(pair), "penalty": penalty} for pair, penalty in CONFLICTS.items()],
    }


@router.get("/batches")
def list_batches():
    files = coordinator.files()
    return [
        {"file": path.name, "index": index, "processed": index < coordinator.cursor}
        for index, path in enumerate(files)
    ]


@router.get("/batches/{file_name}")
def get_batch(file_name: str):
    path = next((item for item in coordinator.files() if item.name == file_name), None)
    if path is None:  # only names from the allowlisted folder are accepted
        raise HTTPException(status_code=404, detail="Unknown capture file.")
    frame = pd.read_csv(path)
    window = read_batch(path, 0)
    rows = []
    for _, row in frame.iterrows():
        rows.append({
            "timestamp": str(row["timestamp"]),
            "tower_id": row["tower_id"],
            "measured_at": str(row["measured_at"]),
            **{key: float(row[key]) for key in KPI_KEYS},
            **{key: str(row[key]) for key in CONTEXT_COLUMNS},
        })
    return {
        "file": path.name,
        "window_start": window.window_start,
        "rows": rows,
        "averages": [
            {"tower_id": t.tower_id, "tower_name": t.tower_name, "samples": t.samples,
             **t.reading.kpis.model_dump(),
             "flags": [KPI_BY_KEY[key].label for key in judge(t.reading.kpis.model_dump())["bad_kpis"]]}
            for t in window.towers
        ],
    }

