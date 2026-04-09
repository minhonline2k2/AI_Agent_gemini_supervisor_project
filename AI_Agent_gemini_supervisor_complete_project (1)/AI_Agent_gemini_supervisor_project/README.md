# Supervisor Incident Agent Platform

Dự án này thay phần **OS incident agent** bằng **Supervisor Incident Agent** chuyên xử lý alert supervisor trên Linux.

## Mục tiêu

- Nhận alert supervisor service DOWN / EXITED / FATAL / BACKOFF / STOPPED
- Thu thập bundle evidence chuẩn trên server supervisor
- Gọi Gemini **1 lần duy nhất** sau khi đã gom đủ dữ liệu
- Trả về root cause + action ngắn gọn trên Web UI
- Cho phép operator approve / cancel action trên Web UI
- Private agent chỉ thực thi action đã được approve

## Cấu trúc

- `backend/`: FastAPI + PostgreSQL
- `frontend/`: Next.js dashboard theo UI supervisor
- `private_agent/`: poll task, thu thập evidence, thực thi action đã approve
- `demo/supervisor/`: program supervisor giả lập để tạo lỗi flapping/FATAL
- `docs/`: tài liệu triển khai, kiến trúc, demo
- `scripts/`: script cài private agent và demo supervisor

## Quick start server public

```bash
cp .env.example .env
mkdir -p nginx/ssl
# nếu chưa có cert thật thì có thể chạy frontend/backend nội bộ trước, chưa cần nginx

docker compose up -d --build
```

## Tài liệu

- `docs/DEPLOYMENT.md`
- `docs/ARCHITECTURE.md`
- `docs/DEMO_SCENARIO.md`
