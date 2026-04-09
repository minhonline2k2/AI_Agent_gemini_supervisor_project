from typing import Any


def _first_non_empty(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def resolve_service_name(labels: dict | None) -> str:
    labels = labels or {}
    return _first_non_empty(
        labels.get("process"),
        labels.get("service"),
        labels.get("program"),
        labels.get("name"),
    ) or "không xác định được supervisor service"


def detect_state(alertname: str) -> str:
    upper = (alertname or "").upper()
    for state in ["FATAL", "BACKOFF", "EXITED", "STOPPED", "RUNNING", "STARTING"]:
        if state in upper:
            return state
    if "DOWN" in upper:
        return "STOPPED"
    return "UNKNOWN"


def infer_severity(alertname: str, labels: dict | None = None) -> str:
    labels = labels or {}
    sev = (labels.get("severity") or "").lower().strip()
    if sev in {"critical", "high", "medium", "low"}:
        return sev
    state = detect_state(alertname)
    if state in {"FATAL", "BACKOFF"}:
        return "critical"
    if state in {"EXITED", "STOPPED"}:
        return "high"
    return "medium"


def normalize_alert(alert: dict) -> dict:
    labels = alert.get("labels") or {}
    annotations = alert.get("annotations") or {}
    alertname = _first_non_empty(labels.get("alertname"), alert.get("alertname"), "SUPERVISOR Service DOWN")
    service = resolve_service_name(labels)
    instance = _first_non_empty(labels.get("instance"), alert.get("instance"), "unknown-instance")
    starts_at = _first_non_empty(alert.get("startsAt"), alert.get("starts_at"))
    metric_name = _first_non_empty(alert.get("metric_name"), labels.get("metric_name"), "supervisor_service_status")
    metric_value = alert.get("metric_value", labels.get("metric_value", 0))
    stderr_logfile = _first_non_empty(
        alert.get("stderr_logfile"),
        annotations.get("stderr_logfile"),
        labels.get("stderr_logfile"),
        f"/var/log/supervisor/{service}/{service}.err.log" if service else "",
    )
    stdout_logfile = _first_non_empty(
        alert.get("stdout_logfile"),
        annotations.get("stdout_logfile"),
        labels.get("stdout_logfile"),
        f"/var/log/supervisor/{service}/{service}.out.log" if service else "",
    )
    detected_state = detect_state(alertname)
    severity = infer_severity(alertname, labels)
    return {
        "alertname": alertname,
        "status": (alert.get("status") or "firing").lower(),
        "instance": instance,
        "startsAt": starts_at,
        "labels": labels,
        "service": service,
        "metric_name": metric_name,
        "metric_value": metric_value,
        "stderr_logfile": stderr_logfile,
        "stdout_logfile": stdout_logfile,
        "detected_state": detected_state,
        "severity": severity,
        "alert_type": "SupervisorServiceDown",
    }
