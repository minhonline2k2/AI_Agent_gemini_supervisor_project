from typing import Literal
from pydantic import BaseModel, Field


class ApprovalRequest(BaseModel):
    action_proposal_id: str
    decision: Literal["approved", "canceled"]
    decided_by: str = "operator"


class DiagnosticResultPayload(BaseModel):
    task_id: str
    agent_id: str
    tool_name: str
    status: Literal["success", "failed", "timeout"]
    output: dict = {}
    executed_at: str
    duration_ms: int = 0


class HeartbeatPayload(BaseModel):
    agent_id: str
    hostname: str
    version: str = "1.0.0"
    status: str = "healthy"
    timestamp: str


class SupervisorAnalysisOutput(BaseModel):
    agent: Literal["supervisor_incident_agent"] = "supervisor_incident_agent"
    severity: Literal["critical", "high", "medium", "low"]
    instance: str
    service: str
    detected_state: Literal["RUNNING", "STOPPED", "EXITED", "FATAL", "BACKOFF", "STARTING", "UNKNOWN"]
    root_cause_category: Literal[
        "APP_CRASH",
        "CONFIG_ERROR",
        "DEPENDENCY_DOWN",
        "PORT_CONFLICT",
        "PERMISSION_ERROR",
        "FILE_NOT_FOUND",
        "RESOURCE_EXHAUSTED",
        "PROCESS_FLAPPING",
        "MANUAL_STOP_OR_DEPLOY",
        "UNKNOWN",
    ]
    root_cause_summary: str
    evidence: list[str] = []
    impact: str = ""
    recommended_actions: list[str] = []
    safe_commands_to_run: list[str] = []
    commands_requiring_approval: list[str] = []
    confidence: float = Field(ge=0.0, le=1.0)
