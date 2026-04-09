# Demo Scenario

## Mục tiêu demo
- Làm một service supervisor rơi vào FATAL/BACKOFF
- Tạo incident trên web
- Private agent gom evidence
- Gemini phân tích đúng root cause trong 1 lần gọi
- Operator approve action restart
- Private agent chạy action và trả execution result

## Cách demo ngắn
1. Chạy public stack
2. Chạy private agent
3. Tạo service demo supervisor
4. Xóa file `/tmp/demo_supervisor_service.ok`
5. Restart service để nó flapping
6. Gửi alert demo
7. Mở dashboard xem evidence + action
8. Approve action restart
9. Tạo lại file `.ok`, approve restart lần nữa để service về RUNNING
