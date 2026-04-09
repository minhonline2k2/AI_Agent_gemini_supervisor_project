#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR=${1:-/opt/private_supervisor_agent}
python3 -m venv "$TARGET_DIR/.venv"
source "$TARGET_DIR/.venv/bin/activate"
pip install --upgrade pip
pip install -r "$TARGET_DIR/requirements.txt"
echo "Hoàn tất cài private agent tại $TARGET_DIR"
