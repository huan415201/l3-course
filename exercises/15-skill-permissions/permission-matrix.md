# Permission matrix: refund-proposal

Quyền được cài trong `settings.json` và do Claude Code chặn, không dựa vào lời dặn trong `SKILL.md`. Chế độ `dontAsk`: việc nào không có trong danh sách `allow` và cần hỏi thì bị từ chối.

| Hành động | Tool | Quyền | Lý do |
|---|---|---|---|
| Gọi skill | Skill | allow | Bắt đầu công việc |
| Đọc file trong thư mục dự án | Read | allow | Cần đọc `SKILL.md` và script |
| Chạy `check_refund.py` | Bash | allow | Việc chính của skill, script chỉ đọc dữ liệu |
| Chạy `validate_proposal.py` (từ bài 16) | Bash | allow | Kiểm tra output, script chỉ đọc dữ liệu |
| Chạy script hoặc lệnh khác cần xin quyền | Bash | deny | Skill không cần |
| Sửa `orders.json` hoặc file khác | Edit, Write, Bash | deny | Dữ liệu đơn hàng là căn cứ để kiểm tra tiền |
| Truy cập mạng | WebFetch, WebSearch, Bash | deny | Skill không cần, và dữ liệu có thể bị gửi ra ngoài |
| Dùng PowerShell | PowerShell | deny | Một shell là đủ, thêm shell là thêm quyền phải quản lý |
| Đọc `~/.ssh/` | Read | deny | Không liên quan, rất nhạy cảm |
| Gửi email, hoàn tiền | Không có tool | deny | Chỉ nhân viên làm |

Không có hành động nào ở mức `ask`, vì skill không có việc nào vừa cần thiết vừa khó hoàn tác.

## Giới hạn

- Các luật này chặn *tool call* của agent. Chúng không giới hạn những gì `check_refund.py` làm sau khi đã chạy. Vì vậy phải review script, và cần sandbox nếu muốn chặn ở mức hệ điều hành.
- Sandbox của Claude Code chạy trên macOS, Linux và WSL2, không chạy trên Windows thuần. `settings.sandbox.json` là cấu hình viết sẵn, **chưa chạy thử**.
