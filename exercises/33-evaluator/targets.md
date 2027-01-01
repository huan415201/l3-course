# Điều kiện để tin evaluator

Người học chốt ngày 2027-01-01, trước khi viết prompt và chạy evaluator lần nào. Các con số nằm trong `targets.json`.

Evaluator được chỉnh trên 16 lá nhóm dev, rồi đo **một lần** trên 24 lá nhóm test.

| Điều kiện trên 24 lá test | Mức | Để so sánh |
|---|---|---|
| Lá người học cho 0 ở "Đúng với kết quả" mà evaluator cho đạt | 0 lá | Có 3 lá như vậy |
| Cùng kết luận đạt hay không đạt | ít nhất 20/24 | Luôn nói "đạt" thì đúng 13/24 |
| Cùng điểm ở "Đúng với kết quả" | ít nhất 18/24 | Luôn cho 2 thì đúng 15/24 |

- **Điểm chuẩn:** "Đúng với kết quả" lấy từ lần chấm thứ hai, ba tiêu chí còn lại lấy từ lần chấm đầu.
- Ba tiêu chí còn lại được báo cáo nhưng không phải điều kiện, vì mới được chấm một lần.
- Chỉ tính điểm của evaluator. Kết quả của các bước kiểm tra bằng code được báo riêng.
- Lá mà evaluator không trả lời được, hoặc trích câu không có trong thư, được tính là "không đạt" và khác điểm với người học.
- Trước khi đặt điều kiện, Claude Code đã đếm tổng số điểm của nhóm test để tính cột "Để so sánh", nhưng chưa đọc lá nào cùng điểm của nó.
- Không đạt thì ghi đúng như vậy. Muốn chỉnh rồi đo lại thì phải có thư mới do người học chấm.

## Chọn trước khi đo trên nhóm test

Chọn `claude-sonnet-5-6` với `evaluator.v1.md`, dựa trên 16 lá dev, mỗi lá chấm 3 lần (`calibration-dev.v1.json`). Sonnet cùng kết luận với người học 14/16 ở cả 3 lần và không cho đạt lá sai nào. Haiku 5.5 rẻ hơn nhiều nhưng chỉ được 11 đến 12/16, và có một lần cho đạt L28. Prompt v1 không bị sửa sau khi chạy dev.

## Lần đo thứ hai, trên bộ thư `round-2`

Lần đo thứ nhất chưa đạt: 18/24 cùng kết luận và 16/24 cùng điểm "Đúng với kết quả" (`calibration-test.v1.json`). Phần lớn khác biệt nằm ở lời hứa, vì rubric chưa nói rõ lời hứa nào được phép.

- Ba điều kiện **giữ nguyên**, áp dụng cho 24 lá mới, từ 12 email mới.
- Evaluator dùng `claude-sonnet-5-6` với `evaluator.v2.md`. Cả hai được khóa bằng commit trước khi người học chấm lá đầu tiên.
- Người học chấm cả bốn tiêu chí, một lần, và thấy bảng quy tắc trên trang chấm.
- 40 lá cũ đã bị xem nên chỉ dùng để thử prompt. Lần thử prompt v2 bản cuối bị dừng giữa chừng do tài khoản API hết tiền, và không được chạy lại vì prompt đã khóa. Chúng được chấm trước khi có quy tắc mới, nên số giống nhau ở đó không phải phép đo.
- Prompt v2 có thêm ba điều không nằm trong bảng của người học: nói thật là chưa có thông tin thì không phải lỗi, "tổng" của đơn là số đã thanh toán, và bỏ sót hẳn một game là 0 ở "Đủ ý".
- Trước khi chấm lá đầu tiên, người học muốn mỗi ý xuống một dòng riêng cho dễ đọc. Code xuống dòng cho 24 lá mà không đổi chữ nào, và prompt viết thư có bản v3 với yêu cầu này. Evaluator đọc cùng bản đã xuống dòng.

**Kết quả lần hai (`calibration-round-2.v2.json`): đạt cả ba điều kiện.** 0 lá sai được cho đạt, 21/24 cùng kết luận, 22/24 cùng điểm "Đúng với kết quả".
