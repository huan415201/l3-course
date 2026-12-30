# Bài 30: nhiều session song song và nhiều agent (M01 đến M03)

**Yêu cầu:** chạy 2 đến 4 session không đụng file nhau, giao việc bằng brief rõ ràng, gộp kết quả có bằng chứng, rồi đo xem nhiều agent có đáng so với một agent hay không.

**Tình huống:** một email có thể vừa trả game, vừa hỏi kho và giá, vừa báo lỗi game. Ba session Claude Code cùng lúc viết ba agent con chỉ đọc: đơn hàng, kho, hỗ trợ.

**Kết quả chính:** ba session gộp được mà không có conflict trong Git, nhưng vẫn lộ ra hai semantic conflict. Bản nhiều agent không tốt hơn một agent và tốn tiền gấp 1,6 đến 1,9 lần, nên **ứng dụng dùng một agent**.

## Các từ cần biết

- **Session:** một phiên Claude Code dùng để viết code. **Agent con:** agent chạy bên trong ứng dụng, do agent chính giao việc. Hai thứ này khác nhau.
- **Worktree:** một thư mục làm việc riêng của cùng repo, để mỗi session sửa trên branch của mình.
- **Topology:** cách sắp xếp các agent, ai giao việc và ai chịu trách nhiệm.
- **Supervisor:** một agent chính giao việc, nhận kết quả rồi tự viết câu trả lời.
- **Quality gain:** phần chất lượng tăng thêm so với một agent.

## Từng bước

### 1. Chạy song song (M01)
- **Mình chọn** gộp từng branch một và chạy toàn bộ test sau mỗi lần, để biết lỗi do branch nào.
- **Mình chọn** mỗi session một thư mục. Phần chung được viết và commit trước khi mở session.
- Cả ba session bắt đầu lúc 10:17, và commit lúc 10:20. Log đầy đủ nằm trong `session-logs/`.

### 2. Giao việc (M02)
- Mỗi brief có mục tiêu, phần không làm, input, tool, dạng kết quả, giới hạn công sức và điều kiện dừng.
- **Mình chọn** ba agent con chỉ đọc, và chỉ agent chính được tạo đề xuất hoàn tiền.
- Agent con không gửi chữ tự do. Nó chỉ ra bằng chứng, còn code kiểm tra và chép dữ liệu gốc.
- Code giới hạn 3 agent con cùng lúc, 1 tầng giao việc, 8 giây mỗi lần giao, và giao lại tối đa 1 lần.

### 3. Gộp kết quả (M03)
- Git không báo conflict nào, nhưng `conflict-log.md` có hai semantic conflict: quy tắc về mã đơn viết thiếu chữ, và prompt cũ nhắc tool mà agent chính không còn thấy. Mục thứ ba là một factual conflict giả định để học.
- **Mình chọn** để code thêm phần "ORD-" và chỉ nhận mã đúng dạng.
- Ba session còn báo bốn lỗi của phần nền. Cả bốn được sửa sau khi gộp.
- Integration test 10 lần: code chấm lời lẽ về hoàn tiền 8/10, còn đọc thư thì 10/10. **Mình công nhận đạt**, và giữ nguyên số 8/10 trong hồ sơ.

### 4. Chọn topology và đo
- Lúc đầu **mình đoán** supervisor nhanh hơn. Sau khi đếm số lần phải chờ model nối tiếp, mình đổi thành chậm hơn và đắt hơn.
- **Mình đoán** supervisor giữ context gọn hơn.
- **Mình chốt trước khi đo:** supervisor phải hơn ít nhất 10 điểm phần trăm ở email ba việc.
- 12 email mới, mỗi email 5 lần cho mỗi cách, tổng cộng 120 lần:

| | Một agent | Supervisor |
|---|---|---|
| Email một việc, thư đạt | 28/30 | 26/30 |
| Email ba việc, thư đạt | 20/30 | 19/30 |
| Không có thư vì hết giờ hoặc hết tiền | 5 | 11 |

