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

## 2. Prompt cũ nhắc tới tool mà agent chính không còn thấy

- **Loại:** semantic. Git không báo gì, vì phần mới không sửa file nào của phần cũ.
- **Bên thứ nhất:** `system.v1.md` (bài 18) và mô tả của `propose_refund` (bài 19) bảo xem đơn bằng `get_order`.
- **Bên thứ hai:** `reader.py` ẩn `get_order`, `check_stock`, `check_sale` khỏi agent chính, vì việc tra cứu đã giao cho agent con.
- **Bằng chứng:** tìm tên ba tool cũ trong mọi thứ agent chính có thể nhìn thấy. Có thêm hai chỗ do code viết: câu báo lỗi của `propose_refund` (`tools.py`) và câu nhắc việc chưa xong (`planning.py`).
- **Giải quyết:** viết phiên bản mới cho bản nhiều agent: `main-system.v2.md` và `propose-refund.v7.json`, chỉ khác tên tool. `main_agent.py` đổi tên trong hai câu do code viết. Bản một agent giữ nguyên phần chữ cũ. `test_main_agent.py` kiểm tra agent chính không còn thấy tên cũ, trừ khi chính khách viết ra.
- **Người quyết định:** người học, ngày 2026-12-30.
- **Còn lại:** `versions.py` (bài 29) vẫn ghi prompt của agent chính là `system.v1`, nên phải sửa trước khi đo bản nhiều agent.

## 3. Hai kết quả tồn kho khác nhau trong cùng một email

- **Loại:** factual. Đây là tình huống giả định khi học, chưa xảy ra trong lần chạy nào.
- **Bên thứ nhất:** agent con 1 đọc kho lúc 10:00:01, thấy còn 3 bản. Báo cáo đến sau.
- **Bên thứ hai:** agent con 2 đọc kho lúc 10:00:06, thấy đã hết. Báo cáo đến trước.
- **Bằng chứng:** cả hai cùng nguồn là `check_stock`, nên so giờ đọc database, không so giờ báo cáo đến. Kết quả đọc muộn hơn được tin hơn, và tra lại một lần là cách phân định chắc nhất.
- **Giải quyết:** chưa thêm code phát hiện lúc viết thư. Dựa vào `recheck.py` (bài 27): khi nhân viên đồng ý gửi, code tra lại mọi thứ agent đã tra, có gì đổi thì giữ thư lại và báo nhân viên.
- **Giới hạn đã biết:** thư có thể ghi số cũ và nhân viên phải sửa. Evidence log chưa ghi giờ đọc. Bước tra lại không đọc lá thư, nên có thể báo thừa.
- **Người quyết định:** người học, ngày 2026-12-30.
