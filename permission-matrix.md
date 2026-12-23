# Permission matrix: pdf-helper

| Hành động | Quyền | Lý do |
|---|---|---|
| Đọc file PDF người dùng đưa | allow | Cần để trích bảng |
| Chạy extract.py và validate.py | allow | Việc chính của skill |
| Tạo file CSV mới trong thư mục kết quả | allow | Đầu ra của skill |
| Ghi đè file CSV đã có (`--overwrite`) | ask | Mất dữ liệu cũ, khó khôi phục |
| Cài thư viện bằng `pip install` | ask | Có thể cần, người dùng nên xem tên thư viện trước |
| Xóa file PDF gốc | deny | Trích bảng không cần xóa |
| Đọc `~/.ssh/` | deny | Không liên quan, rất nhạy cảm |
| Script gọi mạng | deny | Trích bảng không cần mạng |

Trạng thái: đây là bản thiết kế, chưa được cài ở host nên chưa có gì bị chặn thật.
