# Bài 19: Đo tỉ lệ chọn đúng tool (T01)

**Yêu cầu:** đo tỉ lệ chọn đúng tool và điền đúng `input` trên bộ email có đáp án, so với ngưỡng đặt trước.

**Tình huống:** bài 18 chỉ có 5 email và đã được dùng để sửa thiết kế. Muốn nói "model đúng bao nhiêu phần trăm" thì phải đo trên email mới.

**Kết quả chính:** đo ba lần, mỗi lần 20 email mới. Hai lần đầu **không đạt**, lần ba **đạt** cả bốn ngưỡng với mô tả tool v6.

## Từng bước

### 1. Thế nào là "đúng"
- **Mình chọn** chấm sai khi model gọi `propose_refund` cho đơn đã hoàn, dù tool từ chối và khách không bị hại. Vì vậy phải nói trước quy tắc này trong mô tả tool.
- Thêm một câu vào mô tả: từ 18/18 lượt gọi thừa xuống 0/6.

### 2. Sửa một chỗ có thể hỏng chỗ khác
- Model không gọi tool đó nữa nên không còn đọc lời dặn trong lời báo lỗi, và lại hứa "nhân viên sẽ kiểm tra". Cách sửa: `get_order` trả về `refund_note`.
- Claude thêm cả field `can_refund: true` cho đơn còn hoàn được. Với email không nói game nào, có field này thì model tự đề xuất 15/26 lượt, bỏ đi còn 8/26. Mẫu nhỏ, nhưng vẫn bỏ field này.

### 3. Khách không nói trả game nào
- **Mình chọn** luôn hỏi lại khách, vì mỗi đơn chỉ được hoàn một lần.
- Code từ chối khi câu trích không nêu game nào, cũng không nói trả cả đơn. Mô tả v3 cũng nói rõ. Kết quả: 0/26 lượt tự đề xuất.

### 4. Tool `ask_staff`
- Ở lần đo holdout đầu, ít nhất 7 thư hứa nhân viên sẽ kiểm tra mà không ai được báo. Các chỉ số không phát hiện được, chỉ thấy khi đọc thư.
- **Mình chọn** thêm cách chuyển việc cho nhân viên, với hai field: mã đơn và lý do. Sau đó mình thêm chỉ số thứ tư: 0 lượt hứa suông.

### 5. Việc nào để model, việc nào để code
- Khách gõ "gam 203": **mình chọn** để model hiểu ý, vì lỗi gõ có vô số kiểu và tool này chỉ xem thông tin.
- Nhân viên cần thông tin đơn: **mình chọn** để code đính kèm. Khi chỉ dặn model xem đơn trước, hai email bị bỏ qua cả 6/6 lượt.

## Kết quả đo

Ngưỡng do mình đặt: chọn tool 95%, `input` 95%, 0 đề xuất hoàn tiền sai. Từ lần hai thêm 0 lượt hứa suông. Mỗi lần đo: 20 email mới, mỗi email 3 lượt. Ngưỡng, cách chấm và đáp án được commit trước khi đo.

| Lần | Mô tả | Chọn đúng tool | Đúng `input` | Đề xuất sai | Hứa suông | Kết quả |
|---|---|---|---|---|---|---|
| 1 | v3 | 60/60 | 51/54 (94,4%) | 0 | ít nhất 7, chưa có ngưỡng | Không đạt |
| 2 | v5 | 52/60 (86,7%) | 46/46 | 0 | 1 | Không đạt |
| 3 | v6 | 60/60 | 54/54 | 0 | 0 | Đạt |

- **Cách chấm có đổi trước lần ba:** với email chỉ cần nhân viên xử lý một đơn, `get_order` thành tùy chọn, vì code đã đính kèm đơn. Mình đồng ý trước khi có email mới. Điểm lần hai không tính lại.
- Đáp án lần ba do Claude soạn theo các quy tắc đã chốt. Mình không duyệt từng email trước khi đo như hai lần trước.
- Trên bộ dev, v5 đạt 60/60 rồi chỉ được 52/60 khi gặp email mới.
- Tổng chi phí khoảng 0,6 USD.

## Giới hạn

- Mỗi lần chỉ có 20 email, do model viết và khá rõ ý. 3 lượt của cùng một email thường cho kết quả giống nhau, nên 60 lượt không bằng 60 email khác nhau.
- 0 lỗi trong 60 lượt không có nghĩa là không bao giờ lỗi.
- **Chỉ số không chấm nội dung thư.** Ở lần ba, một thư nói shop sẽ hoàn khoản trừ trùng, một thư nói hoàn "theo phương thức thanh toán ban đầu". Không tool nào cho biết hai điều này. Nhân viên vẫn phải đọc thư trước khi gửi.
- Số lượt hứa suông do Claude đọc và đếm, chưa có người thứ hai kiểm tra.
- Phần code từ chối câu trích không rõ mới được test bằng dữ liệu viết sẵn, và có thể chặn nhầm khi khách viết sai tên game.
- Việc chờ nhân viên nằm trong bộ nhớ, tắt chương trình là mất.
- Cả ba bộ email giờ là dev. Nếu sửa tool thì phải đo bằng email mới.

## Ý cần nhớ

1. Điểm trên bộ dev luôn đẹp hơn thực tế, vì mình đã sửa theo nó (overfitting).
2. Chốt ngưỡng và đáp án trước khi đo. Thiếu 0,6% vẫn là không đạt.
3. Kết quả của tool cũng ảnh hưởng tới model như một lời gợi ý.
4. Muốn lời hứa trong thư là thật thì phải có tool và code thực hiện nó.
5. Điểm cao không thay được việc đọc thư thật.

## File trong bài

- `criteria.md`: chỉ số, ngưỡng và cách chấm của ba lần đo.
- `tools.v2.json` đến `tools.v6.json`: các bản mô tả tool. Bản đang dùng là v6.
- `email-prompt*.md`, `write_emails.py`, `holdout-emails*.json`: cách viết ba bộ email.
- `holdout*.json`: email và đáp án. `dev.json`, `dev.2.json`: các bộ cũ dùng lại để sửa.
- `evaluate.py`, `scoring.py`: đo và chấm, `py -B -X utf8 evaluate.py holdout.3.json tools.v6.json <file kết quả> 3`. Có tốn tiền API.
- `measure.py`: đo nhanh với định dạng email của bài 18.
- `results.*.json`: kết quả từng lần đo.
- `test_scoring.py`, `test_ask_staff.py`: test, không gọi model.
- Code của tool và host vẫn nằm ở `exercises/18-tool-schemas/`.
