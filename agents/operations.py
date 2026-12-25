"""OperationsCoordinator: runs the whole use case.

Every 15 minutes (or faster in demo mode, or on demand) it takes the next
capture file and ingests it. The AI DetectionAgent judges all locations in one
call, and an incident opens where it finds a problem or the forecast expects one. Each new
incident runs the agent graph (analyzer -> AI + quantum solutions ->
comparison -> reviewer), then waits for a human decision in the Human
approval tab. An approved plan is assigned to the responsible engineer, who
moves it to in progress and resolved; the brief is written after the
decision and updated as the work progresses.

Every agent plan and human action is signed with ML-DSA-65 into a
hash-chained audit trail (agents/audit_trail.py). A plan can only be approved
if it still matches the version the agents signed. A high-severity plan needs
signed votes from 2 of 3 people (agents/quorum.py), so one stolen code or key
cannot approve it. After every capture file, 2 of 3 witness keys sign a
checkpoint of the audit trail.

State is kept in memory: restarting the API starts the demo again. "Start
over" clears the incidents but never the audit trail.
"""

import asyncio
import json
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from agents.action_plan import Problem, build_problem
from agents.analyzer_agent import AnalyzerAgent, AnalyzerOutput
from agents.audit_trail import AuditTrail, plan_digest
from agents.base import AgentEvent, KPIReading, KPIValues
from agents.batch_source import BATCH_DIR, BatchWindow, IngestAgent, SecureTransfer, TowerWindow, list_batch_files
from agents.brief_agent import BriefAgent, BriefInput, BriefOutput, Decision, build_sections
from agents.comparison_agent import ComparisonAgent, ComparisonOutput
from agents.detection_agent import DetectionAgent, DetectionOutput
from agents.forecast_agent import MAX_HISTORY
from agents.graph_agent import build_incident_graph
from agents.placement_agent import PlacementAgent
from agents.routing_agent import RoutingAgent
from agents.spectrum_agent import SpectrumAgent
from agents.optimizer_agent import AISolution, OptimizerAgent, approval_policy, owner_for
from agents.quantum_agent import QuantumAgent, QuantumSolution
from agents.quorum import QUORUM_MEMBERS, QUORUM_THRESHOLD, Vote, cast_vote, check_certificate, team_policy
from agents.pq_crypto import signer
from agents.reviewer_agent import ReviewerAgent, ReviewerOutput
from api.data_sources import DATA_DIR, TOWERS

TEAM_FILE = DATA_DIR / "team.json"
SCHEDULE_SECONDS = {"demo": 30, "real": 15 * 60}
SUPERVISOR_ROLE = "noc_shift_manager"  # may act on any incident
NO_INCIDENT = "-"  # audit records about the whole demo, not one incident
SYSTEM_IDENTITY = "system"  # key used by the agents and the auto-approval policy
OPEN_STATUSES = {"analyzing", "awaiting_approval", "approved", "in_progress"}

StageKey = Literal["detection", "analyzer", "optimizer", "quantum", "comparison", "reviewer", "approval", "work", "brief"]
StageStatus = Literal["pending", "running", "done", "ai_unavailable", "waiting", "skipped", "error"]
STAGES: list[tuple[str, str, str]] = [
    ("detection", "DetectionAgent", "Detect / predict incident"),
    ("analyzer", "AnalyzerAgent", "Analyze likely cause"),
    ("optimizer", "OptimizerAgent", "AI solution"),
    ("quantum", "QuantumAgent", "Quantum solution"),
    ("comparison", "ComparisonAgent", "Compare AI vs quantum"),
    ("reviewer", "ReviewerAgent", "Review"),
    ("approval", "Human", "Human approval"),
    ("work", "Engineer", "Assigned engineer works on it"),
    ("brief", "BriefAgent", "Brief"),
]
AGENT_STAGE = {agent: key for key, agent, _ in STAGES}


def load_team() -> dict:
    return json.loads(TEAM_FILE.read_text(encoding="utf-8"))["roles"]


class Stage(BaseModel):
    key: StageKey
    agent: str
    label: str
    status: StageStatus = "pending"
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: float | None = None
    summary: str | None = None


class LogEntry(BaseModel):
    at: datetime
    actor: str
    action: str
    note: str = ""


