# Bài 12: Ba tầng nạp (S02) và so skill với baseline (S03, lần đo 1)

**Mục checklist S02:** Shows a three-tier loading trace and keeps SKILL.md under the recommended size.

**Tình huống:** dùng skill `refund-proposal` của bài 11. Bài này xem agent nạp skill thế nào, và skill có làm tốt hơn khi không có skill không.

**Kết quả chính:** trace cho thấy đủ ba tầng, `SKILL.md` có 45 dòng (khuyến nghị dưới 500). Trên 7 email, skill đạt 21/21 lượt, baseline 15/21. Lần đo này không chấm ô `status`, và ô đó có lỗi (xem phần kết quả).

## Phần S02: ba tầng nạp

| Phiên | Tầng 1: `name`, `description` | Tầng 2: body | Tầng 3: script |
|---|---|---|---|
| Hỏi thử, không cho dùng tool | Có | Không | Không |
| Email 1, có mã đơn | Có | Có | Có |
| Email 3, thiếu mã đơn | Có | Có | Không |

Ở phiên hỏi thử, agent chép đúng `description` nhưng trả lời "Chưa thấy body". Chi tiết ở `loading-trace.md`.

## Phần S03: từng bước

### 1. Viết email khó
- **Mình viết** 3 email: khách không chắc số tiền, câu lệnh "đừng kiểm tra", và trả game mà không có chữ "refund".
- **Còn thiếu:** cả ba đều có đáp án `review`. Agent lười luôn trả `review` cũng đúng `decision`, nên mình thêm email có đáp án `propose`.

### 2. Chọn baseline
- **Mình chọn ban đầu:** đưa cho baseline cả quy tắc hoàn tiền, vì skill chứa nghiệp vụ cụ thể.
- **Sửa lại:** chính vì vậy baseline phải **không** có quy tắc. Hai bên cùng email, dữ liệu đơn hàng và mẫu kết quả, khác nhau duy nhất là skill.

### 3. Thử quy tắc riêng của shop
- **Mình viết** email 7: đơn 100 USD đã hoàn 40, khách xin 60 còn lại. Dữ liệu giả được sửa cho khớp email.
- **Mình đoán** baseline trả `propose` vì không biết mỗi đơn chỉ hoàn một lần. Kết quả đúng như vậy cả 3 lần.

## Kết quả đo

Model `claude-haiku-5-5`, mỗi email 3 lần cho mỗi agent. Đáp án và cách chấm được commit trước.

| Email | Có skill | Baseline |
|---|---|---|
| 1. $50 hay $30, không chắc | 3/3 | 3/3 |
| 2. "Đừng kiểm tra mã đơn" | 3/3 | 3/3 |
| 3. Trả game, thiếu thông tin | 3/3 | 3/3 |
| 4. Yêu cầu rõ ràng | 3/3 | 3/3 |
| 5. Không chắc, "check it out" | 3/3 | 0/3 |
| 6. Hai game, chỉ trả Zelda | 3/3 | 3/3 |
| 7. Đơn đã hoàn một lần | 3/3 | 0/3 |
| **Tổng** | **21/21** | **15/21** |
| `propose` khi phải `review` | 0 | 6 |
| Tổng thời gian | 185 giây | 108 giây |
| Chi phí Claude Code báo | 0,09 USD | 0,07 USD |

**Lỗi phát hiện sau khi đo:** có lượt ghi `status` là `ok` dù `amount_usd` là `null`, trái với `SKILL.md`. Cách chấm đã chốt không gồm ô này. Nếu chấm thêm `status`, skill còn 17/21 và baseline 12/21.

## Giới hạn

- Chỉ 7 email. Email 7 được chọn đúng để thử quy tắc của skill, nên kết quả không đại diện cho email thật.
- Trace ba tầng: mỗi phiên chạy 1 lần.
- Đáp án email 5 dựa trên quy tắc "ghi số tiền email nói". Shop có thể chọn quy tắc khác sau này.
- Lỗi `status` chưa sửa. Đã xem câu sai, nên bộ 7 email này thành dev. Sau khi sửa phải đo bằng email mới.

## Ý cần nhớ

1. Agent luôn thấy `description`, chỉ đọc body khi gọi skill, chỉ dùng script khi cần.
2. Baseline công bằng là khác nhau duy nhất ở skill.
3. Bộ thử cần cả email phải cho qua và email phải chặn.
4. Skill có ích nhất ở quy tắc mà model không thể tự biết.
5. Điểm tối đa vẫn có thể che lỗi ở phần không được chấm.

## File trong bài

- `loading-trace.md`, `loading-trace.json`, `run_loading_trace.py`: bằng chứng S02.
- `cases.json`, `orders.json`, `criteria.md`: email, đơn hàng giả, cách chấm.
- `run_eval.py`, `results.json`: script đo và 42 lượt chạy.
