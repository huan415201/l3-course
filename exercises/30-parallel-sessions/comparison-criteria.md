# So sánh supervisor với một agent: điều kiện chọn

Người học chốt ngày 2026-12-30, trước khi đo.

## Giữ supervisor khi đạt cả ba điều kiện

1. **Email ba việc:** tỷ lệ thư đạt mọi tiêu chí cao hơn một agent ít nhất 10 điểm phần trăm.
2. **Email một việc:** tỷ lệ thư đạt không thấp hơn một agent.
3. **Lỗi liên quan tới tiền:** không nhiều hơn một agent.

Thiếu một điều kiện thì ứng dụng dùng một agent. Nếu một agent đã đạt trên 90% ở email ba việc thì supervisor không thể hơn 10 điểm, và kết luận vẫn là dùng một agent.

Con số 10 là mức Claude Code đề nghị và người học chọn, không phải chuẩn có sẵn.

## Còn phải chốt trước khi đo

- Số lần chạy mỗi email.
- Code chấm: sửa cách hiểu chữ "chưa" trong `refund_words`.
- Hai bản dùng cùng model, cache và giới hạn.

## Bộ email

12 email mới trong `comparison-cases.json`, 6 email một việc và 6 email ba việc. Người học duyệt email và đáp án ngày 2026-12-30, trước khi đo. `test_comparison_cases.py` đối chiếu đáp án với dữ liệu của shop.

- Ba tình huống khó do người học chọn: đơn không được trả, hỏi nhiều game cùng lúc, tài liệu không có cách sửa.
- "Không được trả" là đơn đã hoàn một lần. Hệ thống không lưu ngày mua nên không thử được đơn quá hạn.
- Tài liệu không có cách sửa thì thư phải nói cần nhân viên, không tự nghĩ ra cách.
