from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Text, Float, Integer, DateTime, ForeignKey, Boolean
from sqlalchemy.types import JSON
from database import Base


def now_utc():
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Incident(Base):
    __tablename__ = "incidents"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_number = Column(String(64), unique=True, index=True)
    title = Column(String(255), nullable=False)
    status = Column(String(32), default="new", index=True)
    severity = Column(String(16), default="medium", index=True)
    source = Column(String(64), default="alertmanager")
    alert_type = Column(String(255), default="SupervisorServiceDown")
    instance = Column(String(255), index=True)
    service = Column(String(255), index=True)
    detected_state = Column(String(20), default="UNKNOWN")
    root_cause_category = Column(String(64), default="UNKNOWN")
    root_cause_summary = Column(Text, default="")
    impact = Column(Text, default="")
    llm_confidence = Column(Float, default=0.0)
    llm_summary = Column(Text, default="")
    raw_payload = Column(JSON, default=dict)
    normalized_payload = Column(JSON, default=dict)
    llm_payload = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=now_utc)
    updated_at = Column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    command_id = Column(String(100), index=True)
    command_text = Column(Text, default="")
    output = Column(Text, default="")
    exit_code = Column(Integer, default=0)
    duration_ms = Column(Integer, default=0)
    collected_at = Column(DateTime(timezone=True), default=now_utc)


class ActionProposal(Base):
    __tablename__ = "action_proposals"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    priority = Column(Integer, default=1)
    title = Column(String(255), nullable=False)
    description = Column(Text, default="")
    commands = Column(JSON, default=list)
    expected_effect = Column(Text, default="")
    rollback_commands = Column(JSON, default=list)
    status = Column(String(32), default="pending", index=True)
    approval_required = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=now_utc)
    updated_at = Column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)


class ActionApproval(Base):
    __tablename__ = "action_approvals"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    action_proposal_id = Column(String(36), ForeignKey("action_proposals.id"), index=True)
    decision = Column(String(32), nullable=False)
    decided_by = Column(String(255), nullable=False)
    decided_at = Column(DateTime(timezone=True), default=now_utc)


class ExecutionResult(Base):
    __tablename__ = "execution_results"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    action_proposal_id = Column(String(36), ForeignKey("action_proposals.id"), index=True)
    tool_name = Column(String(100), nullable=False)
    command_text = Column(Text, default="")
    output = Column(Text, default="")
    exit_code = Column(Integer, default=0)
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=now_utc)


class IncidentEvent(Base):
    __tablename__ = "incident_events"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    event_type = Column(String(100), index=True)
    event_data = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=now_utc)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String(36), primary_key=True, default=new_id)
    event_type = Column(String(100), index=True)
    entity_type = Column(String(100), default="incident")
    actor = Column(String(255), default="system")
    action = Column(String(64), default="create")
    details = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=now_utc)


class DiagnosticTask(Base):
    __tablename__ = "diagnostic_tasks"
    id = Column(String(36), primary_key=True, default=new_id)
    incident_id = Column(String(36), ForeignKey("incidents.id"), index=True)
    task_type = Column(String(32), default="diagnostic")
    tool_name = Column(String(100), nullable=False)
    tool_input = Column(JSON, default=dict)
    status = Column(String(32), default="pending", index=True)
    agent_id = Column(String(255), default="")
    timeout_seconds = Column(Integer, default=90)
    result = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=now_utc)
    updated_at = Column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class AgentHeartbeat(Base):
    __tablename__ = "agent_heartbeats"
    agent_id = Column(String(255), primary_key=True)
    hostname = Column(String(255), default="")
    status = Column(String(64), default="healthy")
    version = Column(String(32), default="1.0.0")
    last_seen_at = Column(DateTime(timezone=True), default=now_utc)
