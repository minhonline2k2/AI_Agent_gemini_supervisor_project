# Deployment Guide

## A. Server public

```bash
cd /opt
unzip AI_Agent_gemini_supervisor_project.zip
cd AI_Agent_gemini_supervisor_project
cp .env.example .env
vi .env

docker compose up -d --build
curl -s http://127.0.0.1:8000/api/v1/health
```

## B. Server supervisor

Cài package:

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv supervisor lsof procps curl
```

Copy thư mục `private_agent/` sang server supervisor, ví dụ `/opt/private_supervisor_agent`.

Tạo `.env`:

```env
AGENT_ID=agent-supervisor-01
AGENT_SECRET=change-me-agent-secret
PUBLIC_API_BASE=http://PUBLIC_SERVER_IP:8000
POLL_INTERVAL=10
HEARTBEAT_INTERVAL=30
```

Chạy:

```bash
cd /opt/private_supervisor_agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
vi .env
python main.py
```

## C. Giả lập supervisor program

Trên server supervisor:

```bash
sudo mkdir -p /opt/demo-supervisor
sudo mkdir -p /var/log/supervisor/demo_supervisor_service
sudo cp demo/supervisor/flap_service.py /opt/demo-supervisor/
sudo chmod +x /opt/demo-supervisor/flap_service.py
sudo cp demo/supervisor/demo_supervisor.conf /etc/supervisor/conf.d/demo_supervisor.conf
sudo supervisorctl reread
sudo supervisorctl update
```

Làm service chạy bình thường:

```bash
touch /tmp/demo_supervisor_service.ok
sudo supervisorctl restart demo_supervisor_service
sudo supervisorctl status demo_supervisor_service
```

Tạo lỗi flapping/FATAL:

```bash
rm -f /tmp/demo_supervisor_service.ok
sudo supervisorctl restart demo_supervisor_service
sleep 5
sudo supervisorctl status demo_supervisor_service
```

## D. Gửi alert demo

```bash
curl -X POST http://PUBLIC_SERVER_IP:8000/api/v1/ingest/alertmanager \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer change-me-ingest-token' \
  --data @docs/SUPERVISOR_DEMO_ALERT.json
```

Sau đó mở `http://PUBLIC_SERVER_IP:3000/dashboard`.


## E. Chạy private agent bằng systemd

```bash
sudo cp scripts/private_supervisor_agent.service /etc/systemd/system/private_supervisor_agent.service
sudo systemctl daemon-reload
sudo systemctl enable --now private_supervisor_agent
sudo systemctl status private_supervisor_agent
```
