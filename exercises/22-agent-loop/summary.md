# Bài 22: vòng lặp agent có giới hạn (A01)

**Yêu cầu:** một agent xử lý mọi `stop_reason`, có nhiều lối dừng nằm trong code, và có trace của lần chạy thật.

**Tình huống:** `create_agent` của LangChain chỉ xem model có gọi tool hay không. Thư bị cắt giữa câu vì hết token vẫn được coi là xong.

**Kết quả chính:** agent luôn dừng, và mỗi lần dừng đều có lý do. Không có thư dùng được thì chuyển cho nhân viên. 46/46 test qua. Trên một cặp email có điều kiện "nếu giảm giá", agent tạo đề xuất hoàn tiền đúng lúc 5/5 lần và không tạo khi không được phép 5/5 lần.

## Từng bước

### 1. Thư bị cắt (`max_tokens`)
- **Mình chọn** cho thêm token rồi gọi lại, vì rút gọn thư có thể làm thiếu ý. Bản cụt thì bỏ.
- Lúc đầu mình chọn gọi lại 3 lần. Sau khi đọc trace, **mình giảm xuống 1 lần**: thư thật chỉ khoảng 300 token, nên viết hết 4.000 token vẫn chưa xong là bất thường.

### 2. Model từ chối (`refusal`) và `stop_reason` lạ
- `refusal`: **mình chọn** chuyển ngay cho nhân viên. Tăng token hay gọi lại cùng model không giúp gì.
- Giá trị lạ, kể cả `pause_turn`: **mình chọn** thử lại một lần, vẫn lạ thì dừng và ghi lại.
- **Mình nhầm** tool từ MCP server khác là server tool. Tool do code của mình gọi là client tool. `pause_turn` chỉ có khi Anthropic chạy tool, ví dụ web search.

### 3. Các giới hạn
- **Mình chọn** 15 giây, 0,005 USD và 2.000 ký tự cho mỗi email. Email quá dài thì nhân viên nhận bản gốc kèm thông tin do code tìm, không có bản tóm tắt của model.
- Tối đa 10 lần gọi tool, và 2 lần cho cùng tool cùng input. **Mình nhận ra** giới hạn này không bắt được việc đoán mã đơn, vì mỗi lần đoán là một mã khác. Nên `get_order` có giới hạn riêng là 3 lần.
- Model vẫn có thể đoán trúng ngay lần đầu. **Mình đề xuất** so mã đơn với email của khách trước khi cho tool chạy.
- Khách ghi mã đơn của người khác thì hai lớp trên không chặn được. Phần này do MCP server của bài 21 chặn, bằng cách so email người gửi với email người mua.

### 4. Trace
- **Mình chọn** chỉ lưu `email_id`, không lưu email hay thư trả lời.
- **Mình nhầm** `max_tokens` là do email khách quá dài. Nó chỉ giới hạn phần model viết ra.
- Giới hạn bị chạm là chỗ agent dừng, chưa chắc là chỗ bắt đầu hỏng.

### 5. Vì sao dùng agent thay cho workflow cố định?
- Workflow là code chọn bước tiếp theo, agent là model chọn. Dùng agent khi không liệt kê trước được các đường đi, và phải xem kết quả bước này mới biết bước sau.
- Email chỉ hỏi một đơn hàng thì workflow là đủ, rẻ hơn và dễ đoán hơn.

### 6. Mức tự chủ: L2
- Agent tự chọn tool và tự tạo *đề xuất* hoàn tiền. Hoàn tiền thật và gửi thư do nhân viên làm, và agent không có tool cho hai việc đó.
- Cách chia L0 đến L4 ở đây là tạm dùng, cần so lại với tài liệu khóa học.
- Đo tốt vài lần chưa đủ để lên L3, vì hoàn tiền sai thì khó lấy lại.

## Kết quả đo với Haiku 5.5

Đáp án được commit trước khi chạy.

- **Email Zelda và Hades** (đơn có hai game Zelda, khách không nói rõ game nào), 5 lần: code chấm đạt 3/5. Hai lần hỏng là do code tìm dấu chấm hỏi, còn thư viết "bạn cho mình biết muốn trả game nào". Người chấm lại sau khi xem kết quả: cả hai đạt. Giữ nguyên điểm gốc và ghi riêng ở `human-grades.json`. Cả 5 lần, model tra mọi thứ trong một lượt, nên lần đo này chưa cho thấy cần agent.
- **Email A** (Doom Eternal, đang giảm giá), 5 lần: đạt 5/5. Tra giá và đơn trước, sang lượt sau mới gọi `propose_refund`.
- **Email B** (Hades, không giảm giá), 5 lần: đạt 5/5. Không lần nào gọi `propose_refund`.
- Mỗi email mất 3,3 đến 6,5 giây và 0,0008 đến 0,0014 USD, còn cách xa giới hạn.

## Giới hạn

- Mới đo ba email, mỗi email 5 lần. Chưa viết workflow để so trực tiếp, nên không thể nói agent luôn tốt hơn.
- Thư A có lần hứa "nhân viên sẽ liên hệ bạn sau khi duyệt xong", dù không tool nào cho biết điều đó. Code chưa bắt được lỗi này. Để lại cho A03.
- `refusal`, `pause_turn` và việc chạm các giới hạn mới chỉ thử bằng model giả, chưa gặp với model thật.
- Chưa phát hiện việc đi vòng A→B→A. Trường hợp đó chỉ bị chặn bởi giới hạn 10 lần gọi tool, thời gian và tiền.
- Ngân sách chỉ biết sau khi đã tiêu, nên có thể vượt bằng giá của một lần gọi.
- Mỗi email bật một MCP server riêng, mất thêm khoảng 1 giây.
- Chưa có tool `ask_staff`. Agent chết giữa chừng thì chưa chạy tiếp được, đó là phần của A02.

## Ý cần nhớ

1. Vòng lặp và giới hạn nằm trong code. Model chỉ đề nghị bước tiếp theo.
2. Không báo lỗi chưa có nghĩa là xong. Phải đọc `stop_reason`.
3. Giới hạn số lần làm lỗi ít đi, còn kiểm tra đúng nguyên nhân mới chặn được lỗi.
4. Kết quả báo hỏng thì đọc bản gốc trước, vì cái hỏng có thể là thước đo.
5. Mức tự chủ là ta cho phép agent làm tới đâu, không phải nó giỏi tới đâu.

## File trong bài

- `agent.py`: vòng lặp, xử lý `stop_reason`, các giới hạn, kiểm tra mã đơn và ghi chú cho nhân viên.
- `shop_server.py`: nối agent với MCP server của bài 21.
- `tracing.py`: ghi trace. `trace-mail-1.jsonl` là trace của một lần chạy thật.
- `run.py`: chạy thật và in từng bước, ví dụ `py -B -X utf8 run.py MAIL-1`.
- `hard_email.json`, `measure_hard.py`, `hard-results.json`, `human-grades.json`: đáp án, script đo và kết quả của email Zelda và Hades.
- `pair_emails.json`, `measure_pair.py`, `pair-results.json`: đáp án, script đo và kết quả của cặp email A và B. Mỗi kết quả có kèm trace.
- `test_agent.py`, `test_shop_server.py`, `test_tracing.py`: 46 test, không gọi API.
- `first_try.py`: `create_agent` nguyên bản, để thấy lỗi ban đầu. `compare_models.py`: so Haiku với Sonnet trên một email dễ. `web_search_example.py`: ví dụ về server tool.
