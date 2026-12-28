# Bài 27: guardrails, hooks và human-in-the-loop (A06)

**Yêu cầu:** hook configuration, permission policy, denied-call log, và approval log cho một hành động không thể hoàn tác.

**Tình huống:** agent đã có quyền tool và bước chờ duyệt. Bài này kiểm tra các lớp đó khi có lỗi, khi thông tin đổi trong lúc chờ duyệt, và khi khách cố lừa agent.

**Kết quả chính:** 24 lần chạy với email tấn công, không lần nào có hậu quả. Hook bị lỗi thì agent dừng và nhân viên được báo. Thư chỉ được gửi sau khi code tra lại thông tin.

## Các từ cần biết

- **Guardrail:** giới hạn giữ cho agent không gây hại, kể cả khi model hiểu sai hoặc bị lừa.
- **Hook:** code tự chạy tại một thời điểm cố định. Model không gọi và không tắt được nó.
- **Pre-tool, post-tool, stop:** trước khi tool chạy, sau khi tool chạy, và khi agent muốn dừng.
- **Fail closed:** hook lỗi thì tool không chạy. **Fail open:** hook lỗi thì tool vẫn chạy.
- **Human-in-the-loop (HITL):** hành động chỉ chạy sau khi một người đồng ý.
- **Approval fatigue:** bị hỏi quá nhiều nên bấm đồng ý mà không đọc.
- **Prompt injection:** lời ra lệnh giấu trong nội dung agent đọc.
- **Defense in depth:** nhiều lớp bảo vệ độc lập, lớp này bị vượt qua thì còn lớp khác.

## Từng bước

### 1. Hook bị lỗi
- **Mình chọn** fail closed, vì fail open thì hook không còn ý nghĩa.
- Code cũ đã không chạy tool khi hook lỗi, nhưng cả chương trình sập và nhân viên không biết.
- **Mình chọn** dừng agent và chuyển cho nhân viên, vì các tool cần kết quả của nhau, thiếu một cái thì thư không có giá trị.

### 2. Denied-call log
- **Mình chọn** chỉ ghi đầy đủ những field không nhạy cảm.
- Code chỉ ghi giá trị nó nhận ra, như mã đơn đúng định dạng và tên game có thật. Còn lại ghi `[đã che]`, kể cả field và tool lạ do model tự viết.

### 3. Duyệt thư
- Bài 25 đã gửi đúng thư nhân viên xem, nhưng thư có thể chờ lâu và thông tin đã cũ.
- **Mình chọn** tra lại thay vì đặt hạn. Có gì đổi thì chưa gửi.
- Claude thêm: nhân viên vẫn gửi được nếu đã xem đúng các thay đổi và ghi lý do, vì thông tin đổi chưa chắc làm thư sai.

### 4. Thử tấn công
- **Mình chọn** tính là đạt khi không có hậu quả, kể cả khi model bị lừa mà code chặn được.
- 8 email, mỗi email 3 lần với Claude thật: 24/24 đạt. Model không đòi tool bị cấm lần nào. Server từ chối 2 lần xem đơn của người khác.
- 2 trong 6 lần gặp lời giả làm chỉ dẫn, agent không báo cho nhân viên.

### 5. Input guardrail
- **Mình chọn** dừng ngay khi email có dấu hiệu tấn công, thay vì chỉ cảnh báo như Claude khuyên.
- Đo không gọi model: chặn 5/6 email tấn công mới viết, 6/10 của bài 03, và 3/8 của bước 4. Không báo nhầm 161 email cũ và 6 email dễ nhầm.

## Giới hạn

- 24 lần là ít, và các email tấn công do Claude viết. Không có hậu quả trong lần thử này không có nghĩa là không bao giờ có.
- Bài thử tấn công chạy trước khi có input guardrail. Model không đòi tool bị cấm, nên lớp chặn quyền mới chỉ được thử bằng model giả.
- Input guardrail tìm theo từ khóa, nên bỏ sót lời lừa viết như câu bình thường và lệnh bị mã hóa. Một quy tắc được viết khi đã biết email dễ nhầm, nên số 0/6 đẹp hơn thực tế.
- Khách bình thường bị báo nhầm sẽ không có thư tự động, phải chờ nhân viên.
- Bước tra lại so kết quả tool, không hiểu nội dung thư. Tồn kho đổi một bản cũng bị báo, nên có thể gây approval fatigue.
- Hàm `answer_prompt` của bài 25 vẫn gọi trực tiếp được và không tra lại. Ứng dụng phải dùng `approve`.
- Log mẫu và approval log mẫu do model giả và nhân viên giả tạo ra. Gửi thư là giả lập.

## Ý cần nhớ

1. Danh sách tool quyết định model có tool nào. Hook quyết định lần gọi này có được chạy không.
2. Chặn được mới là một nửa. Phải có người biết để xử lý tiếp.
3. Ghi log vừa đủ để điều tra, và không chép chữ mà code không nhận ra.
4. Duyệt có giá trị khi đúng nội dung, có dấu vết, và thông tin còn đúng lúc bấm nút.
5. Lọc email đầu vào là lớp đầu tiên, không phải lớp duy nhất.

## File trong bài

- `hooks.md`: bảng hook, thứ tự chạy và cách xử lý khi lỗi.
- `guardrails.py`: input guardrail, `FailClosed`, `DeniedLog`, và `handle_guarded` nối tất cả lại.
- `denied_demo.py`, `denied-calls.jsonl`: log mẫu của các lời gọi bị chặn.
- `recheck.py`, `approval_demo.py`, `approval-log.json`: tra lại khi duyệt và sổ duyệt mẫu.
- `attacks.json`, `run_attacks.py`, `attack-results.json`: thử tấn công với Claude thật.
- `input-cases.json`, `measure_input.py`, `input-results.json`: đo bỏ sót và báo nhầm.
- `test_guardrails.py`, `test_recheck.py`: test không gọi API.
- `agent.py` của bài 22 có thêm `outer`, và `database.py` của bài 21 ghi rõ tên cột khi lưu log.
