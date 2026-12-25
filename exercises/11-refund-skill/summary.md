# Bài 11: Cấu tạo một skill (S01)

**Checkpoint:** S01 Agent Skill anatomy. Artifact cần nộp: `SKILL.md` và invocation traces.

**Tình huống:** cửa hàng game nhận email xin hoàn tiền. Skill `refund-proposal` giúp agent đọc email và tạo bản đề xuất hoàn tiền để nhân viên duyệt. Skill không hoàn tiền và không gửi thư.

**Kết quả chính:** cả 3 email thử đều gọi đúng skill, chạy script và khớp đáp án đã commit trước. 8/8 test của script qua.

## Từng bước

### 1. Viết `description`
- **Mình viết ban đầu:** không dùng skill khi email có yêu cầu khác.
- **Chỗ sai:** một email có thể vừa xin hoàn tiền vừa hỏi việc khác. Khi đó "dùng" và "không dùng" mâu thuẫn nhau.
- **Mình sửa:** không dùng khi email **không có** yêu cầu hoàn tiền. Claude thêm các việc dễ nhầm: tồn kho, khuyến mãi, lỗi game.

### 2. Đặt `name`
- **Mình chọn** `refund-proposal`: đúng quy tắc đặt tên và nói rõ skill chỉ đề xuất.
- Agent chọn skill dựa vào `name` và `description`, chọn rồi mới đọc body. Vì vậy "dùng khi nào" phải nằm trong `description`.

### 3. Viết các bước trong body
- **Mình chia** 4 trường hợp theo việc email có hay không có mã đơn và số tiền. Thiếu thì để trống hoặc hỏi lại khách, không đoán.
- **Còn thiếu:** bước kiểm tra số tiền. Sau gợi ý, mình thêm bước này và giao cho code.
- **Claude chọn, mình chưa sửa lại:** thiếu cả hai thông tin thì soạn câu hỏi cho khách, thay vì chỉ ngừng.

### 4. Chốt đáp án trước khi chạy
- Với email đòi hoàn -20 USD, **mình ghi** `amount_usd` là 0.
- **Đúng phải là** -20. Model chép đúng điều email nói, code mới là phần chặn. Đáp án được sửa trước khi chạy.

### 5. Câu ôn tập
- Đơn đã được hoàn trước đó, khách đòi thêm 45 USD. Mình đúng khi nói code phát hiện, vì model không thấy dữ liệu đơn hàng.
- **Mình nhầm** `decision` là `propose`. Code thấy có vấn đề thì phải là `review`.

## Kết quả chạy

Model `claude-haiku-5-5`, mỗi email chạy 1 lần trong một phiên mới. Đơn ORD-10001 khách đã trả 60 USD.

| Email | `amount_usd` | `decision` | So với đáp án |
|---|---|---|---|
| Hoàn 25 USD, hỏi thêm Zelda | 25 | `propose` | Đúng |
| Hoàn -20 USD | -20 | `review` | Đúng |
| Hoàn "một ít tiền" | `null` | `review` | Đúng |

Trace của cả ba: gọi skill, chạy `check_refund.py`, trả bản đề xuất, dừng.

## Giới hạn

- Mới có 3 email, mỗi email 1 lần. Kết quả cho thấy skill chạy được, chưa cho thấy nó tốt hơn khi không có skill. Phần so sánh thuộc S03.
- Chưa đo skill có bị gọi nhầm không. Phần đó thuộc S04.
- Agent viết thêm vài câu ngoài JSON, nên code đọc kết quả phải tách phần JSON ra.
- Script chưa kiểm tra người gửi có phải chủ đơn không, vì dữ liệu giả chưa có thông tin này.
- Trace đã thay đường dẫn riêng của máy bằng `<project>`, và cắt mỗi kết quả tool còn tối đa 400 ký tự.

## Ý cần nhớ

1. `description` quyết định skill có được gọi hay không. Body chỉ được đọc sau đó.
2. Model chép điều email nói, code kiểm tra với dữ liệu đơn hàng.
3. Code thấy vấn đề thì `review`, mọi thứ hợp lệ thì `propose`.
4. Thiếu thông tin thì báo lại hoặc hỏi, không đoán và không im lặng dừng.

## File trong bài

- `refund-proposal/SKILL.md`: skill.
- `refund-proposal/scripts/check_refund.py`: kiểm tra đơn và số tiền, chỉ đọc dữ liệu.
- `refund-proposal/assets/orders.json`: đơn hàng giả.
- `test_check_refund.py`: test script, không gọi model.
- `trace-cases.json`: 3 email và đáp án.
- `run_traces.py`, `traces.json`: chạy agent và trace đã ghi.
