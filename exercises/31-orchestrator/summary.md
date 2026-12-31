# Bài 31, phần 1: routing hay orchestrator (O01)

**Yêu cầu:** chọn giữa routing và orchestrator-workers, viết ra lý do, rồi cho thấy orchestrator chạy từng bước thế nào.

**Tình huống:** một email có thể có một việc hoặc nhiều việc độc lập. Ở bài 30, có một email làm một agent hết 20 giây ở cả 5 lần chạy.

**Kết quả chính:** email một việc đi tới một agent, email nhiều việc đi qua orchestrator. Cả bốn email chạy thử đều có thư. Mỗi email mới chạy một lần, nên **chưa kết luận được orchestrator tốt hơn một agent**.

## Các từ cần biết

- **Routing:** gán nhãn cho yêu cầu, rồi code chuyển nó tới đường xử lý ứng với nhãn. Chỉ gán nhãn thôi thì mới là phân loại.
- **Orchestrator:** phần viết danh sách việc cụ thể, giao cho worker rồi gộp kết quả.
- **Worker:** bên nhận việc, làm trong context riêng và trả về kết quả ngắn. Ở đây là ba agent con chỉ đọc của bài 30.
- **Synthesis:** bước gộp các kết quả thành một lá thư.

## Từng bước

### 1. Chọn kiến trúc
- **Mình chọn** giữ nguyên bài toán email khách, và chỉ thử orchestrator ở email nhiều việc.
- Lúc đầu **mình nghĩ** chọn nhãn thì không tra giá được. Thật ra vẫn được, vì agent ở phía sau tự đọc email. Điểm yếu là code không có danh sách để biết việc nào bị sót.
- Lúc đầu **mình viết** email một việc thì "không thể bị sót". Sửa lại thành nguy cơ thấp, vì agent vẫn có thể sai.
- **Mình đề nghị** bỏ orchestrator nếu nó không nhanh hơn. Sau khi được góp ý, mình đồng ý lấy tỷ lệ thư đạt làm điều kiện chính, còn thời gian và tiền là giới hạn không được vượt.
- Bản lý do nằm ở `architecture.md`, được commit trước khi có code.

### 2. Cách orchestrator chạy
1. Model đọc email và viết danh sách việc. Mỗi việc có loại, đối tượng và câu trích.
2. Code đếm số yêu cầu rồi chọn đường. Hỏi giá và tồn kho của cùng một game chỉ tính là một yêu cầu.
3. Code giao việc cho các worker chạy song song.
4. Code so kết quả với danh sách. Việc nào không có kết quả thì thành `failed`, không biến mất.
5. Code tạo đề xuất hoàn tiền sau khi worker đã tra đơn. Tool vẫn kiểm tra số tiền và câu trích.
6. Model viết thư một lần từ các kết quả.

Việc phụ thuộc nhau, như "nếu đang giảm giá thì trả giúp mình", thì chuyển cho một agent, vì phải biết kết quả trước rồi mới được quyết định.

### 3. Lỗi tìm được khi viết test
- Ba worker cùng mở database lần đầu và cùng thêm một cột, nên hai worker sau bị lỗi. Đã sửa bằng cách thêm cột một lần trước khi giao việc.

## Kết quả chạy thử

| Email | Đường xử lý | Thời gian | Tiền |
|---|---|---|---|
| Một yêu cầu | một agent | 8,56 giây | 0,00121 USD |
| Ba yêu cầu | orchestrator | 14,26 giây | 0,00332 USD |
| Năm yêu cầu, email từng hết giờ ở bài 30 | orchestrator | 17,47 giây | 0,00438 USD |
| Hai việc phụ thuộc nhau | một agent | 10,26 giây | 0,00137 USD |

Email, danh sách việc và thư nằm ở `coordinator-traces.md`. Từng bước nằm trong `traces/`.

## Giới hạn

- Mỗi email chạy một lần, và cả bốn email đều đã dùng ở các bài trước. So sánh công bằng với một agent sẽ làm ở bài 34, trên email mới.
- Email năm yêu cầu dùng 17,47 trong 20 giây và 0,00438 trong 0,005 USD, nên gần chạm cả hai giới hạn. Lần chạy khác có thể hết giờ.
- Thư của email năm yêu cầu đúng, nhưng lời nhắn cho nhân viên sai: model nhầm các game khách hỏi giá là game khách muốn trả. Chưa sửa.
- Danh sách do model viết có thể thiếu việc, và code không phát hiện được điều đó.
- Mốc "từ 2 yêu cầu thì là nhiều việc" (`MANY_FROM`) là số tạm.
- Email một việc phải trả thêm một lần gọi model để lập danh sách. Danh sách này được dùng luôn làm plan nên không lập plan lần hai.
- Đường orchestrator chưa có checkpoint, memory về khách, prompt cache và trace trên LangSmith.
- Gọi lại khi API lỗi, giới hạn chung và cách xử lý khi worker hỏng hẳn thuộc bài 32. Kiểm tra thư có nêu tên việc hỏng thuộc phần 2 của bài 31.

## Ý cần nhớ

- Nhãn cho biết email có **loại** việc nào. Danh sách của orchestrator cho biết **từng việc** phải làm.
- Có danh sách thì code mới so được để biết việc nào thiếu.
- Chạy song song không phải là lý do để chọn orchestrator, vì routing nhiều nhãn cũng chạy song song được.
- Việc nào phải chờ kết quả của việc khác thì không được giao cùng lúc.

## File

- `architecture.md`: lý do chọn kiến trúc.
- `orchestrator.py`: routing, giao việc và gộp kết quả. `list-tasks.v1.md`, `write-letter.v1.md`: hai prompt.
- `test_orchestrator.py`: 14 test bằng model giả. Chạy: `py -B -X utf8 test_orchestrator.py`.
- `run_traces.py`: chạy với Claude thật, khoảng 0,01 USD. Ghi ra `traces/` và `coordinator-traces.md`.
