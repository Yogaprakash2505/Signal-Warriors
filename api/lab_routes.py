"""Attack lab endpoints. Each one runs one attack against a copy of the
tower-to-NOC link and returns every check the defences made."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agents import attack_lab
from agents.kpi_catalog import KPI_KEYS
from api.data_sources import TOWERS

router = APIRouter(prefix="/api/lab")
Kpi = Literal[tuple(KPI_KEYS)]


def _tower(tower_id: str) -> str:
    if tower_id not in TOWERS:
        raise HTTPException(status_code=404, detail="Unknown tower.")
    return tower_id


class TowerRequest(BaseModel):
    tower_id: str = Field(default="tokyo", max_length=20)


class TamperRequest(TowerRequest):
    parameter: Kpi = "Download"
    value: float = Field(default=700, ge=-1000, le=100000)
    more: dict[Kpi, Annotated[float, Field(ge=-1000, le=100000)]] = Field(default_factory=dict)  # further values to change


class FloodRequest(BaseModel):
    bots: int = Field(default=500, ge=10, le=2000)
    rate_per_bot: int = Field(default=10, ge=1, le=20)


class GuessRequest(BaseModel):
    guesses: int = Field(default=20, ge=6, le=40)


@router.get("/towers")
def towers():
    return [{"id": tower_id, "name": tower["name"], "kpis": attack_lab.tower_kpis(tower_id),
             "problem_keys": attack_lab.problem_keys(tower_id)} for tower_id, tower in TOWERS.items()]


@router.post("/encrypt")
def encrypt(request: TowerRequest):
    return attack_lab.encryption_walkthrough(_tower(request.tower_id))


@router.post("/ddos")
def ddos(request: FloodRequest):
    try:
        return attack_lab.ddos(request.bots, request.rate_per_bot)
    except RuntimeError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


@router.post("/tamper")
def tamper(request: TamperRequest):
    return attack_lab.tamper(_tower(request.tower_id), request.parameter, request.value, request.more)


@router.post("/replay")
def replay(request: TowerRequest):
    return attack_lab.replay(_tower(request.tower_id))


@router.post("/impersonate")
def impersonate(request: TowerRequest):
    return attack_lab.impersonate(_tower(request.tower_id))


@router.post("/harvest")
def harvest(request: TowerRequest):
    return attack_lab.harvest(_tower(request.tower_id))


@router.post("/downgrade")
def downgrade(request: TowerRequest):
    return attack_lab.downgrade(_tower(request.tower_id))


class StealRequest(BaseModel):
    stolen: Literal["noc_shift_manager", "duty_engineer", "rf_engineer"] = "duty_engineer"


@router.post("/steal-key")
def steal_key(request: StealRequest):
    return attack_lab.steal_key(request.stolen)


@router.post("/brute-force")
def brute_force(request: GuessRequest):
    return attack_lab.brute_force(request.guesses)
