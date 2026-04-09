#!/usr/bin/env bash
set -euo pipefail

sudo apt update
sudo apt install -y supervisor python3

sudo mkdir -p /opt/demo-supervisor
sudo mkdir -p /var/log/supervisor/demo_supervisor_service
sudo cp demo/supervisor/flap_service.py /opt/demo-supervisor/flap_service.py
sudo chmod +x /opt/demo-supervisor/flap_service.py
sudo cp demo/supervisor/demo_supervisor.conf /etc/supervisor/conf.d/demo_supervisor.conf

sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl status demo_supervisor_service || true

echo "Tạo file /tmp/demo_supervisor_service.ok để service chạy bình thường"
echo "Xóa file này rồi restart service để tạo FATAL/BACKOFF"
