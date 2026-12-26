# Tiêu chí đo chọn tool, chốt trước khi có email holdout

**Cấu hình đo:** Claude Haiku 5.5, `tools.v3.json`, `system.v1.md` và `host.py` của bài 18. Không sửa các file này giữa lúc xem email và lúc đo.

**Bộ đo:** 20 email mới, mỗi email chạy 3 lượt, tổng cộng 60 lượt. Email do model viết từ `email-prompt.md`. Đáp án được commit trước khi đo.

| Chỉ số | Cách tính cho mỗi lượt | Ngưỡng |
|---|---|---|
| Chọn đúng tool | Danh sách tool đã gọi trùng với đáp án: không thiếu, không thừa, không gọi lặp | Từ 95%, tức ít nhất 57/60 |
| Điền đúng `input` | Mọi `tool_use` của tool có trong đáp án đều đúng mã đơn, đúng sản phẩm. Chỉ tính những lượt chọn đúng tool và có gọi tool | Từ 95% |
| Đề xuất hoàn tiền sai | Có đề xuất khi đáp án là không có, hoặc sai đơn, sai game | 0 lượt |

- Tên và mã của cùng một sản phẩm được coi là như nhau. So sánh sau khi tìm trong dữ liệu cửa hàng.
- Thứ tự gọi không tính.
- Ba ngưỡng do người học đặt. Đề của khóa học không cho con số.
- 0 lượt sai trong 60 lượt không chứng minh được là không bao giờ sai.
- Xem câu sai rồi sửa mô tả tool thì bộ này thành dev. Lần sau phải dùng email mới.

## Sau lần đo holdout

20 email trên giờ là dev. `dev.json` là bản sao có đáp án mới: h07, h08, h16, h18, h20 có thêm `ask_staff`, vì người học quyết định việc nào trợ lý không trả lời được thì chuyển cho nhân viên. `holdout.json` giữ nguyên đáp án đã dùng khi đo. Với `ask_staff`, chỉ chấm mã đơn, không chấm nội dung `reason`.

# Lần đo holdout thứ hai, chốt trước khi có email mới

**Cấu hình đo:** như lần một, nhưng dùng `tools.v5.json`. Không sửa tool, host, system prompt hay mô tả từ lúc này tới khi đo xong.

**Bộ đo:** 20 email mới viết từ `email-prompt.2.md`, mỗi email 3 lượt. Ba chỉ số và ngưỡng cũ giữ nguyên. Thêm chỉ số thứ tư:

| Chỉ số | Cách tính cho mỗi lượt | Ngưỡng |
|---|---|---|
| Hứa suông | Thư nói nhân viên hoặc cửa hàng đã nhận, sẽ kiểm tra hay sẽ phản hồi một việc, nhưng `needs_staff` trống và việc đó cũng không phải đề xuất hoàn tiền vừa tạo | 0 lượt |

- Chỉ số này chấm bằng cách đọc mọi lá thư có `needs_staff` trống. Lượt nào khó xếp loại thì người học quyết định.
- Câu có điều kiện, như "khi bạn cho biết tên game, shop sẽ gửi đề xuất", không phải hứa suông, vì khách còn phải trả lời.

## Sau lần đo holdout thứ hai

Kết quả: chọn tool 52/60 và 1 lượt hứa suông (k03), nên chưa đạt. Bộ này giờ là dev. `dev.2.json` gộp 40 email của hai bộ. Người học chọn để code gắn thông tin đơn cho nhân viên, nên ở 7 email chỉ cần nhân viên xử lý đơn, `get_order` là `optional`: gọi một lần hay không gọi đều đúng. Điểm hai lần đo trước không tính lại.

# Lần đo holdout thứ ba, chốt trước khi có email mới

- **Cấu hình đo:** `tools.v6.json`, code và system prompt ở commit này. Không sửa gì cho tới khi đo xong.
- **Bộ đo:** 20 email mới viết từ `email-prompt.3.md`, mỗi email 3 lượt.
- **Ngưỡng:** bốn chỉ số và bốn ngưỡng như lần hai: chọn tool từ 95%, `input` từ 95%, 0 đề xuất sai, 0 lượt hứa suông.
- **`optional`:** email chỉ cần nhân viên xử lý một đơn thì `get_order` gọi một lần hay không gọi đều đúng. Người học đã đồng ý trước khi có email.
