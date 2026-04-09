from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import socket
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

AGENT_ID = os.getenv("AGENT_ID", "agent-supervisor-01")
AGENT_SECRET = os.getenv("AGENT_SECRET", "change-me-agent-secret")
PUBLIC_API_BASE = os.getenv("PUBLIC_API_BASE", "http://127.0.0.1:8000").rstrip("/")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "10"))
HEARTBEAT_INTERVAL = int(os.getenv("HEARTBEAT_INTERVAL", "30"))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sign_headers() -> dict[str, str]:
    timestamp = str(int(time.time()))
    nonce = secrets.token_hex(8)
    payload = f"{AGENT_ID}{timestamp}{nonce}".encode()
    signature = hmac.new(AGENT_SECRET.encode(), payload, hashlib.sha256).hexdigest()
    return {
        "x-agent-id": AGENT_ID,
        "x-timestamp": timestamp,
        "x-nonce": nonce,
        "x-signature": signature,
    }


def run_shell(command: str, timeout: int = 20) -> dict:
    started = time.time()
    try:
        proc = subprocess.run(["bash", "-lc", command], capture_output=True, text=True, timeout=timeout)
        output = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
        return {
            "command_text": command,
            "output": output.strip()[:20000],
            "exit_code": proc.returncode,
            "duration_ms": int((time.time() - started) * 1000),
            "collected_at": now_iso(),
        }
    except subprocess.TimeoutExpired:
        return {
            "command_text": command,
            "output": "ERROR: command timed out",
            "exit_code": 124,
            "duration_ms": int((time.time() - started) * 1000),
            "collected_at": now_iso(),
        }
    except Exception as exc:
        return {
            "command_text": command,
            "output": f"ERROR: {exc}",
            "exit_code": 1,
            "duration_ms": int((time.time() - started) * 1000),
            "collected_at": now_iso(),
        }


ALLOWED_EXEC_RE = [
    r"^supervisorctl\s+(status|start|restart)\s+[a-zA-Z0-9_.:-]+$",
    r"^systemctl\s+(status|start|restart)\s+[a-zA-Z0-9_.@:-]+$",
    r"^redis-cli\s+ping$",
    r"^sleep\s+[0-9]+$",
]


def is_allowed_command(cmd: str) -> bool:
    import re
    return any(re.match(pattern, cmd.strip()) for pattern in ALLOWED_EXEC_RE)


def _bundle_entry(command_id: str, result: dict) -> dict:
    return {"id": f"{command_id}-{int(time.time()*1000)}", "command_id": command_id, **result}


def _guess_config_path(service: str) -> str | None:
    result = run_shell(f"grep -R '^\\[program:{service}\\]' /etc/supervisor* /etc/supervisord* 2>/dev/null | head -n 1", timeout=10)
    line = (result.get("output") or "").strip().splitlines()
    if not line:
        return None
    first = line[0]
    return first.split(":", 1)[0] if ":" in first else None


