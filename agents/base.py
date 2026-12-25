import asyncio
import inspect
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Callable, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

from config.settings import API_ERRORS, STATUS_ERRORS, describe_status_error, generate_text, get_api_key, get_configured_model, key_name


AgentStatus = Literal["idle", "running", "done", "error", "ai_unavailable"]


class KPIValues(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Same keys and order as agents/kpi_catalog.py
    Signal: float
    Download: float
    Upload: float
    Latency: float
    Jitter: float
    Ping: float
    Congestion: float
    Dropped: float
    Handovers: float
    Video: float
    VoNR: float
    Temperature: float
    Battery: float
    DataUsed: float
    Duration: float


class KPIReading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int = Field(ge=0)
    timestamp: datetime
    tower_id: str
    source: Literal["replay", "simulated"]
    scenario: str
    row_index: int | None = Field(default=None, ge=0)
    kpis: KPIValues


class AgentEvent(BaseModel):
    run_id: str
    agent: str
    tower_id: str | None = None
    status: AgentStatus
    started_at: datetime
    finished_at: datetime | None = None
    duration_ms: float | None = None
    input_summary: str
    output_summary: str | None = None
    error: str | None = None


EventSink = Callable[[AgentEvent], Any]


def parse_json_object(response: str) -> dict[str, Any]:
    if not isinstance(response, str):
        raise ValueError("Model response must be text containing a JSON object.")
    content = response.strip()
    fenced_json = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced_json:
        content = fenced_json.group(1).strip()
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        raise ValueError("Model response must be a JSON object.")
    return parsed


class BaseAgent:
    name: ClassVar[str] = "Agent"
    role: ClassVar[str] = "Agent role is not documented."
    uses_llm: ClassVar[bool] = False
    deterministic: ClassVar[bool] = True
    input_model: ClassVar[type[BaseModel]] = BaseModel
    output_model: ClassVar[type[BaseModel]] = BaseModel

    def __init__(self, event_sink: EventSink | None = None):
        self.event_sink = event_sink

    async def process(self, payload: BaseModel) -> BaseModel:
        raise NotImplementedError

    async def _emit(self, event: AgentEvent) -> None:
        if self.event_sink is None:
            return
        result = self.event_sink(event)
        if inspect.isawaitable(result):
            await result

    @staticmethod
    def _reading_summary(reading: KPIReading) -> str:
        tower_label = reading.tower_id.replace("-", " ").title()
        source = "CSV replay" if reading.source == "replay" else "simulated sample"
        return (
            f"{tower_label}, reading #{reading.seq} ({source}); "
            f"network latency {reading.kpis.Latency:g} ms, "
            f"dropped connections {reading.kpis.Dropped:g}%."
        )

    def _input_summary(self, payload: BaseModel) -> str:
        reading = getattr(payload, "reading", None)
        if isinstance(reading, KPIReading):
            summary = self._reading_summary(reading)
            flags = getattr(payload, "flags", [])
            if flags:
                summary += f" Flags: {', '.join(flags)}."
            return summary

        tower_id = getattr(payload, "tower_id", None)
        seq = getattr(payload, "seq", None)
        mode = getattr(payload, "mode", None)
        if tower_id is not None and seq is not None:
            mode_label = "CSV replay" if mode == "replay" else "simulated stream"
            return f"Tower {tower_id}, reading #{seq}; source: {mode_label}."
        return f"{self.name} received its input."

    def _output_summary(self, output: BaseModel) -> str:
        forecast_summary = getattr(output, "forecast_summary", None)
        if forecast_summary:
            return forecast_summary

        severity = getattr(output, "severity", None)
        flags = getattr(output, "flags", None)
        flag_count = getattr(output, "flag_count", None)
        if severity is not None and flags is not None and flag_count is not None:
            source = getattr(output, "decision_source", "ai")
            source_label = (
                "AI assessment"
                if source == "ai"
                else "Deterministic fallback"
            )
            if flags:
                summary = (
                    f"{source_label} found {flag_count} threshold breach(es) "
                    f"({severity}): {', '.join(flags)}."
                )
            else:
                summary = f"{source_label}: no KPI threshold breaches; the reading is healthy."
            assessment = getattr(output, "assessment", None)
            return f"{summary} {assessment}" if assessment else summary

        reading = getattr(output, "reading", None)
        if isinstance(reading, KPIReading):
            tower_label = reading.tower_id.replace("-", " ").title()
            source = "CSV replay" if reading.source == "replay" else "simulated sample"
            return (
                f"Created reading #{reading.seq} for {tower_label} using a {source}; "
                f"network latency {reading.kpis.Latency:g} ms, "
                f"dropped connections {reading.kpis.Dropped:g}%."
            )

        new_incident = getattr(output, "new_incident", None)
        queue = getattr(output, "queue", None)
        if queue is not None:
            if new_incident is None:
                return f"No new incident. The queue contains {len(queue)} incident(s)."
            source = getattr(output, "decision_source", "ai")
            source_label = "AI prioritized" if source == "ai" else "Fallback priority"
            return (
                f"{source_label} '{new_incident.title}' as {new_incident.severity} "
                f"(priority {new_incident.priority_score}/100): "
                f"{new_incident.priority_reason}"
            )

        likely_cause = getattr(output, "likely_cause", None)
        if likely_cause:
            confidence = getattr(output, "confidence", None)
            confidence_text = f" Confidence: {confidence}." if confidence else ""
            return f"Likely cause: {likely_cause.rstrip('.')}.{confidence_text}"

        solution_steps = getattr(output, "solution_steps", None)
        if solution_steps is not None:
            if solution_steps:
                return f"Prepared {len(solution_steps)} advisory step(s). First: {solution_steps[0]}"
            message = getattr(output, "message", None)
            return message or "No advisory steps were generated."

        decision = getattr(output, "decision", None)
        if decision:
            score = getattr(output, "score", None)
            score_text = f" Score: {score:.1f}." if score is not None else ""
            return f"Route recommendation: {decision}.{score_text}"

        verdict = getattr(output, "verdict", None)
        if verdict:
            return f"Review result: {verdict.replace('_', ' ')}."

        title = getattr(output, "title", None)
        summary = getattr(output, "summary", None)
        if title and summary:
            first_sentence = summary.split(". ", 1)[0].strip()
            return f"{title}: {first_sentence}."

        message = getattr(output, "message", None)
        if message:
            return message
        return f"{self.name} completed its step."

    async def run(self, payload: BaseModel | dict[str, Any], run_id: str) -> BaseModel:
        parsed_input = self.input_model.model_validate(payload)
        started_at = datetime.now(timezone.utc)
        input_summary = self._input_summary(parsed_input)
        reading = getattr(parsed_input, "reading", None)
        tower_id = getattr(parsed_input, "tower_id", None) or getattr(reading, "tower_id", None)
        await self._emit(AgentEvent(
            run_id=run_id,
            agent=self.name,
            tower_id=tower_id,
            status="running",
            started_at=started_at,
            input_summary=input_summary,
        ))

        try:
            output = await self.process(parsed_input)
            parsed_output = self.output_model.model_validate(output)
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            await self._emit(AgentEvent(
                run_id=run_id,
                agent=self.name,
                tower_id=tower_id,
                status="error",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=(finished_at - started_at).total_seconds() * 1000,
                input_summary=input_summary,
                error=str(exc),
            ))
            raise

        finished_at = datetime.now(timezone.utc)
        output_message = getattr(parsed_output, "message", None)
        output_summary = self._output_summary(parsed_output)
        if output_summary == output_message:
            output_summary = None
        await self._emit(AgentEvent(
            run_id=run_id,
            agent=self.name,
            tower_id=tower_id,
            status=(
                "ai_unavailable"
                if getattr(parsed_output, "status", None) == "ai_unavailable"
                else "done"
            ),
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=(finished_at - started_at).total_seconds() * 1000,
            input_summary=input_summary,
            output_summary=output_summary,
            error=(
                output_message
                if getattr(parsed_output, "status", None) == "ai_unavailable"
                else None
            ),
        ))
        return parsed_output


class AIUnavailableError(RuntimeError):
    pass


class LLMBaseAgent(BaseAgent):
    uses_llm = True
    deterministic = False
    # Generous: includes waiting for a free slot and rate-limit retries.
    timeout_seconds: ClassVar[float] = 90

    def __init__(self, event_sink: EventSink | None = None, model_semaphore=None):
        super().__init__(event_sink)
        self.model_semaphore = model_semaphore or asyncio.Semaphore(2)

    async def generate_model_text(
        self,
        prompt: str,
        instructions: str,
        max_output_tokens: int = 512,
    ) -> str:
        if not get_api_key():
            raise AIUnavailableError(f"AI is unavailable: {key_name()} is not configured.")
        if not get_configured_model():
            raise AIUnavailableError("AI is unavailable: no model is configured.")

        try:
            async with self.model_semaphore:
                return await asyncio.wait_for(
                    asyncio.to_thread(
                        generate_text,
                        prompt,
                        instructions,
                        max_output_tokens=max_output_tokens,
                        timeout=self.timeout_seconds,
                    ),
                    timeout=self.timeout_seconds,
                )
        except asyncio.TimeoutError as exc:
            raise AIUnavailableError(
                f"AI is unavailable: model request timed out after "
                f"{self.timeout_seconds:g} seconds."
            ) from exc
        except STATUS_ERRORS as exc:
            raise AIUnavailableError(f"AI is unavailable: {describe_status_error(exc.status_code, getattr(exc, "message", ""))}") from exc
        except (*API_ERRORS, RuntimeError) as exc:
            detail = str(exc).strip() or type(exc).__name__
            raise AIUnavailableError(f"AI is unavailable: {detail}") from exc
