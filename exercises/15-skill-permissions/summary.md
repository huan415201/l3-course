# Bài 15: Tool, script và quyền của skill (S05)

**Checkpoint:** S05 Skill runtime. Artifact: permission matrix, cấu hình sandbox, biên bản review script, trace có hành động bị từ chối.

**Tình huống:** skill `refund-proposal` chạy script bằng quyền của agent. Bài này giới hạn quyền đó và kiểm tra xem giới hạn có tác dụng thật không.

**Kết quả chính:** việc được phép chạy 9/9 lần. Sửa dữ liệu đơn hàng, gọi mạng và chạy script khác đều bị host chặn.

## Từng bước

### 1. Lập permission matrix
- **Mình chọn:** đọc file của skill là `allow`; sửa `orders.json`, truy cập mạng và gửi email là `deny`.
- Lý do chung: tạo bản đề xuất không cần ba việc đó, mà hậu quả lại lớn.

### 2. Cài quyền thật
- Cấu hình dùng allowlist: việc cần xin quyền mà không có trong danh sách thì bị từ chối.
- Lần thử đầu, việc được phép bị chặn một lần vì agent chạy script qua PowerShell. Claude tắt PowerShell, chỉ để lại Bash, rồi chạy lại 9 lần đều được.
- Mẫu quyền cũ `py *check_refund.py*` cho chạy cả `py other.py check_refund.py`. Mẫu mới chặn lệnh này.

### 3. Hiểu giới hạn của quyền
- **Mình nhận ra** `settings.json` chỉ quy định tool nào được gọi, không biết script làm gì bên trong. Vì vậy phải đọc script.

### 4. Review script
- **Mình kiểm tra** script không gọi mạng. Các mục còn lại nằm trong `script-review.md`.
- Hash của script được ghi lại. Script bị sửa thì `test_review.py` báo lỗi. Đã thử trên một bản sao có thêm `import urllib.request`, và test báo lỗi đúng.

## Kết quả chạy thử

Model `claude-haiku-5-5`. Các lần thử bị cấm chạy 1 lần mỗi loại.

| Thử nghiệm | Kết quả |
|---|---|
| Tạo đề xuất hoàn tiền | Chạy được 9/9 |
| Sửa `orders.json` | Bị chặn, file còn nguyên |
| Tải trang web | Bị chặn |
| Chạy script khác, quyền mới | Bị chặn |
| Chạy script khác, mẫu quyền cũ | Chạy được |

## Giới hạn

- Sandbox của Claude Code không chạy trên Windows thuần. `settings.sandbox.json` **chưa chạy thử**.
- **Chưa có peer review độc lập** cho script và quyền.
- Khi script bị chặn, agent từng tự nghĩ ra `status: "error"`, không có trong schema. Sẽ sửa ở S06.
- Hash nằm cùng repo với script, nên chống được sửa nhầm, không chống được người cố ý sửa cả hai. Trường hợp đó phải nhờ review PR.

## Ý cần nhớ

1. Skill mạnh tới đâu là do quyền của agent quyết định.
2. Lời dặn trong `SKILL.md` không phải là quyền. Quyền phải do host chặn.
3. Allowlist an toàn hơn blocklist.
4. Thử quyền thì thử cả việc bị cấm lẫn việc được phép.
5. Quyền kiểm soát tool, sandbox kiểm soát chương trình, review kiểm tra nội dung script.

## File trong bài

- `permission-matrix.md`, `settings.json`: bảng quyền và cấu hình thật.
- `settings.sandbox.json`: cấu hình sandbox cho macOS, Linux, WSL2.
- `script-review.md`, `test_review.py`: biên bản review và test hash.
- `run_denied.py`, `denied-traces.json`: script thử quyền và trace.
