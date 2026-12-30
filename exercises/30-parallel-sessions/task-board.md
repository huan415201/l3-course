# Task board

Chỉ người điều phối được sửa file này, trên branch chung. Trạng thái: chưa mở, đang làm, bị chặn, chờ kiểm tra, trả lại, đã gộp.

| Việc | Ai làm | Branch | Phụ thuộc | Trạng thái |
|---|---|---|---|---|
| Interface và phần nền | Session chính | `exercise/30-parallel-sessions` | Không | Đã xong |
| Agent đơn hàng ([brief](briefs/1-orders.md)) | Session 1 | `claude/30-orders-834f08` | Interface và phần nền | Đã gộp |
| Agent kho ([brief](briefs/2-stock.md)) | Session 2 | `claude/30-stock-8df021` | Interface và phần nền | Đã gộp |
| Agent hỗ trợ ([brief](briefs/3-support.md)) | Session 3 | `claude/30-support-75b0c0` | Interface và phần nền | Đã gộp |
| Kiểm tra và gộp từng branch | Người học quyết định, session chính chạy lệnh | `exercise/30-parallel-sessions` | Từng agent | Đã xong |
| Integration test | Session chính | `exercise/30-parallel-sessions` | Cả ba agent | Đã xong |

## Nhật ký

| Lúc | Việc | Kết quả |
|---|---|---|
| 2026-12-30 10:17 | Mở session 1, 2 và 3, tách từ `8cc5f96` | Đang chạy |
| 2026-12-30 10:20 | Session 1 commit `df90565`, session 2 commit `9ab7ce3`, session 3 commit `39fa994` | Cả ba báo xong |
| 2026-12-30 10:22 | Kiểm tra definition of done cho cả ba branch | Đạt, chờ người học quyết định gộp |
| 2026-12-30 10:41 | Người học đồng ý gộp. Gộp lần lượt agent đơn hàng, kho, hỗ trợ | Không có conflict. Sau mỗi lần gộp, toàn bộ test đều đạt (41, 42 rồi 43 file) |
| 2026-12-30 | Integration test với Claude thật, 10 lần, code ở `e7cf040` | Code chấm: `refund_words` 8/10, còn lại 10/10. Đọc thư: cả bảy tiêu chí 10/10. Người học công nhận đạt |
