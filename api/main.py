from contextlib import asynccontextmanager
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from agents.base import KPIValues
from agents.pq_crypto import approver_store
from config.settings import CONNECTION_ERRORS, STATUS_ERRORS, TIMEOUT_ERRORS, describe_status_error, provider_label
from api.data_sources import TOWERS
from agents.kpi_catalog import KPI_BY_KEY
from agents.kpi_model import judge
from api.experiment_routes import router as experiment_router
from api.live_routes import router as live_router
from api.project_assistant import answer_project_question
from api.operations_routes import coordinator, router as operations_router
from api.network_routes import router as network_router
from api.security_routes import router as security_router
from api.lab_routes import router as lab_router
from api.qiskit_routes import router as qiskit_router
from agents.forecast_agent import MAX_HISTORY, forecast_kpis


@asynccontextmanager
async def lifespan(_: FastAPI):
    approver_store(coordinator.team)
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(operations_router)
app.include_router(network_router)
app.include_router(security_router)
app.include_router(lab_router)
app.include_router(qiskit_router)
app.include_router(live_router)
app.include_router(experiment_router)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1500)


class ProjectChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)
    tower_id: str | None = None
    selected_row: int | None = Field(default=None, ge=0)


def get_tower(tower_id: str) -> dict:
    tower = TOWERS.get(tower_id)
    if tower is None:
        raise HTTPException(status_code=404, detail="Unknown tower.")
    if not tower["file"].is_file():
        raise HTTPException(status_code=500, detail="Tower dataset is missing.")
    return tower


@app.get("/api/towers")
def list_towers():
    return [
        {
            "id": tower_id,
            "name": tower["name"],
            "area": tower["area"],
        }
        for tower_id, tower in TOWERS.items()
    ]


@app.post("/api/chat")
def chat_about_project(request: ProjectChatRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be blank.")
    if request.tower_id is not None and request.tower_id not in TOWERS:
        raise HTTPException(status_code=404, detail="Unknown tower context.")
    if request.selected_row is not None and request.tower_id is None:
        raise HTTPException(status_code=422, detail="A tower context is required for a selected record.")

    history = [
        {"role": turn.role, "content": turn.content}
        for turn in request.history[-8:]
    ]
    try:
        return answer_project_question(
            question=question,
            history=history,
            tower_id=request.tower_id,
            selected_row=request.selected_row,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TIMEOUT_ERRORS as exc:
        raise HTTPException(status_code=504, detail="The AI provider request timed out.") from exc
    except CONNECTION_ERRORS as exc:
        raise HTTPException(status_code=502, detail=f"Could not connect to {provider_label()}. Check your network.") from exc
    except STATUS_ERRORS as exc:
        raise HTTPException(
            status_code=502,
            detail=describe_status_error(exc.status_code, getattr(exc, "message", "")),
        ) from exc


@app.get("/api/towers/{tower_id}/snapshot")
def tower_snapshot(tower_id: str):
    tower = get_tower(tower_id)
    frame = pd.read_csv(tower["file"])
    records = []

    for row_index, row in frame.iterrows():
        data = {key: float(row[key]) for key in KPIValues.model_fields}
        if "timestamp" in row:
            data["timestamp"] = str(row["timestamp"])
        verdict = judge(data)  # the anomaly model: one AI call per row would be too many
        records.append({
            "row_index": int(row_index),
            "data": data,
            "issues": [KPI_BY_KEY[key].label for key in verdict["bad_kpis"]],
            "risk": verdict["risk"],
            "severity": verdict["severity"],
        })

    total = len(records)
    mean = frame.mean(numeric_only=True)
    incident_count = sum(bool(record["issues"]) for record in records)
    return {
        "tower": {
            "id": tower_id,
            "name": tower["name"],
            "area": tower["area"],
        },
        "source": "static_csv",
        "rows_total": total,
        "incident_count": incident_count,
        "health_score": round(max(0, 100 * (1 - incident_count / total)), 1) if total else 100,
        "averages": {
            "signal": round(float(mean["Signal"]), 1),
            "download": round(float(mean["Download"]), 1),
            "latency": round(float(mean["Latency"]), 1),
            "dropped": round(float(mean["Dropped"]), 1),
        },
        "records": records,
    }


@app.get("/api/towers/{tower_id}/forecast")
def tower_forecast(tower_id: str, horizon: int = Query(default=8, ge=1, le=24)):
    """Forecast the readings after the end of the tower's CSV history."""
    tower = get_tower(tower_id)
    frame = pd.read_csv(tower["file"]).tail(MAX_HISTORY)
    if "timestamp" not in frame.columns:
        raise HTTPException(status_code=500, detail="Tower dataset has no timestamp column.")
    rows = [
        {key: float(row[key]) for key in KPIValues.model_fields}
        for _, row in frame.iterrows()
    ]
    timestamps = [value.to_pydatetime() for value in pd.to_datetime(frame["timestamp"], utc=True)]
    result = forecast_kpis(rows, timestamps, horizon=horizon)
    return {
        "tower": {"id": tower_id, "name": tower["name"], "area": tower["area"]},
        "source": "static_csv",
        **result.model_dump(mode="json"),
    }
