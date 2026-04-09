from sqlalchemy.orm import Session
from models import AuditLog


def add_audit(db: Session, event_type: str, actor: str, action: str, entity_type: str = "incident", details: dict | None = None):
    db.add(AuditLog(event_type=event_type, actor=actor, action=action, entity_type=entity_type, details=details or {}))
