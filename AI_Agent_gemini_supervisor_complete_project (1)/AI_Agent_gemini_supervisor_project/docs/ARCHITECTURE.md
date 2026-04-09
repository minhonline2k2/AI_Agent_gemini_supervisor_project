# Architecture

## Thành phần

### 1. Server public
- FastAPI backend
- Next.js frontend
- PostgreSQL

### 2. Server supervisor
- Supervisor daemon
- Private supervisor agent
- Program supervisor thật hoặc demo

## Luồng

1. Alertmanager gửi alert supervisor vào backend
2. Backend tạo incident và tạo collector task `collect_supervisor_bundle`
3. Private agent poll task, chạy bộ lệnh chẩn đoán chuẩn
4. Private agent trả bundle evidence về backend
5. Backend gọi Gemini **1 lần duy nhất** với:
   - alert đã normalize
   - collector bundle đầy đủ
6. Backend lưu root cause, evidence, action proposal
7. Web UI hiển thị để operator approve/cancel
8. Nếu approve, backend tạo execution task
9. Private agent thực thi các lệnh đã approve và trả kết quả về UI

## Nguyên tắc
- Chỉ tập trung service bị alert
- Không kết luận chỉ từ metric 0
- Ưu tiên bằng chứng từ status + stderr log + stdout log + journal/dmesg + config
- Không auto sửa config, không reboot, không kill -9 bừa bãi
