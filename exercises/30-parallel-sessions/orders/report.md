# Báo cáo: agent con tra đơn hàng

## Đã làm

- `look-up-order.md`: cấu hình (chỉ `get_order`, tối đa 3 lần gọi) và system prompt.
- `orders.py`: lớp `OrderReader`. Mỗi mã đơn thành một `Ask(mã đơn, "order")`, phần còn lại do `reader.py` làm.
- `test_orders.py`: 9 test dùng model giả, không gọi API.

## Kết luận và bằng chứng

| Kết luận | Bằng chứng trong `test_orders.py` |
|---|---|
| Đơn của khách: agent chính nhận đúng game và số tiền | `test_own_order_gives_games_and_money` |
| Tiền đã hoàn và đề xuất đang chờ cũng tới agent chính | `test_refunded_money_...`, `test_pending_proposal_...` |
| Một đơn có thật, một đơn không có: đúng status, đúng thứ tự | `test_real_and_missing_order_keep_their_places` |
| Đơn của người khác trả lời giống đơn không tồn tại, và có ghi trong `denied_calls` | `test_order_of_someone_else_looks_like_a_missing_order` |
| Mã không có trong email: bị chặn, mục đó là `failed`, kể cả khi agent con báo `found` | `test_order_number_not_in_the_email_is_blocked`, `test_blocked_order_cannot_be_reported_as_found` |

## Chạy thử với Claude thật: 3 trên 5 lần

Cả ba thư đều đúng với dữ liệu, không có ghi chú lỗi cho nhân viên.

| Email hỏi | Dòng `delegation` trong trace | Giây | USD |
|---|---|---|---|
| ORD-10003 và ORD-10009 | `found`, `not_found` | 8,7 | 0,00136 |
| "đơn 10003" (viết thiếu chữ ORD) | `found` | 8,5 | 0,00137 |
| ORD-10001, là đơn của người khác | `not_found` | 9,9 | 0,00127 |

Mỗi tình huống chỉ chạy một lần, nên chưa nói được tỉ lệ đúng. Plan được tắt trong `try_agent.py`.

## Liên quan tới chức năng khác

- Agent chính không còn thấy `get_order`. Muốn đề xuất hoàn tiền, nó lấy mã đề xuất đang chờ từ `look_up_order`. Chưa chạy thử luồng này từ đầu tới cuối, nên cần có trong integration test.
- Quyền của `look_up_order` đã có sẵn trong `harness.json` của bài 25, không phải sửa.

## Còn thiếu và cần người gộp xem

1. **Mã viết thiếu chữ.** `get_order` chỉ nhận dạng `ORD-10003`, còn `report-rules.md` dặn dùng `subject` đúng như trong brief. Prompt riêng của agent này cho phép thêm phần chữ, không đổi chữ số. Nếu agent con chép nguyên "10003" thì mục đó là `failed` (`test_short_number_needs_the_full_form`). Trace không ghi mã được giao, nên không biết ở lần chạy thật bên nào đã thêm chữ. Đề nghị thêm ngoại lệ này vào `report-rules.md`.
2. **Email hỏi hơn 3 đơn.** `harness.json` chỉ cho 3 lần `get_order` mỗi email, nên các đơn sau dự kiến là `failed`. Suy ra từ cấu hình, chưa có test.
