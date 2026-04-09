import json
import re
from typing import Any

from config import settings
from schemas import SupervisorAnalysisOutput
from services.prompt_builder import build_prompt


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^```json\s*", "", cleaned)
    cleaned = re.sub(r"^```\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        cleaned = match.group(0)
    return json.loads(cleaned)


def heuristic_analysis(alert_data: dict, collector_bundle: dict) -> dict[str, Any]:
    service = alert_data.get("service") or "không xác định được supervisor service"
    instance = alert_data.get("instance") or "unknown"
    detected_state = alert_data.get("detected_state") or "UNKNOWN"
    evidence_rows = collector_bundle.get("commands") or []
    text = "\n".join((row.get("output") or "") for row in evidence_rows).lower()
    category = "UNKNOWN"
    summary = "Chưa đủ dữ liệu để kết luận chắc chắn, cần xem stderr log và supervisor status chi tiết."
    severity = "high" if detected_state in {"FATAL", "BACKOFF", "EXITED", "STOPPED"} else "medium"
    impact = f"Service {service} trên {instance} đang không ở trạng thái RUNNING."
    actions = [f"Đọc lại stderr/stdout log của {service}", f"Kiểm tra supervisorctl status {service}"]
    approval_cmds = [f"supervisorctl restart {service}"]
    safe_cmds = [f"supervisorctl status {service}", f"tail -n 200 {alert_data.get('stderr_logfile') or ''}".strip()]
    extracted_evidence = []

    if "oom" in text or "killed process" in text or "out of memory" in text or "no space left on device" in text:
        category = "RESOURCE_EXHAUSTED"
        summary = "Service fail do tài nguyên hệ thống không đủ hoặc bị OOM/disk full."
        actions = ["Giải phóng tài nguyên hoặc tăng memory/disk", f"Kiểm tra lại service {service} sau khi hết áp lực tài nguyên"]
    elif "address already in use" in text or "bind failed" in text:
        category = "PORT_CONFLICT"
        summary = "Service không start được vì port đang bị process khác chiếm." 
        actions = ["Xác định process đang chiếm port", "Giải quyết xung đột port trước khi restart service"]
    elif "permission denied" in text:
        category = "PERMISSION_ERROR"
        summary = "Service hoặc binary/log/config bị lỗi quyền truy cập." 
        actions = ["Kiểm tra quyền file/binary/log/config", f"Xem user chạy program {service} trong config supervisor"]
    elif "no such file or directory" in text or "can't open file" in text or "cannot open file" in text:
        category = "FILE_NOT_FOUND"
        summary = "Supervisor program tham chiếu tới binary/script/config không tồn tại." 
        actions = ["Kiểm tra command và đường dẫn trong config supervisor", "Khôi phục file hoặc release bị thiếu"]
    elif "connection refused" in text or "timeout" in text or "temporary failure in name resolution" in text:
        category = "DEPENDENCY_DOWN"
        summary = "Service fail do dependency như DB/Redis/API upstream không sẵn sàng." 
        actions = ["Kiểm tra dependency được log nhắc tới", f"Chỉ restart {service} sau khi dependency đã OK"]
        approval_cmds = ["systemctl restart redis", f"supervisorctl restart {service}"]
    elif "fatal exited too quickly" in text or "backoff" in text or "startretries exceeded" in text or "exited too quickly" in text:
        category = "PROCESS_FLAPPING"
        summary = "Service restart liên tục rồi rơi vào FATAL/BACKOFF; cần tìm nguyên nhân sâu hơn trong stderr log."
    elif "traceback" in text or "panic" in text or "segmentation fault" in text or "uncaught exception" in text:
        category = "APP_CRASH"
        summary = "Ứng dụng tự crash khi start hoặc khi xử lý logic nội bộ."
    elif "invalid" in text or "yaml" in text or "json" in text or "missing config" in text or "spawn error" in text:
        category = "CONFIG_ERROR"
        summary = "Config hoặc command khởi động của service có vấn đề."

    for row in evidence_rows[:3]:
        cmd = row.get("command_id") or row.get("command_text") or "evidence"
        out = (row.get("output") or "").strip().splitlines()[:2]
        extracted_evidence.append(f"{cmd}: {' | '.join(out)[:250]}")

    result = {
        "agent": "supervisor_incident_agent",
        "severity": severity,
        "instance": instance,
        "service": service,
        "detected_state": detected_state,
        "root_cause_category": category,
        "root_cause_summary": summary,
        "evidence": extracted_evidence,
        "impact": impact,
        "recommended_actions": actions,
        "safe_commands_to_run": [cmd for cmd in safe_cmds if cmd],
        "commands_requiring_approval": [cmd for cmd in approval_cmds if cmd],
        "confidence": 0.55 if category != "UNKNOWN" else 0.3,
    }
    return result


def analyze_once(alert_data: dict, collector_bundle: dict) -> dict[str, Any]:
    if not settings.gemini_api_key:
        return heuristic_analysis(alert_data, collector_bundle)

    try:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        prompt = build_prompt(alert_data, collector_bundle)
        response = model.generate_content(prompt)
        text = getattr(response, "text", None)
        if not text and hasattr(response, "candidates"):
            text = str(response)
        data = _extract_json(text or "")
        parsed = SupervisorAnalysisOutput(**data)
        return parsed.model_dump()
    except Exception:
        return heuristic_analysis(alert_data, collector_bundle)
