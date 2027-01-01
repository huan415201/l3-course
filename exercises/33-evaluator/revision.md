# Quy định của vòng sửa thư

Người học chốt ngày 2027-01-01, trước khi viết code của vòng sửa. Các con số nằm trong `revision.json`.

## Khi nào gọi evaluator

`checks.py` chạy cho mọi lá thư vì không tốn tiền. Evaluator chỉ được gọi khi có ít nhất một điều sau:

- email có việc hoàn tiền;
- có việc cần nhân viên xử lý;
- có việc chưa kiểm tra được;
- `checks.py` tìm thấy lỗi.

Thư còn lại đi thẳng tới nhân viên duyệt, kèm ghi chú là chưa được evaluator chấm.

Quy tắc này được tìm ra từ 38 lá không bị cố ý làm hỏng trong hai bộ thư đã chấm. Nó chọn 25 lá và có đủ 7 lá người học đánh trượt. Vì tìm ra sau khi xem điểm nên con số này đẹp hơn thực tế.

## Vòng sửa

| Quy định | Giá trị |
|---|---|
| Số lần chấm tối đa | 3, gồm bản đầu và 2 bản viết lại |
| Dừng sớm | Thư đạt, hoặc bản mới không tốt hơn bản tốt nhất |
| Bản được chọn | Bản tốt nhất, không phải bản cuối |
| So hai bản | Bản đạt trước, rồi tới điểm "Đúng với kết quả", rồi tới tổng điểm |
| Budget riêng | 0,04 USD và 30 giây, tách khỏi budget viết thư của bài 32 |
| Không đủ cho vòng kế tiếp, hoặc evaluator hỏng | Dừng, giữ bản tốt nhất đang có |
| Hết vòng mà chưa đạt | Chuyển cho nhân viên, kèm các chỗ còn sai |

Nhân viên duyệt mọi lá thư, kể cả lá đã đạt. Evaluator không có quyền gửi thư.

Code thêm một con số ngoài bảng: trước mỗi vòng phải còn ít nhất 0,013 USD và 10 giây, là ước lượng cho một lần viết lại và một lần chấm.
