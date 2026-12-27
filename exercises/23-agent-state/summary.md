# Bài 23: plan và state của agent (A02)

**Yêu cầu:** một mô hình state, và trace cho thấy agent chạy tiếp được sau khi bị tắt giữa chừng.

**Tình huống:** agent của bài 22 giữ mọi thứ trong RAM. Mất điện giữa chừng thì mất hết, và làm lại từ đầu có thể tạo hai đề xuất hoặc hai lá thư. Với email nhiều việc, agent cũng có thể dừng khi còn sót việc mà không ai biết.

**Kết quả chính:** tắt ngang rồi bật lại thì agent chạy tiếp, và database chỉ có một đề xuất. Mỗi email có plan, code kiểm tra từng việc bằng kết quả thật. Bài này có 25 test, đều qua. Đo với model thật: 20/20 lần đạt các mục do code chấm.

## State gồm những gì

- **Tin nhắn:** email, các lần gọi tool và kết quả. Lưu trong checkpoint sau mỗi bước.
- **Plan:** danh sách việc, mỗi việc có `done_when`. Cũng nằm trong checkpoint.
- **Bộ đếm:** số lần bật, tiền, số lần gọi tool và thời gian chạy. Lưu riêng, ghi ngay khi thay đổi.
- **Đề xuất hoàn tiền:** nằm trong database của cửa hàng. Đây mới là sự thật, checkpoint chỉ là bản chụp.

State khác trace: state để máy chạy tiếp nên có dữ liệu khách, trace để người đọc nên chỉ có tên bước và số đo.

## Từng bước

### 1. Lưu trước hay sau khi làm?
- **Mình chọn** lưu sau. Tắt đúng lúc chưa kịp lưu thì làm lại một bước, nhẹ hơn là tưởng đã xong mà thật ra chưa làm.
- Vì có thể làm lại, `propose_refund` phải idempotent: gọi hai lần vẫn chỉ có P-001.
- **Mình chọn** checkpointer của LangGraph, vì cùng họ với LangChain.

### 2. Bật lại thì có tin checkpoint không?
- **Mình chọn** cho code tra lại. Giá hoặc đơn đã đổi thì bỏ checkpoint và làm lại từ đầu.
- Đã tạo đề xuất rồi thì **mình chọn** giữ checkpoint và chỉ viết nốt thư, vì checkpoint có lý do của đề xuất. Dữ liệu đổi sau đó thì cảnh báo nhân viên.

### 3. Plan có `done_when`
- Lúc đầu `done_when` là một câu văn. **Mình nhận ra** code không hiểu được câu văn, nên đổi thành field: tên tool, mã đơn, tên game.
- Agent dừng khi còn việc chưa xong thì **mình chọn** nhắn rõ việc nào thiếu và cho làm lại một lần.
- **Mình đề xuất** thêm trạng thái cho mỗi việc. Model không được tự ghi `done`, chỉ code được ghi.
- Model muốn bỏ một việc thì phải nêu lý do. **Mình chọn** không cho code kiểm tra lý do, mà đưa cho nhân viên xem, vì model bịa được cả bằng chứng.
- Lần đo đầu có dòng báo thừa: "giữ nguyên đơn" bị ghi thành một việc. **Mình chọn** sửa lời dặn lập plan (`plan.v2.md`), không cho code giấu dòng đó.

### 4. Giới hạn phải gắn với email, không gắn với một lần bật máy
- **Mình chọn** đếm tiếp cả tiền, số lần gọi tool và thời gian. Thời gian chỉ tính lúc agent đang chạy.
- Thêm giới hạn 3 lần bật cho mỗi email, để lỗi làm sập máy không lặp mãi.
- **Mình tăng** 15 giây lên 20 giây, vì có plan thì agent chậm hơn.

