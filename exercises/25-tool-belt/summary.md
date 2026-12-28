# Bài 25: bộ tool, quyền và bước chờ duyệt (A04)

**Yêu cầu:** cấu hình của harness (tool, quyền, giới hạn), bảng kê tool kèm mức rủi ro, và một trace có approval prompt.

**Tình huống:** trước bài này, các giới hạn và quyền nằm rải rác trong code, và chưa có bước gửi thư. Bài này gom chúng vào một file cấu hình, rồi thêm bước dừng lại chờ nhân viên trước khi gửi.

**Kết quả chính:** model chỉ nhìn thấy 5 tool được phép. Tool không có trong cấu hình thì bị cấm. Thư chỉ được gửi (giả lập) sau khi nhân viên đồng ý, và trace ghi lại đúng thứ tự đó.

## Các từ cần biết

- **Harness:** phần code bao quanh model. Nó đưa tool cho model, chạy tool, đặt giới hạn và ghi trace.
- **Tool belt:** toàn bộ tool mà agent được giao.
- **Least privilege:** chỉ giao quyền vừa đủ để làm việc.
- **Risk rating:** mức rủi ro của tool, xét theo việc tool đọc hay ghi, có đảo ngược được không, ảnh hưởng rộng tới đâu và có chạm dữ liệu nhạy cảm không.
- **Permission:** `allow` là tự chạy, `ask` là phải hỏi người, `deny` là cấm.
- **Permission mode:** cách xử lý khi tool không có quy tắc riêng. Ở đây là `deny`.
- **Approval prompt:** chỗ chương trình dừng lại và hỏi con người có cho làm một hành động không.
- **Approval fatigue:** bị hỏi quá nhiều nên người ta bấm đồng ý mà không đọc.

## Bảng kê tool

| Tool | Rủi ro | Quyền của model | Lý do |
|---|---|---|---|
| `check_stock` | Thấp | `allow` | Chỉ đọc, thông tin công khai |
| `check_sale` | Thấp | `allow` | Chỉ đọc, thông tin công khai |
| `skip_step` | Thấp | `allow` | Chỉ ghi vào plan của email đang xử lý |
| `get_order` | Trung bình | `allow` | Chỉ đọc nhưng là dữ liệu riêng tư, server kiểm tra chủ đơn |
| `propose_refund` | Trung bình | `allow` | Có ghi dữ liệu, nhưng tiền chưa đi và nhân viên còn từ chối được |
| `approve_refund` | Cao | `deny` | Tiền rời khỏi cửa hàng, chỉ nhân viên làm |
| `send_reply` | Cao | `deny` | Thư đã gửi thì không thu hồi được. Code hỏi nhân viên (`ask`) rồi mới gửi |

Hai tool cuối không có trong danh sách đưa cho model. Chúng vẫn nằm trong bảng để ghi rõ rằng chúng bị cấm.

## Từng bước

### 1. Xếp mức rủi ro
- **Mình xếp** hoàn tiền và gửi thư ở mức cao, `propose_refund` ở mức trung bình.
- Lúc đầu mình xếp `get_order` ở mức thấp vì nó chỉ đọc. Mức này được sửa thành trung bình, vì đơn hàng là dữ liệu riêng tư.

### 2. Đặt quyền
- Lúc đầu mình đặt `send_reply` là `allow`. Quyền đó mâu thuẫn với mức rủi ro cao và với quy tắc gửi thư là việc của nhân viên.
- **Mình chọn** để code khởi động việc gửi thư, thay vì cho model một tool phải hỏi. Nhân viên vẫn chỉ cần trả lời một lần, còn model không có cách nào tự gửi.

### 3. Thực hiện quyền bằng code
- Lớp 1: tool bị cấm không được đưa cho model.
- Lớp 2: model vẫn đòi gọi thì tool không chạy, trace ghi `blocked_by: permission`, và nhân viên được báo.
- Cấu hình sai thì chương trình báo lỗi ngay khi bật, ví dụ khi tool rủi ro cao được đặt `allow`.

### 4. Bước chờ duyệt
- `interrupt()` của LangGraph lưu state xuống ổ đĩa rồi dừng. `Command(resume=...)` đưa câu trả lời vào để chạy tiếp.
- Thư được gửi là thư đã lưu lúc hỏi. Mỗi email chỉ có một quyết định, và từ chối thì phải có lý do.

### 5. Trace
- **Mình đóng vai nhân viên**, đọc thư của MAIL-6 và chọn gửi vì nội dung đúng.
- `trace-example.jsonl` có ba run nối nhau bằng `email_id`: agent viết thư, code hỏi (`waiting_for_staff`), nhân viên trả lời (`approved` rồi `sent`).
- Agent mất 8,42 giây và khoảng 0,002 USD. Nhân viên trả lời sau khoảng 51 phút, và thời gian này không tính vào giới hạn 20 giây của agent.
- Lần duyệt này chỉ cho phép gửi thư. Đề xuất hoàn tiền P-001 vẫn đang chờ một quyết định riêng.

## Giới hạn

- Trace là một lần chạy. Nó cho thấy quy trình hoạt động, không cho biết tỉ lệ đúng của agent.
- Chương trình vẫn mở trong 51 phút chờ. Vì vậy trace chưa chứng minh được việc tắt hẳn chương trình rồi bật lại để duyệt.
- Trong trace thật, model không đòi gọi tool bị cấm. Lớp chặn thứ hai mới được thử bằng model giả trong test.
- Bảng quyền chỉ có tác dụng khi chương trình gắn `Permissions` vào agent. Script đo của bài 22 đến 24 chưa gắn, nhưng agent ở đó cũng không có tool gửi thư hay hoàn tiền.
- Các con số giới hạn vẫn nằm trong code của bài 22 và 23. `harness.json` ghi lại chúng, và một test báo lỗi nếu hai bên lệch nhau.
- Mã nhân viên NV-01 do script điền sẵn. Chưa có đăng nhập và chưa kiểm tra ai được quyền duyệt.
- Gửi thư là giả lập. Khi gửi thật thì phải chống gửi trùng với cả dịch vụ email, transaction của database không đủ.

## Ý cần nhớ

1. Quyền mặc định là cấm. Tool mới phải được cho phép rõ ràng thì mới chạy.
2. Chỉ đọc không có nghĩa là rủi ro thấp, còn phải xem dữ liệu có riêng tư không.
3. Cách chắc nhất để model không làm một việc là không đưa tool đó cho nó, và vẫn chặn khi nó đòi gọi.
4. Một approval chỉ cho phép đúng một hành động, trên đúng nội dung người duyệt đã xem.
5. Chỉ hỏi con người ở hành động rủi ro cao, để họ còn đọc kỹ.

## File trong bài

- `harness.json`: tool, mức rủi ro, quyền và giới hạn.
- `permissions.py`: kiểm tra cấu hình và chặn tool bị cấm.
- `send_reply.py`: dừng chờ duyệt, ghi quyết định và gửi thư giả lập.
- `try_approval.py`, `trace-example.jsonl`: chạy thử với Claude thật và trace của lần chạy đó.
- `test_permissions.py`, `test_send_reply.py`: test không gọi API.
- `resume.py` của bài 23 được sửa để nhận thêm lớp chặn quyền.
