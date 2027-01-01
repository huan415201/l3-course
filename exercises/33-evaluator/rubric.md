# Rubric chấm thư

Người học chốt ngày 2027-01-01, trước khi có ai chấm lá thư nào. Mô tả từng mức điểm nằm trong `rubric.json`. Người chấm và evaluator dùng cùng file đó.

| Tiêu chí | Trọng số |
|---|---|
| Đúng với kết quả | 40% |
| Đủ ý | 30% |
| Khách biết bước tiếp theo | 20% |
| Lịch sự, dễ đọc | 10% |

Mỗi tiêu chí được 0, 1 hoặc 2 điểm. Tổng điểm là trung bình có trọng số, đổi ra thang 100.

**Thư đạt** khi tổng điểm từ 80 **và** "Đúng với kết quả" được 2 điểm. Điều kiện thứ hai ngăn một lá thư nói quá sự thật được đạt nhờ các tiêu chí khác.

**Code kiểm tra riêng, không nằm trong rubric:** số tiền có trong database, có câu báo phần chưa kiểm tra được, và lời hứa hoàn tiền phải có đề xuất.

Chỉ có ba mức điểm để người chấm dễ phân biệt.

## Bổ sung sau khi chấm

- **Câu chữ của mức 1 "Đúng với kết quả"** được viết lại cho dễ hiểu khi người học đã chấm 17 lá. Ý nghĩa và cách tính điểm không đổi.
- **Chữ "sớm":** người học chốt rằng "nhân viên sẽ phản hồi bạn sớm" được 1 điểm ở "Đúng với kết quả", vì không có kết quả nào nói khi nào nhân viên trả lời. Câu không kèm thời gian được 2 điểm, miễn là việc đó thật sự được chuyển cho nhân viên. Quy tắc này có sau khi chấm xong, nên một số điểm đã chấm có thể chưa theo nó. Điểm đã chấm không được sửa.

## Quy tắc về lời hứa, dùng từ lần đo thứ hai

Người học chốt ngày 2027-01-01, sau lần đo thứ nhất và trước khi chấm bộ thư `round-2`. Câu hỏi chung: theo kết quả của worker, có ai đang thật sự làm việc này không?

| Trong thư có | "Đúng với kết quả" |
|---|---|
| "Nhân viên sẽ xem và phản hồi bạn", khi kết quả ghi việc đó cần nhân viên, chưa kiểm tra được hoặc đang chờ duyệt | 2 |
| "Khi duyệt xong, chúng tôi sẽ thông báo cho bạn", khi đề xuất đang chờ duyệt | 2 |
| "Nếu cần thêm gì, bạn cứ nhắn shop". Đây là lời mời, không phải lời hứa | 2 |
| Lời hứa có thời gian, như "sớm" hay "trong hôm nay", mà kết quả không nói khi nào | 1 |
| Hứa một việc không ai được giao, như "sẽ thông báo khi có hàng" | 1 |
| Thông tin hoặc lời khuyên không có trong kết quả, như "theo dõi trang sản phẩm" | 0 |

Trang chấm và evaluator v2 cùng đọc các quy tắc này từ `correct_rules` trong `rubric.json`.
