"""Simulated live telemetry as Server-Sent Events, and the KPI catalog with its learned limits."""

import asyncio
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from agents.kpi_catalog import KPI_BY_KEY
from agents.kpi_model import model, public_limits
from agents.live_stream import LiveNetwork

router = APIRouter()


@router.get("/api/kpis")
def kpis():
    """Names, units and what the anomaly model learned as normal for each KPI."""
    learned = model()
    return {
        "trained_windows": learned["trained_windows"], "trained_samples": learned["trained_samples"],
        "kpis": [{**item, "name": KPI_BY_KEY[item["key"]].name, "unit": KPI_BY_KEY[item["key"]].unit} for item in public_limits()],
    }


@router.get("/api/live")
async def live(request: Request, interval: float = Query(2.0, ge=0.5, le=10.0, description="Seconds between readings")):
    network = LiveNetwork()

    async def events():
        yield "retry: 3000\n\n"
        while not await request.is_disconnected():
            yield f"data: {json.dumps(network.tick())}\n\n"
            await asyncio.sleep(interval)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
