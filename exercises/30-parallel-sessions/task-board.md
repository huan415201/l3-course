# Task board

Chỉ người điều phối được sửa file này, trên branch chung. Trạng thái: chưa mở, đang làm, bị chặn, chờ kiểm tra, trả lại, đã gộp.

| Việc | Ai làm | Branch | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| Interface và phần nền | Session chính | `exercise/30-parallel-sessions` | Không | Đã xong |
| Agent đơn hàng ([brief](briefs/1-orders.md)) | Session 1 | `exercise/30-orders` | Interface và phần nền | Chưa mở |
| Agent kho ([brief](briefs/2-stock.md)) | Session 2 | `exercise/30-stock` | Interface và phần nền | Chưa mở |
| Agent hỗ trợ ([brief](briefs/3-support.md)) | Session 3 | `exercise/30-support` | Interface và phần nền | Chưa mở |
| Kiểm tra và gộp từng branch | Người học quyết định, session chính chạy lệnh | `exercise/30-parallel-sessions` | Từng agent | Chưa bắt đầu |
| Integration test | Session chính | `exercise/30-parallel-sessions` | Cả ba agent | Chưa bắt đầu |

## Nhật ký

| Lúc | Việc | Kết quả |
|---|---|---|
