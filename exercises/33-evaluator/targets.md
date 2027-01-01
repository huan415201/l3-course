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
