# Budget của một email nhiều việc

Người học chốt ngày 2026-12-31, trước khi viết code. Các con số nằm trong `budgets.json`, và code đọc trực tiếp từ file đó.

- **Budget:** mức tối đa mà cả một lần xử lý email được dùng. Bước lập danh sách, mọi worker và bước viết thư dùng chung một bộ đếm.
- **Fallback:** cách xử lý đã định trước khi chạm giới hạn.
- **Phần để dành:** worker không được dùng, để luôn còn đủ cho bước viết thư.

| Budget | Mức cho cả email | Để dành cho viết thư | Fallback khi chạm |
|---|---|---|---|
| Thời gian | 20 giây | 8 giây | Dừng worker, viết thư từ kết quả đã có |
| Tiền | 0,005 USD | 0,0012 USD | Không gọi thêm worker, viết thư từ kết quả đã có |
| Token | 40.000 | 5.000 | Như trên |
| Số lần gọi tool | 15 | Không cần, vì viết thư không gọi tool | Worker không được gọi tool nữa, phải báo cáo từ những gì đã có |
| Worker cùng lúc | 3 | Không cần | Lần giao sau chờ tới lượt |

Hệ thống lùi từng bước: thư đầy đủ (`complete`), thư thiếu một phần có nêu tên phần thiếu (`partial`), rồi nhân viên kèm những kết quả đã tra được (`needs_staff`).

**Các con số lấy từ đâu**

- 20 giây, 0,005 USD, 15 lần gọi tool và 3 worker giữ nguyên từ các bài trước.
- Ba lần viết thư ở bài 31 mất 4,89 đến 7,50 giây, tối đa 0,001014 USD và 3.657 token. Phần để dành cao hơn các mức đó một chút.
- Email tốn nhất ở bài 31 dùng 27.095 token. 40.000 bằng khoảng 1,5 lần.
- `one_worker_call` là mức ước lượng cho một lần gọi model của worker. Code giữ chỗ trước mức này, vì ba worker chạy cùng lúc có thể cùng thấy "còn tiền" rồi cùng tiêu lấn vào phần để dành.

Các con số dựa trên rất ít lần chạy, nên có thể phải chỉnh khi có thêm số đo.
