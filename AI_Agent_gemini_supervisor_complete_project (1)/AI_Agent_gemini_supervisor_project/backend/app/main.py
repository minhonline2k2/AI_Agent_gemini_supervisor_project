from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc
from sqlalchemy.orm import Session

from config import settings
from database import Base, engine, get_db
from models import (
    ActionApproval,
    ActionProposal,
    AgentHeartbeat,
    DiagnosticTask,
    Evidence,
    ExecutionResult,
    Incident,
    IncidentEvent,
)
from schemas import ApprovalRequest, DiagnosticResultPayload, HeartbeatPayload
from services.action_builder import derive_proposals
from services.audit import add_audit
from services.gemini_client import analyze_once
from services.hmac_auth import verify_hmac
from services.normalizer import normalize_alert
from services.utils import build_incident_number

app = FastAPI(title=settings.app_name, version=settings.app_version)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.cors_origins == "*" else [x.strip() for x in settings.cors_origins.split(",") if x.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
Base.metadata.create_all(bind=engine)


def add_event(db: Session, incident_id: str, event_type: str, event_data: dict | None = None):
    db.add(IncidentEvent(incident_id=incident_id, event_type=event_type, event_data=event_data or {}))


def incident_to_card(inc: Incident) -> dict:
    return {
        "id": inc.id,
        "incident_number": inc.incident_number,
        "title": inc.title,
        "status": inc.status,
        "severity": inc.severity,
        "alert_type": inc.alert_type,
        "instance": inc.instance,
        "llm_confidence": inc.llm_confidence,
        "created_at": inc.created_at,
        "updated_at": inc.updated_at,
    }


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.post("/api/v1/ingest/alertmanager")
def ingest_alertmanager(payload: dict, authorization: str | None = Header(None), db: Session = Depends(get_db)):
    expected = f"Bearer {settings.ingest_token}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Invalid ingest token")

    alerts = payload.get("alerts") if isinstance(payload.get("alerts"), list) else [payload]
    created = 0
    for raw_alert in alerts:
        alert = normalize_alert(raw_alert)
        if alert["status"] == "resolved":
            continue
        inc = Incident(
            incident_number=build_incident_number(),
            title=f"Supervisor {alert['detected_state']}: {alert['service']} on {alert['instance']}",
            status="evidence_collecting",
            severity=alert["severity"],
            alert_type=alert["alert_type"],
            instance=alert["instance"],
            service=alert["service"],
            detected_state=alert["detected_state"],
            raw_payload=raw_alert,
            normalized_payload=alert,
        )
        db.add(inc)
        db.flush()
        db.add(DiagnosticTask(
            incident_id=inc.id,
            task_type="collector",
            tool_name="collect_supervisor_bundle",
            tool_input={
                "service": alert["service"],
                "stderr_logfile": alert["stderr_logfile"],
                "stdout_logfile": alert["stdout_logfile"],
                "instance": alert["instance"],
            },
            status="pending",
            timeout_seconds=120,
        ))
        add_event(db, inc.id, "alert_received", {
            "service": alert["service"],
            "state": alert["detected_state"],
            "instance": alert["instance"],
        })
        add_event(db, inc.id, "evidence_collection_started", {"tool": "collect_supervisor_bundle"})
        add_audit(db, "incident_created", "alertmanager", "create", details={"service": alert["service"], "instance": alert["instance"]})
        created += 1

    return {"incidents_created": created}


@app.get("/api/v1/agent/tasks")
def agent_get_tasks(
    db: Session = Depends(get_db),
    x_agent_id: str | None = Header(None),
    x_timestamp: str | None = Header(None),
    x_nonce: str | None = Header(None),
    x_signature: str | None = Header(None),
):
    verify_hmac(x_agent_id, x_timestamp, x_nonce, x_signature)
    tasks = db.query(DiagnosticTask).filter(DiagnosticTask.status == "pending").order_by(DiagnosticTask.created_at.asc()).limit(5).all()
    response = []
    for task in tasks:
        task.status = "in_progress"
        task.agent_id = x_agent_id or ""
        response.append({
            "task_id": task.id,
            "task_type": task.task_type,
            "tool_name": task.tool_name,
            "tool_input": task.tool_input or {},
            "incident_id": task.incident_id,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "timeout_seconds": task.timeout_seconds,
        })
    return {"tasks": response}


