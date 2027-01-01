# Bài 34: orchestrator có hơn một agent không? (gate của G6)

**Yêu cầu:** orchestrator phải tốt hơn cách đơn giản hơn trên bộ email đánh giá, trong cùng budget.

**Kết quả chính: gate chưa đạt.** Orchestrator làm đúng nhiều việc hơn một agent 4,3 điểm phần trăm, trong khi mức mình chốt trước là 10 điểm. **Ứng dụng tiếp tục dùng một agent.** Mình quyết định dừng đo ở đây, không sửa rồi đo lại.

## Các từ cần biết

- **Baseline:** cách đơn giản hơn để so. Ở đây là một agent của bài 30.
- **Điểm phần trăm:** hiệu của hai tỷ lệ. Từ 85,4% lên 89,7% là tăng 4,3 điểm phần trăm.
- **Holdout:** bộ email chưa ai dùng để sửa hệ thống. Xem câu sai rồi sửa theo thì nó thành bộ dev.
- **Blind reading:** đọc thư mà không biết cách nào viết.
- **Completion gate:** bước code kiểm tra mọi việc đã xong chưa, trước khi cho agent kết thúc.

## Từng bước

### 1. Chốt điều kiện trước khi đo
- **Mình chốt** điều kiện chính là làm đủ việc: hơn ít nhất 10 điểm. Hai điều kiện đi kèm: không sai về tiền nhiều hơn, và nằm trong 20 giây, 0,005 USD.
- **Mình chọn** dùng orchestrator từ 2 yêu cầu, và đo cả ba cách: một agent (A), orchestrator (B), orchestrator có vòng sửa thư (C). Gate chỉ xét B so với A.
- **Mình duyệt** 12 email mới và 37 đáp án. Điều kiện, email, đáp án và code chấm được commit trước khi đo (`d929f2e`).

### 2. Đo
- Mỗi email chạy 5 lần cho mỗi cách, A và B xen kẽ. Mỗi cách có 60 lần chạy và 185 việc.
- Chỉ đo một lần. Script từ chối đo lại khi đã có `results.json`.

### 3. Đọc mù để kiểm tra code chấm
- Claude Code đọc 47 lá thư của A và B theo `criteria.md`, rồi đọc thêm mọi việc của nhân viên, vì thấy code chấm đúng nhầm ở hai lá.
- Code chấm sai 20 việc: 16 việc đúng bị chấm là chưa làm, 4 việc chưa làm bị chấm là đúng. Ví dụ, code không hiểu "còn 5 bản Elden Ring" vì con số đứng trước tên game.
- Điểm đọc được commit trước khi xem kết quả tổng. Code chấm không bị sửa.

## Kết quả

| | Một agent (A) | Orchestrator (B) | B so với A |
|---|---|---|---|
| Việc đúng, code chấm | 150/185 (81,1%) | 162/185 (87,6%) | +6,5 điểm |
| Việc đúng, người đọc chấm | 158/185 (85,4%) | 166/185 (89,7%) | **+4,3 điểm** |
| Thư sai về tiền | 0 | 0 | bằng nhau |
| Lần chạy không có thư | 6 | 2 | ít hơn |
| Tiền trung bình mỗi email | 0,0017 USD | 0,0027 USD | khoảng 1,6 lần |
| Thời gian trung bình | 10,5 giây | 10,1 giây | gần bằng nhau |

| Điều kiện | Kết quả |
|---|---|
| Hơn ít nhất 10 điểm | **Không đạt** |
| Sai về tiền không nhiều hơn | Đạt |
| Mọi email trong 20 giây và 0,005 USD | Đạt (cao nhất 19,0 giây và 0,0049 USD) |

Hai cách chấm dẫn tới cùng một kết luận.

Theo số yêu cầu, người đọc chấm (chỉ để tham khảo, mỗi nhóm có 4 email):

| Nhóm | Một agent | Orchestrator |
|---|---|---|
| 2 yêu cầu | 39/40 | 26/40 |
| 3 yêu cầu | 55/60 | 60/60 |
| 4 đến 5 yêu cầu | 64/85 | 80/85 |

Nhìn bảng này thì dễ muốn đổi sang "từ 3 yêu cầu" rồi nói là thắng. Làm vậy là chọn điều kiện theo kết quả, nên không được.

## Chuyện gì đã xảy ra?

### Orchestrator sai 19 việc
1. **2b, 5 việc:** khách viết "cho mình trả game này". Câu được trích không có tên game nên tool từ chối tạo đề xuất, ở cả 5 lần.
2. **2d, 5 việc:** bước lập danh sách xếp câu hỏi về save của Stardew Valley vào "việc khác", nên không worker nào tra tài liệu, ở cả 5 lần.
3. **2c, 4 việc:** trong 2 lần chạy, worker không trả lời mục nào, nên không có thư. Email này cần 4 lần tra cho 2 game.
4. **4b, 3 việc:** hết phần tiền của worker nên không tra được giá.
5. **5a, 2 việc:** khách hỏi có giảm thêm khi mua nhiều không, và thư hỏi lại tên game thay vì nói nhân viên sẽ xem.