class Recurrence(BaseModel):
    window_file: str
    window_start: datetime
    status: str
    flags: list[str]


class Quorum(BaseModel):
    """2-of-3 signed approval for high-severity incidents."""
    members: list[str]
    names: dict[str, str]
    threshold: int
    votes: list[Vote] = Field(default_factory=list)
    policy_fingerprint: str = ""
    certificate: dict | None = None


class Incident(BaseModel):
    id: str
    tower_id: str
    tower_name: str
    window_file: str
    window_start: datetime
    status: Literal["analyzing", "awaiting_approval", "approved", "in_progress", "resolved", "rejected", "error"]
    severity: str
    risk_score: int
    reading: KPIReading
    worst: KPIValues
    trend: list[KPIReading] = Field(default_factory=list)
    mix: dict[str, dict[str, int]] = Field(default_factory=dict)
    detection: DetectionOutput
    problem: Problem
    analysis: AnalyzerOutput | None = None
    ai: AISolution | None = None
    quantum: QuantumSolution | None = None
    comparison: ComparisonOutput | None = None
    reviewer: ReviewerOutput | None = None
    approval_required: bool = True
    approval_reason: str = ""
    approver_role: str
    approver_name: str
    quorum: Quorum | None = None
    decision: Decision | None = None
    assignee_key: str | None = None
    brief: BriefOutput | None = None
    stages: list[Stage]
    log: list[LogEntry] = Field(default_factory=list)
    recurrences: list[Recurrence] = Field(default_factory=list)
    rework_count: int = 0
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class ProcessedWindow(BaseModel):
    file: str
    window_start: datetime
    processed_at: datetime
    rows: int
    towers: dict[str, str]  # tower_id -> healthy | incident | predicted
    new_incidents: list[str]
    transfer: SecureTransfer | None = None


class TowerStatus(BaseModel):
    tower_id: str
    tower_name: str
    area: str
    window: TowerWindow | None = None
    detection: DetectionOutput | None = None
    open_incident: str | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


