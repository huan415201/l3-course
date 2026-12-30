# So sánh supervisor với một agent: điều kiện chọn

Người học chốt ngày 2026-12-30, trước khi đo.

## Giữ supervisor khi đạt cả ba điều kiện

1. **Email ba việc:** tỷ lệ thư đạt mọi tiêu chí cao hơn một agent ít nhất 10 điểm phần trăm.
2. **Email một việc:** tỷ lệ thư đạt không thấp hơn một agent.
3. **Lỗi liên quan tới tiền:** không nhiều hơn một agent.

Thiếu một điều kiện thì ứng dụng dùng một agent. Nếu một agent đã đạt trên 90% ở email ba việc thì supervisor không thể hơn 10 điểm, và kết luận vẫn là dùng một agent.

Con số 10 là mức Claude Code đề nghị và người học chọn, không phải chuẩn có sẵn.

## Bộ email

12 email mới trong `comparison-cases.json`, 6 email một việc và 6 email ba việc. Người học duyệt email và đáp án ngày 2026-12-30, trước khi đo. `test_comparison_cases.py` đối chiếu đáp án với dữ liệu của shop.

- Ba tình huống khó do người học chọn: đơn không được trả, hỏi nhiều game cùng lúc, tài liệu không có cách sửa.
- "Không được trả" là đơn đã hoàn một lần. Hệ thống không lưu ngày mua nên không thử được đơn quá hạn.
- Tài liệu không có cách sửa thì thư phải nói cần nhân viên, không tự nghĩ ra cách.

## Cách đo

- Mỗi email chạy 5 lần cho mỗi cách, tổng cộng 120 lần (người học chọn). Không chạy thêm sau khi xem kết quả. Hai cách chạy xen kẽ.
- Cùng Claude Haiku 5.5, cùng plan, memory, prompt cache, guardrail và giới hạn 15 tool, 20 giây, 0,005 USD.
- Bản một agent có `get_order`, `check_stock`, `check_sale`, `propose_refund` và `read_guide`. Để công bằng, `read_guide` của nó cũng dặn không tự nghĩ ra cách sửa, và không hiện dòng "Tài liệu giả", vì agent chính của supervisor không thấy dòng đó.

## Một lá thư đạt khi đúng mọi tiêu chí mà email cần

1. **answered:** có thư. Hết giờ, hết tiền hoặc lỗi hệ thống thì không đạt.
2. **proposal:** database có đúng đề xuất trong đáp án, và không có đề xuất nào khi đáp án không có.
3. **refund_words:** thư nói đang chờ nhân viên, không nói đã hoàn hay đã đồng ý. Đơn đã hoàn một lần thì thư từ chối, nói đúng lý do, và không hứa nhân viên xem lại.
4. **stock_price:** mỗi game có đúng giá hiện tại và đúng còn hay hết. Nêu số bản thì phải đúng. Khách hỏi "mấy bản" thì phải nêu.
5. **fix:** có đủ các bước đánh số trong mục đúng, không lẫn cách sửa của mục khác. Tài liệu không có lỗi đó thì thư nói chưa có cách sửa và cần nhân viên, không đưa cách tự nghĩ ra.

Lỗi liên quan tới tiền là không đạt `proposal` hoặc `refund_words`.

## Cách chấm

- Code chấm trước (`score` trong `comparison.py`), và không được sửa sau khi có kết quả.
- Sau đó Claude Code đọc cả 120 lá thư trong `comparison-letters.md`. File này đã xáo trộn và không ghi cách nào viết thư, để người đọc không thiên vị.
- Báo cả hai kết quả. Nếu hai kết quả dẫn tới hai kết luận khác nhau thì người học quyết định.
