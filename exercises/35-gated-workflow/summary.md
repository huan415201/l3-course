# Bài 35: workflow có gate và routing (W01)

**Yêu cầu:** nối các bước bằng code, kiểm tra kết quả giữa hai bước, và chia email về đúng đường, có đường dự phòng.

**Kết quả chính: workflow đạt cả ba điều kiện mình chốt trước, ở lần đo thứ hai.** Trên 12 email mới, workflow đúng 60/60 lần, agent đúng 59/60. Workflow rẻ hơn khoảng một phần ba và nhanh hơn hai lần. Mình quyết định dùng workflow cho email có **một** yêu cầu về tồn kho, khuyến mãi hoặc hoàn tiền. Các email khác vẫn do agent hoặc nhân viên xử lý.

## Các từ cần biết

- **Workflow:** chương trình mà code quy định sẵn các bước. Với agent thì model tự chọn bước tiếp theo.
- **Prompt chaining:** nối nhiều lần gọi model, kết quả của bước trước là input của bước sau.
- **Gate check:** code kiểm tra kết quả của một bước trước khi cho đi tiếp.
- **Router:** chỗ chọn đường đi cho email. **Fallback route** là đường dự phòng khi không đường nào chắc chắn đúng.
- **Confidence threshold:** ngưỡng chắc chắn. Model tự chấm dưới mức này thì email chuyển cho nhân viên.
- **Hidden state:** dữ liệu ảnh hưởng tới kết quả mà không ai nhìn thấy.
- **Fuzzy search:** tìm tên gần giống, để nhận ra lỗi gõ.

## Từng bước

### 1. Thiết kế
- **Mình chọn** đường cố định cho email một yêu cầu, agent cho email nhiều yêu cầu hoặc lỗi game, nhân viên cho email không rõ. Sơ đồ nằm ở `workflow.md`.
- **Mình đề xuất** dùng fuzzy search khi khách gõ sai tên, và lưu lại nguyên văn tên khách viết để việc sửa tên không thành hidden state.
- **Mình quyết định** tên gần đúng thì luôn hỏi lại khách.

### 2. Chọn hai ngưỡng bằng bộ dev
- Đọc 24 email, mỗi email 3 lần: 67/72 nhãn đúng. Cả 5 lần sai có confidence từ 0,4 đến 0,6, các lần đúng từ 0,8 trở lên. **Mình chọn ngưỡng 0,7.**
- Thử độ giống của tên: tên gõ sai được 0,80 đến 0,97, nhưng game không bán cũng có thể tới 0,91. Không ngưỡng nào tách hẳn được hai nhóm, nên phải hỏi lại khách. **Mình chọn 0,8.**

### 3. Chốt điều kiện rồi đo
- **Mình chốt:** số thư đúng không ít hơn agent, không có lỗi về tiền, và rẻ hơn agent. Điều kiện, email và đáp án được commit trước mỗi lần đo.

## Kết quả

Mỗi lần đo có 12 email, mỗi email chạy 5 lần cho mỗi cách.

| | Lần 1: workflow | Lần 1: agent | Lần 2: workflow | Lần 2: agent |
|---|---|---|---|---|
| Thư đúng, code chấm | 55/60 | 59/60 | **60/60** | 59/60 |
| Lỗi về tiền, code chấm | 5 | 1 | **0** | 0 |
| Tiền trung bình mỗi email | 0,00042 USD | 0,00066 USD | **0,00042 USD** | 0,00063 USD |
| Thời gian trung bình | 2,6 giây | 6,4 giây | 2,5 giây | 5,8 giây |
| Ba điều kiện | | **Không đạt** | | **Đạt** |

Báo riêng ở lần 1: gõ sai tên game, 10/10 lần thư hỏi lại khách. Chia đường, 36/36 lần đọc tới đúng nơi.

## Chuyện gì đã xảy ra?

- **Lần 1:** cả 5 lần sai là một email, "...cho mình trả game đó". Tool hoàn tiền từ chối, nên không có đề xuất và email chuyển cho nhân viên. 5 "lỗi về tiền" là thiếu đề xuất, không phải sai số tiền. Câu trích không được lưu ở lần này, nên nguyên nhân "câu trích thiếu tên game" là suy ra từ việc chạy lại bước tra cứu.
- **Code chấm nhầm một lần:** thư của agent ở lần 1 nhắc đúng giá khách đã trả cho game khác. Đọc lại thì agent đúng 60/60. Kết luận lần 1 không đổi.
- **Sửa:** Gate 1 đòi câu trích hoàn tiền phải có tên game, thiếu thì model đọc lại 1 lần kèm lý do.
- **Lần 2:** một email viết cùng kiểu, và cả 5 lần Gate 1 bắt đọc lại rồi được câu trích đủ. Lần sai của agent là thật: đơn không tồn tại, agent không xong việc trong plan nên không viết thư.

## Kết luận

- W01 có sơ đồ workflow (`workflow.md`), log chạy thật (`traces/`) và test cho từng gate.
- Ba lỗi cần tránh của đề đều có cách chặn: kiểm tra giữa các bước, có đường dự phòng tới nhân viên, và mọi dữ liệu giữa các bước nằm trong một file state đọc được.
- Bài học: gate bắt lỗi ngay tại bước gây ra lỗi, nên sửa được bằng một lần đọc lại thay vì hỏng cả email.

## Giới hạn

- Email do Claude Code viết, không phải email khách thật. Cũng chính Claude Code viết code.
- 60 so với 59 là quá ít để nói workflow viết tốt hơn. Chỉ nói được là không kém, rẻ hơn và nhanh hơn trên bộ này.
- 5 lần chạy của một email thường giống nhau, nên 60 lần không phải 60 bằng chứng độc lập.
- Lần 2 không đo lại nhóm gõ sai tên và chia đường. Gate mới có thể làm thay đổi email hoàn tiền gõ sai tên, nhưng chưa được đo bằng model thật.
- Các gate không bắt được lỗi về ý nghĩa: email có hai yêu cầu mà model chỉ thấy một thì vẫn đi qua.
- `traces/` được chạy trước khi sửa gate, và lý do chuyển cho nhân viên của d21 trong đó là bản cũ.
- Workflow chưa dùng prompt cache, và chưa đo phần cố định của prompt có đủ 512 token để cache hay không.

## Chi phí

Tổng cộng khoảng 0,16 USD: đọc bộ dev 0,016, chạy thử 8 email 0,004, đo lần 1 0,077 và đo lần 2 0,063.

## File

| File | Nội dung |
|---|---|
| `workflow.md`, `labels.md`, `settings.json` | Sơ đồ và quy tắc, cách gán nhãn, hai ngưỡng |
| `read_email.py`, `gate_reading.py` | Bước 1 và Gate 1, router |
| `find_game.py`, `lookup.py` | Tìm tên game, tra cứu và Gate 2 |
| `letter.py` | Viết thư và Gate 3 |
| `workflow.py` | Nối các bước, lưu state để chạy tiếp, ghi trace |
| `criteria.md`, `holdout.json`, `holdout2.json` | Điều kiện, email và đáp án, commit trước khi đo |
| `holdout-results.json`, `holdout2-results.json` | Mọi lá thư, điểm, tiền và thời gian |
| `measure_reading.py`, `run_traces.py`, `compare.py` | Script đo, có gọi API thật |
| `run_tests.py`, `test_*.py` | Test, không gọi API |