def _parse_program_block(output: str) -> dict:
    parsed: dict[str, str] = {}
    for raw in (output or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("["):
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            parsed[key.strip()] = value.strip()
    return parsed


def _tail(path: str, fallback_keyword: str, command_id: str) -> dict:
    if path and Path(path).exists():
        return _bundle_entry(command_id, run_shell(f"tail -n 200 {path}", timeout=15))
    if path:
        return _bundle_entry(command_id, run_shell(f"find /var/log -type f | grep -i '{fallback_keyword}'", timeout=10))
    return _bundle_entry(command_id, {"command_text": f"tail -n 200 {path}", "output": "log path missing", "exit_code": 1, "duration_ms": 0, "collected_at": now_iso()})


def collect_supervisor_bundle(service: str, stderr_logfile: str = "", stdout_logfile: str = "", instance: str = "", **kwargs) -> dict:
    commands: list[dict] = []

    commands.append(_bundle_entry("supervisorctl_status_service", run_shell(f"supervisorctl status {service}", timeout=10)))
    commands.append(_bundle_entry("supervisorctl_status_all", run_shell("supervisorctl status", timeout=10)))
    commands.append(_bundle_entry("ps_service", run_shell(f"ps -ef | grep -i '{service}' | grep -v grep", timeout=10)))

    config_path = _guess_config_path(service)
    program_config = {}
    if config_path:
        block = run_shell(f"sed -n '/^\\[program:{service}\\]/,/^\\[/p' {config_path}", timeout=10)
        commands.append(_bundle_entry("supervisor_program_block", block))
        program_config = _parse_program_block(block.get("output") or "")
        program_config["config_path"] = config_path
    else:
        commands.append(_bundle_entry("find_supervisor_program_config", run_shell(f"grep -R '{service}' /etc/supervisor* /etc/supervisord* 2>/dev/null", timeout=10)))

    stderr_path = stderr_logfile or program_config.get("stderr_logfile", "")
    stdout_path = stdout_logfile or program_config.get("stdout_logfile", "")
    commands.append(_tail(stderr_path, service, "tail_err_log"))
    commands.append(_tail(stdout_path, service, "tail_out_log"))

    for cid, cmd in [
        ("date", "date"),
        ("uptime", "uptime"),
        ("free_m", "free -m"),
        ("df_h", "df -h"),
        ("dmesg_tail", "dmesg -T | tail -n 100"),
        ("journalctl_tail", "journalctl -xe --no-pager | tail -n 100"),
        ("ss_lntp", "ss -lntp"),
        ("lsof_service", f"lsof -i -P -n | grep -i '{service}'"),
        ("top_head", "top -b -n 1 | head -n 30"),
    ]:
        commands.append(_bundle_entry(cid, run_shell(cmd, timeout=15)))

    binary = program_config.get("command", "").strip().split()[0] if program_config.get("command") else ""
    directory = program_config.get("directory", "")
    if binary:
        commands.append(_bundle_entry("ls_binary", run_shell(f"ls -l {binary}", timeout=10)))
        commands.append(_bundle_entry("test_x_binary", run_shell(f"test -x {binary}; echo $?", timeout=10)))
    if directory:
        commands.append(_bundle_entry("ls_workdir", run_shell(f"cd {directory} && pwd && ls -la", timeout=10)))

    bundle = {
        "service": service,
        "instance": instance or socket.gethostname(),
        "collector": "private_supervisor_agent",
        "program_config": program_config,
        "commands": commands,
        "collected_at": now_iso(),
    }
    return bundle


def execute_approved_commands(commands: list[str], **kwargs) -> dict:
    results: list[dict] = []
    for cmd in commands:
        if not is_allowed_command(cmd):
            results.append({
                "command_text": cmd,
                "output": "ERROR: command not allowed by private agent policy",
                "exit_code": 126,
                "duration_ms": 0,
                "collected_at": now_iso(),
            })
            continue
        results.append(run_shell(cmd, timeout=30))
    return {"results": results, "executed_at": now_iso()}


TOOL_MAP = {
    "collect_supervisor_bundle": collect_supervisor_bundle,
    "execute_approved_commands": execute_approved_commands,
}


def send_heartbeat(client: httpx.Client):
    payload = {
        "agent_id": AGENT_ID,
        "hostname": socket.gethostname(),
        "version": "1.0.0",
        "status": "healthy",
        "timestamp": now_iso(),
    }
    client.post(f"{PUBLIC_API_BASE}/api/v1/agent/heartbeat", json=payload, headers=sign_headers(), timeout=20)


def handle_task(client: httpx.Client, task: dict):
    tool_name = task.get("tool_name")
    tool_input = task.get("tool_input") or {}
    started = time.time()
    if tool_name not in TOOL_MAP:
        output = {"error": f"unknown tool {tool_name}"}
        status = "failed"
    else:
        try:
            output = TOOL_MAP[tool_name](**tool_input)
            status = "success"
        except Exception as exc:
            output = {"error": str(exc)}
            status = "failed"
    payload = {
        "task_id": task["task_id"],
        "agent_id": AGENT_ID,
        "tool_name": tool_name,
        "status": status,
        "output": output,
        "executed_at": now_iso(),
        "duration_ms": int((time.time() - started) * 1000),
    }
    client.post(f"{PUBLIC_API_BASE}/api/v1/agent/results", json=payload, headers=sign_headers(), timeout=120)


def main():
    print(f"[agent] starting {AGENT_ID} -> {PUBLIC_API_BASE}")
    last_heartbeat = 0.0
    with httpx.Client() as client:
        while True:
            now = time.time()
            try:
                if now - last_heartbeat >= HEARTBEAT_INTERVAL:
                    send_heartbeat(client)
                    last_heartbeat = now
                response = client.get(f"{PUBLIC_API_BASE}/api/v1/agent/tasks", headers=sign_headers(), timeout=30)
                response.raise_for_status()
                tasks = response.json().get("tasks") or []
                for task in tasks:
                    handle_task(client, task)
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                print(f"[agent] loop error: {exc}")
            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