@app.post("/api/v1/agent/results")
def agent_submit_result(
    payload: DiagnosticResultPayload,
    db: Session = Depends(get_db),
    x_agent_id: str | None = Header(None),
    x_timestamp: str | None = Header(None),
    x_nonce: str | None = Header(None),
    x_signature: str | None = Header(None),
):
    verify_hmac(x_agent_id, x_timestamp, x_nonce, x_signature)
    task = db.get(DiagnosticTask, payload.task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task.status = "completed" if payload.status == "success" else payload.status
    task.result = payload.output
    task.completed_at = datetime.now(timezone.utc)

    inc = db.get(Incident, task.incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    add_audit(db, "diagnostic_completed", x_agent_id or "agent", "update", entity_type="diagnostic_task", details={"tool": task.tool_name, "status": task.status})

    if task.task_type == "collector" and task.status == "completed":
        commands = (payload.output or {}).get("commands") or []
        for row in commands:
            db.add(Evidence(
                incident_id=inc.id,
                command_id=str(row.get("command_id") or "evidence"),
                command_text=str(row.get("command_text") or ""),
                output=str(row.get("output") or ""),
                exit_code=int(row.get("exit_code") or 0),
                duration_ms=int(row.get("duration_ms") or 0),
            ))
        add_event(db, inc.id, "evidence_collected", {"commands_count": len(commands)})
        add_event(db, inc.id, "llm_analysis_started", {"model": settings.gemini_model or "heuristic"})
        analysis = analyze_once(inc.normalized_payload or {}, payload.output or {})
        inc.status = "action_proposed"
        inc.severity = analysis.get("severity", inc.severity)
        inc.detected_state = analysis.get("detected_state", inc.detected_state)
        inc.root_cause_category = analysis.get("root_cause_category", "UNKNOWN")
        inc.root_cause_summary = analysis.get("root_cause_summary", "")
        inc.impact = analysis.get("impact", "")
        inc.llm_confidence = float(analysis.get("confidence", 0.0) or 0.0)
        inc.llm_summary = analysis.get("root_cause_summary", "")
        inc.llm_payload = analysis

        proposals = derive_proposals(analysis)
        for proposal in proposals:
            db.add(ActionProposal(
                incident_id=inc.id,
                priority=proposal["priority"],
                title=proposal["title"],
                description=proposal["description"],
                commands=proposal["commands"],
                expected_effect=proposal["expected_effect"],
                rollback_commands=proposal.get("rollback_commands", []),
                status=proposal.get("status", "pending"),
                approval_required=True,
            ))
        add_event(db, inc.id, "llm_analysis_completed", {"confidence": inc.llm_confidence, "category": inc.root_cause_category, "num_actions": len(proposals)})
        add_audit(db, "llm_analysis_completed", "system", "analyze", details={"incident_id": inc.id, "confidence": inc.llm_confidence})

    elif task.task_type == "execution":
        action_proposal_id = (task.tool_input or {}).get("action_proposal_id")
        for row in (payload.output or {}).get("results", []):
            db.add(ExecutionResult(
                incident_id=inc.id,
                action_proposal_id=action_proposal_id,
                tool_name=task.tool_name,
                command_text=str(row.get("command_text") or ""),
                output=str(row.get("output") or ""),
                exit_code=int(row.get("exit_code") or 0),
                duration_ms=int(row.get("duration_ms") or 0),
            ))
        proposal = db.get(ActionProposal, action_proposal_id) if action_proposal_id else None
        if proposal:
            all_ok = all(int(r.get("exit_code") or 1) == 0 for r in (payload.output or {}).get("results", []))
            proposal.status = "executed" if all_ok else "execution_failed"
            inc.status = "executed" if all_ok else "execution_failed"
        add_event(db, inc.id, "action_execution_completed", {"task_id": task.id, "status": inc.status})
        add_audit(db, "action_execution_completed", x_agent_id or "agent", "execute", details={"incident_id": inc.id, "status": inc.status})

    return {"status": "ok"}


@app.post("/api/v1/agent/heartbeat")
def agent_heartbeat(
    payload: HeartbeatPayload,
    db: Session = Depends(get_db),
    x_agent_id: str | None = Header(None),
    x_timestamp: str | None = Header(None),
    x_nonce: str | None = Header(None),
    x_signature: str | None = Header(None),
):
    verify_hmac(x_agent_id, x_timestamp, x_nonce, x_signature)
    hb = db.get(AgentHeartbeat, payload.agent_id)
    if not hb:
        hb = AgentHeartbeat(agent_id=payload.agent_id)
        db.add(hb)
    hb.hostname = payload.hostname
    hb.status = payload.status
    hb.version = payload.version
    hb.last_seen_at = datetime.now(timezone.utc)
    return {"status": "ok"}


@app.get("/api/v1/incidents/stats")
def incidents_stats(db: Session = Depends(get_db)):
    incidents = db.query(Incident).order_by(desc(Incident.created_at)).all()
    total = len(incidents)
    active = len([i for i in incidents if i.status not in {"resolved", "closed"}])
    pending = len([i for i in incidents if i.status == "action_proposed"])
    return {"total": total, "active": active, "pending_approvals": pending}


@app.get("/api/v1/dashboard/stats")
def dashboard_stats(db: Session = Depends(get_db)):
    return incidents_stats(db)


@app.get("/api/v1/incidents")
def list_incidents(db: Session = Depends(get_db)):
    incidents = db.query(Incident).order_by(desc(Incident.created_at)).all()
    return [incident_to_card(i) for i in incidents]


@app.get("/api/v1/incidents/{incident_id}")
def incident_detail(incident_id: str, db: Session = Depends(get_db)):
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    evidence = db.query(Evidence).filter(Evidence.incident_id == inc.id).order_by(Evidence.collected_at.asc()).all()
    proposals = db.query(ActionProposal).filter(ActionProposal.incident_id == inc.id).order_by(ActionProposal.priority.asc()).all()
    approvals = db.query(ActionApproval).filter(ActionApproval.incident_id == inc.id).order_by(ActionApproval.decided_at.asc()).all()
    executions = db.query(ExecutionResult).filter(ExecutionResult.incident_id == inc.id).order_by(ExecutionResult.created_at.asc()).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == inc.id).order_by(IncidentEvent.created_at.asc()).all()
    llm_payload = inc.llm_payload or {}
    return {
        "incident": {
            "id": inc.id,
            "incident_number": inc.incident_number,
            "title": inc.title,
            "status": inc.status,
            "severity": inc.severity,
            "alert_type": inc.alert_type,
            "instance": inc.instance,
            "agent_id": "supervisor_incident_agent",
            "root_cause_summary": inc.root_cause_summary,
            "llm_confidence": inc.llm_confidence,
            "created_at": inc.created_at,
        },
        "alerts": [{
            "id": inc.id,
            "alert_name": inc.alert_type,
            "severity": inc.severity,
            "status": "firing",
            "received_at": inc.created_at,
        }],
        "evidence": [
            {
                "id": e.id,
                "command_id": e.command_id,
                "command_text": e.command_text,
                "output": e.output,
                "exit_code": e.exit_code,
                "duration_ms": e.duration_ms,
                "collected_at": e.collected_at,
            } for e in evidence
        ],
        "llm_analysis": {
            "summary": llm_payload.get("root_cause_summary", inc.root_cause_summary),
            "root_causes": [
                {
                    "name": llm_payload.get("root_cause_category", inc.root_cause_category),
                    "confidence": llm_payload.get("confidence", inc.llm_confidence),
                    "why": llm_payload.get("root_cause_summary", inc.root_cause_summary),
                    "evidence_refs": llm_payload.get("evidence", []),
                }
            ],
            "confidence": llm_payload.get("confidence", inc.llm_confidence),
            "category": llm_payload.get("root_cause_category", inc.root_cause_category),
        },
        "action_proposals": [
            {
                "id": p.id,
                "priority": p.priority,
                "title": p.title,
                "description": p.description,
                "commands": p.commands,
                "expected_effect": p.expected_effect,
                "rollback_commands": p.rollback_commands,
                "status": p.status,
                "created_at": p.created_at,
            } for p in proposals
        ],
        "approvals": [
            {
                "id": a.id,
                "action_proposal_id": a.action_proposal_id,
                "decision": a.decision,
                "decided_by": a.decided_by,
                "decided_at": a.decided_at,
            } for a in approvals
        ],
        "execution_results": [
            {
                "id": r.id,
                "tool_name": r.tool_name,
                "command_text": r.command_text,
                "output": r.output,
                "exit_code": r.exit_code,
                "duration_ms": r.duration_ms,
                "created_at": r.created_at,
            } for r in executions
        ],
        "events": [
            {
                "event_type": ev.event_type,
                "event_data": ev.event_data,
                "created_at": ev.created_at,
            } for ev in events
        ],
    }


@app.post("/api/v1/approvals")
def approval(request: ApprovalRequest, db: Session = Depends(get_db)):
    proposal = db.get(ActionProposal, request.action_proposal_id)
    if not proposal:
        raise HTTPException(status_code=404, detail="Action proposal not found")
    inc = db.get(Incident, proposal.incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")

    approval = ActionApproval(
        incident_id=inc.id,
        action_proposal_id=proposal.id,
        decision=request.decision,
        decided_by=request.decided_by,
    )
    db.add(approval)

    if request.decision == "approved":
        proposal.status = "dispatched"
        inc.status = "approved"
        db.add(DiagnosticTask(
            incident_id=inc.id,
            task_type="execution",
            tool_name="execute_approved_commands",
            tool_input={
                "action_proposal_id": proposal.id,
                "commands": proposal.commands,
                "service": inc.service,
            },
            status="pending",
            timeout_seconds=120,
        ))
        add_event(db, inc.id, "action_approved", {"action_proposal_id": proposal.id, "commands": proposal.commands})
        add_audit(db, "action_approved", request.decided_by, "approve", details={"incident_id": inc.id, "proposal_id": proposal.id})
    else:
        proposal.status = "canceled"
        inc.status = "action_proposed"
        add_event(db, inc.id, "action_canceled", {"action_proposal_id": proposal.id})
        add_audit(db, "action_canceled", request.decided_by, "cancel", details={"incident_id": inc.id, "proposal_id": proposal.id})

    return {"status": "ok"}


@app.get("/api/v1/audit")
def audit(db: Session = Depends(get_db)):
    from models import AuditLog
    rows = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(200).all()
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "entity_type": r.entity_type,
            "actor": r.actor,
            "action": r.action,
            "details": r.details,
            "created_at": r.created_at,
        } for r in rows
    ]
