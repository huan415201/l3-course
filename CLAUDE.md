# Hướng dẫn cho Claude

Repo học tập: trợ lý chăm sóc khách hàng cho cửa hàng game. Đọc `docs/design.md` trước khi thêm hoặc đổi phần nào của ứng dụng.

## Cách làm việc với người học

- Trả lời bằng tiếng Việt, từ đơn giản. Giữ keyword tiếng Anh và giải thích nó.
- Người học mới học code: mỗi lần một bước nhỏ, có ví dụ, gợi ý trước rồi mới đưa đáp án.
- Người học quyết định thiết kế và nội dung. Claude viết code, chạy đo và giải thích kết quả, kể cả giới hạn của số đo.

## Quy trình mỗi bài

1. Tạo branch mới từ `main` đã cập nhật: `exercise/<số>-<tên>`.
2. Commit câu hỏi, đáp án và tiêu chí chọn trước khi đo, để không sửa đáp án theo kết quả.
3. Viết `summary.md` tiếng Việt trong thư mục bài, theo mẫu `exercises/10-prompt-templates/summary.md`.
4. Chạy test, mở PR vào `main`, rồi merge khi bài đã xong.

## Quy tắc

- Repo đang Public: không đưa email thật, thông tin cá nhân, API key hay dữ liệu khách thật vào.
- Quyền, số tiền và quy tắc nghiệp vụ phải kiểm tra bằng code, vì lời dặn trong prompt có thể bị lừa.
- Model không được có tool gửi thư hay hoàn tiền. Hai việc đó chỉ nhân viên làm.
- Holdout đã xem câu sai rồi sửa theo thì trở thành dev. Lần sau phải dùng holdout mới.
- Không sửa nội dung prompt đã khóa hash. Tạo phiên bản mới.

## Lệnh

- Chạy Python bằng `py -B -X utf8 <file>` để in được tiếng Việt và không tạo `__pycache__`.
- Danh sách test nằm trong `README.md`. Repo chưa có CI, nên phải tự chạy test trước khi merge.
- Script đo gọi model qua `claude -p`, tối đa 9 lần gọi cùng lúc.