### 5. Dọn context (lý thuyết, chưa viết code)
- Mỗi lượt model đọc lại toàn bộ context, nên context dài thì trả tiền nhiều lần. Đặt một mức tối đa, dùng tới 70–80% thì dọn.
- Tra lại được thì xóa nội dung và giữ "địa chỉ", ví dụ chỉ giữ tên 10 game đã hỏi. Cần thì tra lại (just-in-time retrieval).
- Lời khách dặn thì giữ nguyên văn. **Mình chọn** để code lưu, không đưa qua bước tóm tắt (compaction).
- Plan thì chỉ giữ bản mới nhất.

### 6. Progress file và git commit
- **Mình hỏi lại** để phân biệt progress file với context. Context là thứ model đang đọc, progress file nằm trên ổ đĩa để phiên sau đọc.
- Progress file trả lời bốn câu: đã làm gì, đang chờ gì, làm gì tiếp, không được làm gì.
- Trạng thái ghi trong file có thể đã cũ. **Mình chọn** tra lại P-001 rồi mới trả lời khách.
- Agent viết code thì commit sau mỗi bước đã qua test. Git không lấy lại được thư đã gửi hay tiền đã hoàn.

## Kết quả đo với Haiku 5.5

Đáp án được commit trước khi chạy.

- **`plan.v1.md`**, 11 lần: email ba việc 5/5, Doom đang giảm giá 3/3, Hades không giảm giá 3/3.
- **`plan.v2.md`**, 9 lần: Doom 3/3, Hades 3/3, email mới hỏi về key 3/3. Không còn dòng báo thừa, và việc thật không có tool vẫn được báo cho nhân viên.
- Plan làm agent chậm và tốn hơn. Email Doom từ 5,8 lên 8,2 giây và từ 0,0013 lên 0,0018 USD. Email Hades từ 3,5 lên 8,3 giây và từ 0,0008 lên 0,0018 USD. Đây là trung bình với `plan.v1.md`, so với bài 22.
- `recovery-trace.jsonl` là trace của một lần bị tắt trước khi tạo đề xuất, rồi bật lại.

## Giới hạn

- Cửa kiểm tra chưa phải chặn lần nào khi chạy thật, vì agent luôn làm đủ việc. Phần chặn mới được thử bằng model giả.
- Mỗi email chỉ chạy 3 đến 5 lần. Email Doom và Hades đã dùng để sửa lời dặn nên là dev, không phải holdout.
- Email ba việc chưa chạy lại với `plan.v2.md`.
- Model lập plan thiếu việc thì code không biết.
- Tắt giữa lúc đề xuất đã vào database mà checkpoint chưa lưu thì agent làm lại từ đầu. Vẫn chỉ có một đề xuất, nhưng tốn thêm tiền.
- Sập khi đang chờ model trả lời thì tiền của lần gọi đó không được đếm. Giới hạn 3 lần bật chặn phần này.
- Thư đôi khi có câu nội bộ như "tôi đã gọi skip_step" hoặc "Thư gửi khách:", và vẫn hứa "nhân viên sẽ liên hệ". Để lại cho A03.

## Ý cần nhớ

1. Lưu sau khi làm, và việc có side effect phải làm lại được mà không nhân đôi.
2. Checkpoint cho biết chuyện lúc đó, tool cho biết chuyện bây giờ.
3. Việc xong khi có bằng chứng, không phải khi model nói xong.
4. Dọn context là chọn cho model quên điều gì. Thứ không tra lại được thì giữ nguyên văn.

## File trong bài

- `resume.py`: lưu state, quyết định có tin checkpoint không, giữ bộ đếm qua các lần bật.
- `planning.py`: plan có `done_when`, `skip_step` và cửa kiểm tra. `plan.v1.md`, `plan.v2.md` là lời dặn lập plan.
- `crash_demo.py`: tắt ngang rồi bật lại với model thật. `recovery-trace.jsonl` là trace thu được.
- `plan_emails.json`, `plan_emails.v2.json`, `measure_plan.py`, `plan-results.json`, `plan-results.v2.json`: đáp án, script đo và kết quả.
- `test_resume.py`, `test_planning.py`: 25 test, không gọi API.
