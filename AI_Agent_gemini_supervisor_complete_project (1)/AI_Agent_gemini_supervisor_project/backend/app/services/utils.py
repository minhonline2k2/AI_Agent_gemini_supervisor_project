from datetime import datetime, timezone
import hashlib
import json


def utcnow():
    return datetime.now(timezone.utc)


def build_incident_number() -> str:
    return f"INC-{utcnow().strftime('%Y%m%d-%H%M%S')}"


def alert_fingerprint(service: str, instance: str, detected_state: str) -> str:
    raw = json.dumps({"service": service, "instance": instance, "state": detected_state}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:24]
