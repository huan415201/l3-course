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

## Kết quả, ngày 2026-12-30

120 lần chạy, code ở commit `80ecd0d`, tổng cộng 0,26 USD. Số liệu ở `comparison-results.json`, điểm đọc mù ở `comparison-reading.json`.

- **Email một việc:** một agent đạt 28/30 (đọc thư: 27/30), supervisor 26/30 (đọc thư: 26/30).
- **Email ba việc:** một agent đạt 20/30 (đọc thư: 19/30), supervisor 19/30 (đọc thư: 18/30).
- **Lỗi liên quan tới tiền theo code:** một agent 5, supervisor 11. Tất cả đều là lần không có thư. Mọi đề xuất trong database đều đúng, và không lá thư nào nói sai về tiền.
- **Không có thư:** một agent 5 lần, supervisor 11 lần, vì hết 20 giây hoặc hết 0,005 USD. Nhân viên được báo ở cả 16 lần.
- **Token:** supervisor tốn 1,27 lần với email một việc. Với ba email ba việc mà mọi lần chạy đều có thư (3a, 3b, 3e), supervisor tốn 1,54 lần token, 1,93 lần tiền và 1,41 lần thời gian.
- **Context cuối của agent chính:** supervisor ngắn hơn 20% với email một việc, và 34% với ba email ba việc ở trên.

**Kết luận theo điều kiện đã chốt:** cả ba điều kiện đều không đạt, theo cả hai cách chấm. Ứng dụng dùng một agent.

**Chỗ hai cách chấm khác nhau:** thư 45 và 68 có chữ "nhân viên" ở phần hoàn tiền nhưng không nói cần nhân viên cho lỗi game. Thư 106 khuyên thử chế độ cửa sổ, là cách không có trong tài liệu. Code chấm đạt cả ba, người đọc chấm không đạt.

**Giới hạn:**

- Chênh lệch chất lượng chỉ là 1 hoặc 2 lá thư mỗi nhóm, nên chưa chứng minh được một agent viết tốt hơn. Số đo chỉ cho thấy supervisor không có mức tăng 10 điểm.
- Email 3d hỏng ở cả 10 lần, nên không giúp phân biệt hai cách. Kết quả phụ thuộc vào giới hạn 20 giây.
- 12 email, một model, dữ liệu của shop học tập. Bộ email này đã được xem câu sai, nên từ giờ là dev.
- Nhãn `system_prompt` của supervisor trong file kết quả ghi nhầm `system.v1`, do lỗi trong `versions.py` nay đã sửa. Lần chạy thật dùng `main-system.v2`.

**Quyết định về email hết giờ:** giữ giới hạn 20 giây. Email có quá nhiều việc thì nhân viên xử lý. Người quyết định: người học, ngày 2026-12-30.
