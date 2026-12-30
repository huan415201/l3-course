# Brief 1: agent đơn hàng

**Thư mục được sửa:** `exercises/30-parallel-sessions/orders/`. **Branch:** `exercise/30-orders`.

## Mục tiêu

Agent chính giao một hoặc nhiều mã đơn, agent con tra và báo lại mỗi đơn gồm những game nào, đã trả bao nhiêu, đã hoàn chưa, và có đề xuất nào đang chờ không.

## Interface

- Tên tool: `look_up_order`. Tên trong evidence log: `orders`.
- Input: `order_numbers`, danh sách mã đơn chép như khách viết. Mỗi mã thành một `Ask(mã đơn, "order")`.
- File: `look-up-order.md`, `orders.py` (lớp `OrderReader`), `test_orders.py`, `report.md`.

## Tool của agent con

Chỉ `get_order`, với `max_tool_calls: 3`.

## Ngoài phạm vi của agent này

Không tra tồn kho hay khuyến mãi (`check_stock`, `check_sale`), không đề xuất hoàn tiền (`propose_refund`). Không kết luận khách có được hoàn tiền hay không.

## Test phải có

- Đơn của khách: agent chính nhận đúng game và số tiền.
- Hai đơn, một đơn có thật và một đơn không tồn tại: `found` và `not_found`, theo đúng thứ tự.
- Đơn của người khác: `not_found`, cùng câu trả lời như đơn không tồn tại, và có ghi trong `denied_calls`.
- Mã đơn không có trong email: lời gọi bị chặn và mục đó là `failed`.
