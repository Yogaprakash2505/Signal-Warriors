"""Run an incident's quantum circuit with Qiskit: IBM's simulator, or a real IBM quantum computer."""

import asyncio
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from agents.qiskit_backend import SHOT_CHOICES, qiskit_status, runner
from agents.quantum_agent import problem_qubo
from api.approver_auth import signed_in_role
from api.operations_routes import coordinator

router = APIRouter(prefix="/api/qiskit")


class RunRequest(BaseModel):
    target: Literal["simulator", "ibm"] = "simulator"
    shots: int = 1000


@router.get("/status")
def status():
    return {**qiskit_status(), "shot_choices": list(SHOT_CHOICES)}


def _incident(incident_id: str):
    try:
        return coordinator.get(incident_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/incidents/{incident_id}/runs")
async def list_runs(incident_id: str):
    _incident(incident_id)
    runs = await asyncio.to_thread(runner.for_incident, incident_id)
    return [run.model_dump(mode="json") for run in runs]


@router.post("/incidents/{incident_id}/runs")
async def start_run(incident_id: str, request: RunRequest,
                    x_approver_role: str | None = Header(default=None),
                    x_approver_code: str | None = Header(default=None)):
    incident = _incident(incident_id)
    if request.shots not in SHOT_CHOICES:
        raise HTTPException(status_code=422, detail=f"Shots must be one of {', '.join(map(str, SHOT_CHOICES))}.")
    if request.target == "ibm":  # uses the team's IBM quantum minutes, so only signed-in people may send jobs
        signed_in_role(x_approver_role, x_approver_code)
    engine_bits = incident.quantum.details.report.bfdcqo.bits if incident.quantum else ""
    seed = sum(ord(ch) for ch in incident_id)  # same seed as the QuantumAgent
    run = await asyncio.to_thread(runner.start, incident_id, problem_qubo(incident.problem), request.target,
                                  request.shots, seed, engine_bits)
    return run.model_dump(mode="json")