Hai lỗi đầu lặp lại ở cả 5 lần, nên chạy thêm cũng không hết.

### Một agent sai 27 việc
- **4a, 20 việc:** khách trả **cả đơn** và không kể tên game. Cả 5 lần, agent đã tạo đúng đề xuất 60 USD, nhưng completion gate không công nhận việc đó là xong và giữ lại thư. Hàm `is_done` trong `23-agent-state/planning.py` đòi plan phải có tên game, còn với "cả đơn" thì plan có thể không có tên nào. Plan của các lần chạy này không được lưu, nên phần "plan không có tên game" là suy ra từ code.
- **3a, 4 việc:** một lần không có thư, và một lần tra tài liệu mà không thấy mục về tay cầm.
- **Còn lại 3 việc:** một lần không tra tài liệu cho 2d, và hai lần thư không nói nhân viên sẽ xem (3d, 4c).

Điều này quan trọng khi đọc kết quả: 20 trong 27 việc sai của một agent đến từ **một lỗi trong code**, không phải vì một agent không làm nổi email nhiều việc. Nếu sửa lỗi đó thì một agent có thể ngang hoặc hơn orchestrator trên bộ email này. Điều đó chưa được đo.

### Vòng sửa thư (C)
- Evaluator được gọi ở 45 trên 60 lá, và 14 lá được viết lại. 43 lá kết thúc ở trạng thái đạt.
- Lợi ích rõ nhất: hai lá 5a hỏi lại tên game thay vì nói nhân viên sẽ xem, và cả hai được sửa đúng.
- Theo code, C đúng 160/185, thấp hơn B 2 việc. Đó là code chấm oan: câu "chưa kiểm tra được" mới thêm bị tính lẫn vào game đứng trước. Khi so hai bản thư thì giá và số bản không đổi. Thư của C không được đọc mù đầy đủ.
- Chi phí thêm trung bình 0,013 USD mỗi email, gần 5 lần tiền viết thư.
- Evaluator không cứu được 2d, vì nó chỉ so thư với kết quả của worker. Việc bị xếp sai loại từ đầu thì nó không biết.

## Kết luận

- **G6:** 6 mục checklist đã có bằng chứng ở các PR trước. Gate có hai phần. Failure injection cho fallback đúng: đạt (bài 32). Orchestrator hơn cách đơn giản hơn: **chưa đạt**.
- Giữ một agent cho mọi email. Orchestrator ở lại trong repo để học và so sánh.
- **Mình quyết định dừng đo**, ngày 2027-01-01, vì tốn tiền và chưa chắc đạt. Muốn hơn 10 điểm so với 85,4% thì orchestrator phải đúng ít nhất 95,4%.
- Bài học: kiến trúc phức tạp hơn phải chứng minh bằng số đo. "Có vẻ tốt hơn" chưa đủ để trả thêm 1,6 lần tiền và giữ thêm nhiều code.

## Giới hạn

- 12 email do Claude Code viết, không phải email khách thật. Kết quả chỉ nói về bộ email này.
- 5 lần chạy của cùng một email thường giống nhau, nên 185 việc không phải 185 bằng chứng độc lập. Một email hỏng cả 5 lần có thể đổi kết quả vài điểm.
- Người đọc mù là Claude Code, không phải người học. Cách trình bày của hai loại thư khác nhau, nên có thể đoán được cách nào viết.
- 30 việc code chấm đúng chỉ được đọc theo mẫu ngẫu nhiên, nên có thể còn việc bị chấm đúng nhầm.
- 12 email này đã thành bộ dev. Lần đo sau phải dùng email mới.

## Nếu làm tiếp

1. Sửa `is_done` để công nhận đề xuất trả cả đơn. Đây là lỗi của bản **đang dùng**, nên đáng sửa dù không đo lại. **Đã sửa** trong PR sau bài này, kèm test bằng model giả. Các số đo ở trên là của bản trước khi sửa.
2. Orchestrator: tìm tên game ở câu trước khi khách viết "game này", xếp đúng câu hỏi về save vào sửa lỗi, xử lý worker không trả lời, chia lại phần tiền, và không hỏi lại tên game khi khách hỏi chính sách chung.
3. Code chấm: hiểu số đứng trước tên game, và tách riêng từng đoạn nói về một việc.
4. Đo lại một lần bằng email mới, sau khi sửa cả hai cách.

## Chi phí

Lần đo tốn 1,04 USD: A 0,10, B 0,16, và vòng sửa của C 0,78. Chạy thử một email trước đó tốn khoảng 0,02 USD.

## File

| File | Nội dung |
|---|---|
| `criteria.md` | Điều kiện, cách đo và cách chấm, commit trước khi đo |
| `cases.json` | 12 email giả và đáp án |
| `score.py`, `compare.py` | Code chấm và code chạy. Có gọi API thật |
| `results.json` | Mọi lá thư, điểm của code, tiền và thời gian |
| `reading.py`, `reading.md`, `reading.json` | Chọn thư để đọc mù, danh sách đã đọc, và những chỗ người đọc chấm khác code |
| `report.py` | In lại kết quả theo cả hai cách chấm, không gọi API |
| `test_cases.py`, `test_score.py` | Test, không gọi API |
