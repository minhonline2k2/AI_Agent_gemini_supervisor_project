from typing import Any


def derive_proposals(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    service = analysis.get("service") or "unknown-service"
    root = analysis.get("root_cause_category") or "UNKNOWN"
    proposals: list[dict[str, Any]] = []
    priority = 1

    def add(title: str, description: str, commands: list[str], expected_effect: str, rollback: list[str] | None = None):
        nonlocal priority
        proposals.append({
            "priority": priority,
            "title": title,
            "description": description,
            "commands": commands,
            "expected_effect": expected_effect,
            "rollback_commands": rollback or [],
            "status": "pending",
        })
        priority += 1

    if root == "DEPENDENCY_DOWN":
        add(
            "Khởi động lại dependency liên quan",
            "Chỉ thực hiện sau khi xác nhận dependency thật sự down trong evidence/log.",
            ["systemctl restart redis", "sleep 3", "systemctl status redis --no-pager --full"],
            "Dependency upstream hoạt động lại.",
            ["systemctl stop redis"],
        )
        add(
            f"Restart supervisor process {service}",
            "Sau khi dependency đã OK, đưa process về RUNNING.",
            [f"supervisorctl restart {service}", f"supervisorctl status {service}"],
            f"Service {service} chuyển sang RUNNING.",
            [f"supervisorctl stop {service}"],
        )
    elif root in {"PROCESS_FLAPPING", "APP_CRASH", "CONFIG_ERROR", "FILE_NOT_FOUND", "PERMISSION_ERROR", "PORT_CONFLICT", "RESOURCE_EXHAUSTED", "UNKNOWN", "MANUAL_STOP_OR_DEPLOY"}:
        add(
            f"Restart supervisor process {service}",
            "Chỉ approve nếu đã đánh giá log và chấp nhận rủi ro restart.",
            [f"supervisorctl restart {service}", f"supervisorctl status {service}"],
            f"Thử phục hồi service {service} về RUNNING.",
            [f"supervisorctl stop {service}"],
        )

    return proposals
