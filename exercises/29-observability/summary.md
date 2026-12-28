# Bài 29: observability và failure modes (A08)

**Yêu cầu:** trace schema, failure taxonomy có số đếm, và một phân tích nguyên nhân gốc gắn với một bài kiểm tra.

**Tình huống:** agent đã chạy được, nhưng khi có lỗi thì khó biết vì sao. Ở bài 28, phải chạy lại 18 lần mới tìm ra một lỗi, vì trace không ghi subagent trả về gì.

**Kết quả chính:** trace đầu tiên trên LangSmith làm lộ ra một lỗi có từ bài 23: lần gọi lập plan không hề có giới hạn token và thời gian, dù code có ghi. Lỗi đã được sửa và có bài kiểm tra.

## Các từ cần biết

- **Observability:** khả năng hiểu chuyện gì xảy ra bên trong agent từ dữ liệu nó ghi lại, không phải chạy lại.
- **Trace:** nhật ký từng bước của một lần chạy. **Run:** một bước trong trace, ví dụ một lần gọi model.
- **Trace schema:** quy định trace có những gì.
- **Redaction:** che dữ liệu nhạy cảm trước khi gửi đi.
- **Failure taxonomy:** danh sách các kiểu lỗi, có tên và định nghĩa, để đếm được.
- **Root-cause analysis:** lần ngược từ triệu chứng tới nguyên nhân gốc.

## Từng bước

### 1. Nơi ghi trace
- **Mình hỏi** về LangSmith và **chọn** dùng nó làm nơi chính. Trace JSON cũ được giữ, vì các test và bài đo trước đang đọc nó.
- LangSmith nằm trên cloud của LangChain, ở region APAC.

### 2. Dữ liệu được gửi
- **Mình chọn** gửi nội dung nhưng thay địa chỉ email và số thẻ bằng nhãn trước khi gửi.
- Bộ che có sẵn dừng ở 10 lớp lồng nhau, nên code tự viết hàm đi hết mọi lớp.
- Trước lần gửi đầu, gói dữ liệu được giữ lại trên máy để kiểm tra: không có API key, email hay số thẻ.
- Trace của subagent ban đầu bị mất, vì nó chạy trong context riêng. Đã nối lại.

### 3. Nhóm lỗi
- **Mình chọn** ghi cả triệu chứng và nơi sai đầu tiên, rồi đếm theo nơi sai đầu tiên.
- 21 lần không đạt trong 351 lần chạy của bài 22 đến 28: model viết thư 8, chương trình chấm 6, quản lý context 4, plan 2, subagent 1.
- Sáu lần là chương trình chấm sai, không phải agent.

### 4. Nguyên nhân gốc
- Mình hỏi về các con số tiền trong trace, và ảnh chụp có dòng `max_tokens` là 128.000, trong khi code ghi 2.000.
- LangChain nhận hai giới hạn rồi bỏ đi mà không báo, còn code tin rằng chúng đã được gửi.
- Test được viết khi còn hỏng, rồi mới sửa code. Sau khi sửa, trace thật cho thấy 2.000 token và có timeout.
- **Mình chọn** thêm một script đọc trace để phát hiện lỗi này sau khi chạy, thay vì chặn trước, để không làm dừng email của khách.

### 5. Phiên bản
- **Mình chọn** ghi cả mã commit và phiên bản từng phần. Trace cho biết đúng code, prompt và cấu hình đã chạy.

## Giới hạn

- Tên người và địa chỉ nhà không được che. Có khách thật thì phải ẩn toàn bộ nội dung.
- Mới gửi vài trace, đều cùng một email giả. Script đo của các bài trước chưa gửi trace lên LangSmith.
- 21/351 không phải là tỷ lệ lỗi của agent, vì nó gộp nhiều phiên bản và cả bản thử đã bỏ.
- Còn một lỗi chưa sửa: thư đôi khi nói "đã ghi nhận" dù agent không lưu gì.
- `check_traces.py` chỉ có ích khi có người chạy.

## Ý cần nhớ

1. Giới hạn đã ghi trong code chưa chắc là giới hạn được áp dụng. Hãy xem yêu cầu thật sự gửi đi.
2. Trace đủ để tìm nguyên nhân mà không phải chạy lại, nhưng không được trở thành nơi chứa dữ liệu khách.
3. Điểm tụt có thể do chương trình chấm. Đọc bằng chứng trước khi sửa agent.
4. Đếm theo nơi sai đầu tiên để biết sửa ở đâu, và ghi triệu chứng để biết sửa gì trước.
5. Lỗi được coi là xử lý xong khi có bài kiểm tra từng hỏng vì nó.

## File trong bài

- `trace-schema.md`, `failure-taxonomy.md`, `failures.json`, `root-cause.md`: các phần phải nộp.
- `send_trace.py`, `versions.py`, `send_paths.py`: che dữ liệu, ghi phiên bản và gửi trace.
- `first_trace.py`: gửi một trace thật rồi đọc lại. `read_trace.py`: xem lại một trace cũ.
- `check_traces.py`: báo các lần gọi model thiếu giới hạn.
- `test_send_trace.py`, `test_call_limits.py`, `test_check_traces.py`: test không gọi API và không gửi gì ra ngoài.
- `../23-agent-state/structured.py`: cách gọi model mới cho plan và replan.
