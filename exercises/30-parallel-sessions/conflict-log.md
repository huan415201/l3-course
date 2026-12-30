# Conflict log

Mỗi mâu thuẫn giữa các phần làm riêng được ghi ở đây, kể cả khi Git gộp được mà không báo gì.
Loại: textual (sửa cùng chỗ trong file), semantic (từng bên đúng, ghép lại thì sai hoặc trái nhau), factual (nói khác nhau về một sự thật).

## 1. Mã đơn viết thiếu chữ

- **Loại:** semantic. Git không báo gì, và test riêng của agent đơn hàng vẫn đạt.
- **Bên thứ nhất:** `report-rules.md` của phần nền dặn dùng `subject` đúng như trong brief.
- **Bên thứ hai:** `look-up-order.md` của session 1 dặn thêm chữ "ORD-" khi khách viết thiếu. Cả hai câu nằm trong cùng một system prompt.
- **Bằng chứng:** `get_order` từ chối mã không có dạng `ORD-10003` (`test_tools.py` của bài 18). Session 1 chạy với Claude thật một lần, email ghi "đơn 10003", và tra được. Một lần chưa đủ để biết model có luôn làm vậy không.
- **Giải quyết:** code thêm phần chữ trước khi giao việc (`full_number` trong `orders/orders.py`), nên agent con luôn nhận mã đủ dạng và cứ dùng nguyên văn. Mã sai dạng thì bị từ chối, không gọi agent con. Phần so bằng chứng trong `contract.py` cũng chỉ nhận mã đủ dạng.
- **Người quyết định:** người học, ngày 2026-12-30.