class OperationsCoordinator:
    def __init__(self, batch_dir: Path = BATCH_DIR):
        self.batch_dir = batch_dir
        self.team = load_team()
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()
        self._scheduler_task: asyncio.Task | None = None
        self.events: deque[dict] = deque(maxlen=300)
        sink = self._on_event
        self.ingest_agent = IngestAgent(sink, batch_dir)
        self.detection_agent = DetectionAgent(sink)
        self.agents = {
            "AnalyzerAgent": AnalyzerAgent(sink),
            "OptimizerAgent": OptimizerAgent(sink),
            "QuantumAgent": QuantumAgent(sink),
            "ComparisonAgent": ComparisonAgent(sink),
            "ReviewerAgent": ReviewerAgent(sink),
        }
        self.brief_agent = BriefAgent(sink)
        self.audit = AuditTrail()
        self._vote_comments: dict[str, list[str]] = {}
        self.reset_state()

    # ---- state -------------------------------------------------------
    def reset_state(self) -> None:
        self.cursor = 0
        self.processed: list[ProcessedWindow] = []
        self.history: dict[str, list[KPIReading]] = {tower_id: [] for tower_id in TOWERS}
        self.latest: dict[str, TowerStatus] = {
            tower_id: TowerStatus(tower_id=tower_id, tower_name=tower["name"], area=tower["area"])
            for tower_id, tower in TOWERS.items()
        }
        self.incidents: dict[str, Incident] = {}
        self.schedule_mode: Literal["off", "demo", "real"] = "off"
        self.next_run_at: datetime | None = None
        self.events.clear()

    async def reset(self, signer_role: str) -> None:
        """Start again from the first file. The audit trail is kept and records who did it."""
        await self.set_schedule("off")
        async with self._lock:  # let a file that is being read finish first
            for task in list(self._tasks):
                task.cancel()
            cleared, files = len(self.incidents), self.cursor
            self.reset_state()
        name, _ = self._person(signer_role)
        self.audit.append(NO_INCIDENT, "Started over", name, signer_role, signer_role,
                          {"note": f"Cleared {cleared} incident(s) after {files} file(s); incident numbers start again."})

    def files(self) -> list[Path]:
        return list_batch_files(self.batch_dir)

    def _on_event(self, event: AgentEvent) -> None:
        self.events.appendleft(event.model_dump(mode="json"))
        incident = self.incidents.get(event.run_id)
        stage_key = AGENT_STAGE.get(event.agent)
        if incident is None or stage_key is None:
            return
        stage = next(item for item in incident.stages if item.key == stage_key)
        stage.status = "running" if event.status == "running" else (
            "error" if event.status == "error" else event.status
        )
        stage.started_at = event.started_at
        stage.finished_at = event.finished_at
        stage.duration_ms = event.duration_ms
        stage.summary = event.error if event.status == "error" else (event.output_summary or event.error)
        incident.updated_at = _now()

    def _stage(self, incident: Incident, key: str) -> Stage:
        return next(item for item in incident.stages if item.key == key)

    def _log(self, incident: Incident, actor: str, action: str, note: str = "") -> None:
        incident.log.append(LogEntry(at=_now(), actor=actor, action=action, note=note))
        incident.updated_at = _now()

    def _person(self, role: str) -> tuple[str, str]:
        person = self.team.get(role, {"name": role, "title": role})
        return person["name"], person["title"]

    # ---- batches -----------------------------------------------------
    def status(self) -> dict:
        files = self.files()
        counts = {key: 0 for key in ("analyzing", "awaiting_approval", "approved", "in_progress", "resolved", "rejected", "error")}
        for incident in self.incidents.values():
            counts[incident.status] += 1
        return {
            "batch_dir": "data/batches",
            "files_total": len(files),
            "files_processed": self.cursor,
            "next_file": files[self.cursor].name if self.cursor < len(files) else None,
            "schedule_mode": self.schedule_mode,
            "schedule_seconds": SCHEDULE_SECONDS.get(self.schedule_mode),
            "next_run_at": self.next_run_at,
            "processed": [item.model_dump(mode="json") for item in reversed(self.processed[-12:])],
            "towers": [item.model_dump(mode="json") for item in self.latest.values()],
            "incident_counts": counts,
            "pending_approvals": counts["awaiting_approval"],
        }

    async def process_next_batch(self) -> ProcessedWindow:
        async with self._lock:
            files = self.files()
            if self.cursor >= len(files):
                raise LookupError("All capture files have been processed. Reset to start again.")
            path = files[self.cursor]
            seq = self.cursor
            window: BatchWindow = await self.ingest_agent.run({"file": path.name, "seq": seq}, run_id=f"batch:{path.name}")
            batch = await self.detection_agent.run(
                {"locations": [
                    {"window": item, "history": self.history[item.tower_id][-(MAX_HISTORY - 1):]} for item in window.towers
                ]},
                run_id=f"batch:{path.name}",
            )
            self.cursor += 1  # only now: a file paused during the AI call is read again
            tower_states, new_ids = {}, []
            for tower_window, detection in zip(window.towers, batch.locations):
                tower_id = tower_window.tower_id
                history = self.history[tower_id]
                trend = history[-6:]
                history.append(tower_window.reading)
                tower_states[tower_id] = detection.status
                status = self.latest[tower_id]
                status.window, status.detection = tower_window, detection
                if detection.status == "healthy":
                    continue
                open_incident = self._open_incident(tower_id)
                if open_incident:
                    open_incident.recurrences.append(Recurrence(
                        window_file=path.name, window_start=window.window_start,
                        status=detection.status, flags=detection.flags,
                    ))
                    open_incident.updated_at = _now()
                    continue
                incident = self._create_incident(tower_window, detection, trend, window)
                new_ids.append(incident.id)
                self._spawn(self._run_graph(incident.id, start="analyzer"))
            for tower_id, status in self.latest.items():
                found = self._open_incident(tower_id)
                status.open_incident = found.id if found else None
            processed = ProcessedWindow(
                file=path.name, window_start=window.window_start, processed_at=_now(),
                rows=window.rows, towers=tower_states, new_incidents=new_ids, transfer=window.transfer,
            )
            self.processed.append(processed)
            self.audit.checkpoint(window=path.name)
            return processed

    def _open_incident(self, tower_id: str) -> Incident | None:
        return next(
            (item for item in reversed(self.incidents.values())
             if item.tower_id == tower_id and item.status in OPEN_STATUSES),
            None,
        )

    def _create_incident(self, tower_window: TowerWindow, detection: DetectionOutput, trend, window: BatchWindow) -> Incident:
        number = len(self.incidents) + 1
        incident_id = f"INC-{number:04d}"
        approver_role = "noc_shift_manager" if detection.severity == "high" else "duty_engineer"
        approver_name, _ = self._person(approver_role)
        quorum = None
        if detection.severity == "high":
            names = {role: self._person(role)[0] for role in QUORUM_MEMBERS}
            policy, _ = team_policy(self.team)
            quorum = Quorum(members=list(QUORUM_MEMBERS), names=names, threshold=QUORUM_THRESHOLD,
                            policy_fingerprint=policy.root_fingerprint)
            approver_name = f"any {QUORUM_THRESHOLD} of " + ", ".join(name.split()[0] for name in names.values())
        stages = [Stage(key=key, agent=agent, label=label) for key, agent, label in STAGES]
        stages[0].status = "done" if detection.generation == "ai" else "ai_unavailable"
        stages[0].finished_at = _now()
        stages[0].summary = detection.summary
        now = _now()
        incident = Incident(
            id=incident_id,
            tower_id=tower_window.tower_id,
            tower_name=tower_window.tower_name,
            window_file=window.file,
            window_start=window.window_start,
            status="analyzing",
            severity=detection.severity,
            risk_score=detection.risk_score,
            reading=tower_window.reading,
            worst=tower_window.worst,
            trend=trend,
            mix=tower_window.mix,
            detection=detection,
            problem=build_problem(detection),
            approver_role=approver_role,
            approver_name=approver_name,
            quorum=quorum,
            stages=stages,
            created_at=now,
            updated_at=now,
        )
        self._log(incident, "DetectionAgent", "Incident opened", detection.summary)
        self.incidents[incident_id] = incident
        return incident

    def _spawn(self, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def wait_idle(self) -> None:
        """Wait for background agent work (used by tests)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    # ---- agent graph -------------------------------------------------
    async def _run_graph(self, incident_id: str, start: str, feedback: str | None = None) -> None:
        incident = self.incidents[incident_id]
        try:
            graph = build_incident_graph(self.agents, start=start)
            state = {
                "incident_id": incident.id,
                "reading": incident.reading,
                "worst": incident.worst,
                "detection": incident.detection,
                "trend": incident.trend,
                "mix": incident.mix,
                "problem": incident.problem,
                "human_feedback": feedback,
                "analysis": incident.analysis,
                "quantum": incident.quantum,
            }
            result = await graph.ainvoke({key: value for key, value in state.items() if value is not None})
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # keep the incident visible with the error
            incident.status = "error"
            incident.error = str(exc)
            self._log(incident, "System", "Agent workflow failed", str(exc))
            return
        incident.analysis = result["analysis"]
        incident.ai = result["ai"]
        incident.quantum = result["quantum"]
        incident.comparison = result["comparison"]
        incident.reviewer = result["reviewer"]
        self._sign_plans(incident)
        self.audit.checkpoint(window=incident.window_file)  # witnesses cover the new signed plans
        self._route_for_approval(incident)

    # ---- signatures --------------------------------------------------
    def _sign_plans(self, incident: Incident) -> None:
        for kind, plan in (("ai", incident.ai), ("quantum", incident.quantum)):
            self.audit.append(
                incident.id, "Plan signed", "OptimizerAgent" if kind == "ai" else "QuantumAgent", SYSTEM_IDENTITY, SYSTEM_IDENTITY,
                {"solution": kind, "plan_digest": plan_digest(incident.id, kind, plan),
                 "actions": [action.title for action in plan.actions], "score": plan.evaluation.score},
            )

    def _check_plan_signature(self, incident: Incident, kind: str) -> str:
        plan = incident.ai if kind == "ai" else incident.quantum
        record = self.audit.latest_plan(incident.id, kind)
        digest = plan_digest(incident.id, kind, plan)
        if record is None or self.audit.check_record(record) or record.detail.get("plan_digest") != digest:
            raise ValueError("The plan no longer matches the version the agents signed, so it cannot be approved.")
        return digest

    def _authorize(self, incident: Incident, role: str | None, allowed: set[str], what: str) -> None:
        if role is not None and role not in allowed | {SUPERVISOR_ROLE}:
            names = " or ".join(sorted({self._person(item)[0] for item in allowed | {SUPERVISOR_ROLE} if item}))
            raise PermissionError(f"Only {names} may {what} {incident.id}.")

    def _recommended(self, incident: Incident):
        return incident.ai if incident.comparison.recommended == "ai" else incident.quantum

    def _route_for_approval(self, incident: Incident) -> None:
        recommended = self._recommended(incident)
        ids = [item.id for item in recommended.actions]
        ai_says = incident.ai.human_approval_required if incident.ai.generation == "ai" else None
        required, reason = approval_policy(ids, incident.detection, ai_says)
        if incident.reviewer.verdict == "needs_attention":
            required, reason = True, "The reviewer flagged issues that a human must check."
        incident.approval_required, incident.approval_reason = required, reason
        approval = self._stage(incident, "approval")
        if required:
            incident.status = "awaiting_approval"
            approval.status = "waiting"
            if incident.quorum:
                approval.summary = (f"Needs signed votes from {incident.approver_name} "
                                    f"(0 of {incident.quorum.threshold} so far). {reason}")
            else:
                approval.summary = f"Waiting for {incident.approver_name} ({self._person(incident.approver_role)[1]}). {reason}"
            self._log(incident, "ReviewerAgent", "Sent for human approval", reason)
            return
        approval.status = "skipped"
        approval.summary = reason
        digest = self._check_plan_signature(incident, incident.comparison.recommended)
        self.audit.append(incident.id, "Auto-approved", "Policy", SYSTEM_IDENTITY, SYSTEM_IDENTITY,
                          {"solution": incident.comparison.recommended, "plan_digest": digest, "reason": reason})
        self._apply_decision(incident, Decision(
            decision="auto_approved",
            solution=incident.comparison.recommended,
            approver="Policy",
            approver_role="Automatic low-risk approval",
            decided_at=_now(),
        ))

    # ---- human actions -----------------------------------------------
    def get(self, incident_id: str) -> Incident:
        incident = self.incidents.get(incident_id)
        if incident is None:
            raise KeyError("Incident not found.")
        return incident

    async def decide(self, incident_id: str, decision: str, solution: str | None, comment: str,
                     approver: str | None, signer_role: str | None = None) -> Incident:
        """signer_role is the signed-in team member (from the API); None is for internal use and tests."""
        incident = self.get(incident_id)
        if incident.status != "awaiting_approval":
            raise ValueError("This incident is not waiting for approval.")
        allowed = set(incident.quorum.members) if incident.quorum else {incident.approver_role}
        self._authorize(incident, signer_role, allowed, "decide on")
        identity = signer_role or incident.approver_role
        name, role_title = self._person(identity) if signer_role else (approver or incident.approver_name, self._person(incident.approver_role)[1])
        if decision == "request_changes":
            if not comment.strip():
                raise ValueError("Write what should change in the comment.")
            self.audit.append(incident.id, "Requested changes", name, identity, identity, {"comment": comment.strip()})
            if incident.quorum:
                incident.quorum.votes, incident.quorum.certificate = [], None  # the plan will change: votes start again
            incident.rework_count += 1
            incident.status = "analyzing"
            for key in ("optimizer", "comparison", "reviewer", "approval"):
                stage = self._stage(incident, key)
                stage.status, stage.summary = "pending", None
            self._log(incident, name, "Requested changes", comment)
            self._spawn(self._run_graph(incident.id, start="optimizer", feedback=comment))
            return incident
        if decision not in ("approve", "reject"):
            raise ValueError("Unknown decision.")
        if decision == "approve" and incident.quorum:
            if not self._quorum_vote(incident, identity, name, solution or incident.comparison.recommended, comment):
                return incident
            names = [incident.quorum.names[role] for role in incident.quorum.certificate["signers"]]
            self._apply_decision(incident, Decision(
                decision="approved", solution=incident.quorum.votes[0].solution,
                approver=" + ".join(names),
                approver_role=f"{incident.quorum.threshold}-of-{len(incident.quorum.members)} approval group",
                comment=" / ".join(v for v in (self._vote_comments.pop(incident.id, []) or []) if v),
                decided_at=_now(),
            ))
            return incident
        if decision == "approve":
            chosen = solution or incident.comparison.recommended
            digest = self._check_plan_signature(incident, chosen)
            self.audit.append(incident.id, "Approved", name, identity, identity,
                              {"solution": chosen, "plan_digest": digest, "comment": comment.strip()})
        else:
            self.audit.append(incident.id, "Rejected", name, identity, identity, {"comment": comment.strip()})
        self._apply_decision(incident, Decision(
            decision="approved" if decision == "approve" else "rejected",
            solution=(solution or incident.comparison.recommended) if decision == "approve" else None,
            approver=name,
            approver_role=role_title,
            comment=comment.strip(),
            decided_at=_now(),
        ))
        return incident

    def _quorum_vote(self, incident: Incident, identity: str, name: str, chosen: str, comment: str) -> bool:
        """Add one signed vote. Returns True once enough different members signed the same plan."""
        quorum = incident.quorum
        if identity not in quorum.members:
            raise PermissionError(f"Only members of the approval group may vote on {incident.id}.")
        if any(vote.role == identity for vote in quorum.votes):
            raise ValueError(f"{name} has already signed. Another member of the group must add the next vote.")
        if quorum.votes and quorum.votes[0].solution != chosen:
            first = quorum.votes[0]
            raise ValueError(f"{first.name} approved the {'AI' if first.solution == 'ai' else 'quantum'} solution. "
                             "Approve the same plan, or ask for changes or reject.")
        digest = self._check_plan_signature(incident, chosen)
        vote = cast_vote(signer(identity), identity, name, incident.id, chosen, digest)
        quorum.votes.append(vote)
        self._vote_comments.setdefault(incident.id, []).append(comment.strip())
        policy, root_public = team_policy(self.team)
        result = check_certificate(policy, root_public, incident.id, chosen, digest, quorum.votes)
        self.audit.append(incident.id, "Approval vote", name, identity, identity,
                          {"solution": chosen, "plan_digest": digest, "vote": f"{result['valid']} of {quorum.threshold}",
                           "comment": comment.strip()})
        approval = self._stage(incident, "approval")
        if not result["ok"]:
            waiting = [quorum.names[role].split()[0] for role in quorum.members if role not in result["signers"]]
            approval.summary = (f"{result['valid']} of {quorum.threshold} signed votes ({name} signed). "
                                f"Waiting for one more from {' or '.join(waiting)}.")
            self._log(incident, name, f"Signed approval vote {result['valid']} of {quorum.threshold}", comment)
            incident.updated_at = _now()
            return False
        quorum.certificate = {key: result[key] for key in ("ok", "valid", "needed", "signers", "certificate_bytes")}
        self.audit.append(incident.id, "Approved by group", "Approval group", "quorum", SYSTEM_IDENTITY,
                          {"solution": chosen, "plan_digest": digest, "signers": result["signers"],
                           "rule": f"{quorum.threshold} of {len(quorum.members)}", "certificate_bytes": result["certificate_bytes"],
                           "policy_root": policy.root_fingerprint})
        return True

    def _apply_decision(self, incident: Incident, decision: Decision) -> None:
        approval, work = self._stage(incident, "approval"), self._stage(incident, "work")
        if decision.decision == "rejected":
            incident.status = "rejected"
            approval.status, approval.summary = "done", f"Rejected by {decision.approver}."
            work.status, work.summary = "skipped", "No work: the plan was rejected."
            self._log(incident, decision.approver, "Rejected", decision.comment)
        else:
            chosen = incident.ai if decision.solution == "ai" else incident.quantum
            role = owner_for([item.id for item in chosen.actions], incident.detection)
            name, title = self._person(role)
            decision.assignee, decision.assignee_role = name, title
            incident.assignee_key = role
            incident.status = "approved"
            if decision.decision == "approved":
                approval.status = "done"
                approval.summary = f"Approved by {decision.approver}: {'AI' if decision.solution == 'ai' else 'quantum'} solution."
                self._log(incident, decision.approver, f"Approved the {'AI' if decision.solution == 'ai' else 'quantum'} solution", decision.comment)
            else:
                self._log(incident, "Policy", "Auto-approved (low-risk plan)")
            work.status, work.summary = "waiting", f"Assigned to {name} ({title}); not started yet."
            self._log(incident, "System", "Assigned", f"{name} ({title})")
        incident.decision = decision
        approval.finished_at = _now()
        self._spawn(self._write_brief(incident.id))

    def _brief_input(self, incident: Incident) -> BriefInput:
        return BriefInput(
            incident_id=incident.id,
            window_start=incident.window_start,
            detection=incident.detection,
            analysis=incident.analysis,
            ai=incident.ai,
            quantum=incident.quantum,
            comparison=incident.comparison,
            reviewer=incident.reviewer,
            decision=incident.decision,
            work_status=incident.status,
        )

    async def _write_brief(self, incident_id: str) -> None:
        incident = self.incidents[incident_id]
        try:
            incident.brief = await self.brief_agent.run(self._brief_input(incident), run_id=incident.id)
        except Exception as exc:
            self._stage(incident, "brief").status = "error"
            self._log(incident, "BriefAgent", "Brief failed", str(exc))

    async def update_work(self, incident_id: str, status: str, note: str, by: str | None,
                          signer_role: str | None = None) -> Incident:
        incident = self.get(incident_id)
        if incident.status == status or (incident.status == "resolved" and status == "in_progress"):
            return incident  # repeated click: already there, nothing to do
        self._authorize(incident, signer_role, {incident.assignee_key} if incident.assignee_key else set(), "update the work on")
        allowed = {"approved": {"in_progress", "resolved"}, "in_progress": {"resolved"}}
        if status not in allowed.get(incident.status, set()):
            labels = {"awaiting_approval": "is still waiting for approval", "rejected": "was rejected",
                      "analyzing": "is still being analysed"}
            raise ValueError(f"{incident.id} {labels.get(incident.status, 'cannot be updated')}, so its work status cannot change.")
        name = self._person(signer_role)[0] if signer_role else (by or (incident.decision.assignee if incident.decision else "Engineer"))
        identity = signer_role or incident.assignee_key or SYSTEM_IDENTITY
        self.audit.append(incident.id, "Started work" if status == "in_progress" else "Resolved", name, identity, identity,
                          {"status": status, "note": note.strip()})
        incident.status = status
        work = self._stage(incident, "work")
        if status == "in_progress":
            work.status = "running"
            work.started_at = _now()
            work.summary = f"{name} started the work."
            self._log(incident, name, "Started work", note)
        else:
            work.status = "done"
            work.finished_at = _now()
            work.summary = f"{name} marked it resolved."
            self._log(incident, name, "Resolved", note)
        if incident.brief:
            incident.brief.sections = build_sections(self._brief_input(incident))
        return incident

    # ---- scheduler ---------------------------------------------------
    async def set_schedule(self, mode: str) -> None:
        if mode not in ("off", "demo", "real"):
            raise ValueError("Unknown schedule mode.")
        if self._scheduler_task:
            self._scheduler_task.cancel()
            self._scheduler_task = None
        self.schedule_mode = mode
        self.next_run_at = None
        if mode != "off":
            self._scheduler_task = asyncio.create_task(self._scheduler(SCHEDULE_SECONDS[mode]))

    async def _scheduler(self, seconds: int) -> None:
        try:
            while True:
                self.next_run_at = datetime.fromtimestamp(_now().timestamp() + seconds, timezone.utc)
                await asyncio.sleep(seconds)
                # A free AI plan can need over a minute for a file with many incidents:
                # wait for them, so the queue cannot grow without end.
                while any(i.status == "analyzing" for i in self.incidents.values()):
                    await asyncio.sleep(1)
                try:
                    await self.process_next_batch()
                except LookupError:
                    self.schedule_mode, self.next_run_at, self._scheduler_task = "off", None, None
                    return
        except asyncio.CancelledError:
            pass

    def agent_catalog(self) -> list[dict]:
        agents = [
            self.ingest_agent, self.detection_agent, *self.agents.values(), self.brief_agent,
            RoutingAgent(), PlacementAgent(), SpectrumAgent(),
        ]
        return [
            {"name": agent.name, "role": agent.role, "uses_llm": agent.uses_llm}
            for agent in agents
        ]