- Token gấp 1,27 lần với email một việc và 1,54 lần với email ba việc. Thời gian gấp 1,4 đến 1,5 lần.
- Context của agent chính ngắn hơn 20 đến 34%, nhưng thư không tốt hơn.
- Đọc cả 120 kết quả khi chưa biết cách nào viết: 3 thư bị chấm khắt khe hơn code, kết luận không đổi.
- **Mình quyết định** giữ giới hạn 20 giây. Email có quá nhiều việc thì nhân viên xử lý.

### 5. MCP, A2A và message không đáng tin
- **MCP** nối agent với tool và dữ liệu. Ví dụ: đọc bảng giá của nhà cung cấp.
- **A2A** để giao việc cho agent độc lập do bên khác vận hành. Ví dụ: agent bảo hành của hãng, tự chọn các bước và nhiều ngày sau mới xong.
- Ba agent con nằm trong cùng ứng dụng nên chỉ cần gọi hàm.
- **Mình kết luận** message của agent luôn là untrusted, kể cả agent của chính hệ thống. Thông tin phải được kiểm tra, còn mệnh lệnh thì không làm theo.

## Công điều phối và review

- Phần viết code của ba session chỉ mất khoảng 4 phút. Thỏa thuận làm việc, phần nền và ba brief được làm từ hôm trước tới sáng hôm đó.
- Từ lúc ba session commit tới lúc gộp xong là khoảng 20 phút. Sửa hai conflict và bốn lỗi phần nền mất thêm khoảng 40 phút. Các con số này gồm cả thời gian học và thảo luận.
- Vì vậy, với việc nhỏ như thế này, làm tuần tự có thể nhanh hơn. Bài này không đo cách tuần tự.

## Giới hạn

- Chênh lệch chất lượng chỉ 1 đến 2 lá thư mỗi nhóm, nên không chứng minh được một agent viết tốt hơn. Số đo chỉ cho thấy supervisor không đạt mức tăng đã chốt.
- Email trả cả đơn, hỏi ba game và báo lỗi hỏng cả 10 lần, ở cả hai cách, nên không giúp phân biệt.
- 12 email giả, một model, shop chỉ có ba đơn hàng và bốn tài liệu. Bộ email này giờ là dev, lần đo sau cần holdout mới.
- Khi tài liệu không có cách sửa, cả hai cách đôi khi vẫn tự khuyên khách hoặc quên nói cần nhân viên.

## Ý cần nhớ

1. Không có conflict trong Git không có nghĩa là các phần chạy đúng khi ghép lại.
2. Chốt phạm vi, interface và định nghĩa "xong" trước khi mở nhiều session.
3. Kết quả trái nhau thì giải quyết bằng bằng chứng, test hoặc quyết định của một người có tên.
4. Nhiều agent giúp context gọn hơn, nhưng tốn thêm token và thời gian. Hãy bắt đầu từ một agent.
5. Chốt mức phải đạt trước khi đo, và chấp nhận kết quả khi nó không như mong đợi.
6. Code chấm cũng có thể sai, nên phải đọc lại bằng chứng gốc.

## File trong bài

- `working-agreement.md`, `task-board.md`, `briefs/`, `session-logs/`: cách chia việc và bằng chứng ba session chạy song song.
- `contract.py`, `reader.py`: interface, kiểm tra bằng chứng và các giới hạn. `orders/`, `stock/`, `support/`: ba agent con, mỗi thư mục có `report.md` của session.
- `main_agent.py`, `main-system.v2.md`, `propose-refund.v7.json`: agent chính của bản nhiều agent.
- `conflict-log.md`, `integration-criteria.md`, `integration.py`, `integration-results.json`: gộp và integration test.
- `topology.md`, `comparison-criteria.md`: so sánh topology, dự đoán, điều kiện chọn, cách chấm và kết quả.
- `comparison-cases.json`, `comparison.py`, `comparison-results.json`, `comparison-letters.md`, `comparison-reading.json`: email, code đo, số đo và điểm đọc thư.
- `export_logs.py`: xuất log và che thông tin riêng. Các file `test_*.py` không gọi API.
