# Brief 2: agent kho

**Thư mục được sửa:** `exercises/30-parallel-sessions/stock/`. **Branch:** `exercise/30-stock`.

## Mục tiêu

Agent chính giao một hoặc nhiều mục, mỗi mục là một game và điều cần biết về game đó. Agent con tra và báo lại từng mục.

## Interface

- Tên tool: `look_up_stock`. Tên trong evidence log: `stock`.
- Input: `items`, danh sách gồm `product` (tên hoặc mã game chép như khách viết) và `need` (enum `stock` hoặc `sale`). Mỗi phần tử thành một `Ask(product, need)`. Cần cả tồn kho và khuyến mãi thì agent chính gửi hai phần tử.
- File: `look-up-stock.md`, `stock.py` (lớp `StockReader`), `test_stock.py`, `report.md`.

## Tool của agent con

Chỉ `check_stock` và `check_sale`, với `max_tool_calls: 6`.

## Ngoài phạm vi của agent này

Không tra đơn (`get_order`), không đề xuất hoàn tiền (`propose_refund`). Không khuyên khách nên mua game nào.

## Test phải có

- Game hết hàng (GAME-103 có tồn kho 0): `found`, không phải `not_found` hay `failed`.
- Hai mục cho cùng một game, một `stock` và một `sale`: mỗi mục có bằng chứng từ đúng tool.
- Tên không khớp sản phẩm nào: `not_found`.
- Tên khớp nhiều game, như "Zelda": agent chính nhận đủ các game khớp.
- Một mục lỗi, một mục có kết quả: mục có kết quả vẫn tới agent chính.
