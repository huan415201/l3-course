# Bài 33, phần 1: rubric, evaluator và so với người chấm (O03)

**Yêu cầu:** có một evaluator chấm thư theo rubric, dùng model và prompt khác với phần viết thư, và được so với 30 đến 50 điểm do người chấm trước khi tin điểm của nó.

**Kết quả chính:** lần đo đầu **chưa đạt**. Sau khi làm rõ quy tắc về lời hứa, lần đo thứ hai trên 24 lá thư mới **đạt cả ba điều kiện**. Mình đã chấm tổng cộng 64 lá.

Vòng sửa thư theo điểm của evaluator thuộc PR sau, nên chưa có trong phần này.

## Các từ cần biết

- **Evaluator:** model chấm kết quả của một model khác.
- **Rubric:** bảng tiêu chí, trọng số và mô tả từng mức điểm.
- **Calibration:** so điểm của evaluator với điểm của người, để biết có tin được nó không.
- **Blind rating:** người chấm không biết lá nào bị cố ý làm hỏng.
- **Nhóm dev và nhóm test:** dev để chỉnh prompt, test chỉ dùng để đo một lần.
- **Baseline:** kết quả của cách đơn giản nhất, ví dụ lúc nào cũng nói "đạt".

## Từng bước

### 1. Chia việc cho code và model
- **Mình phân loại đúng:** số tiền có thật và câu báo phần thiếu do code kiểm tra (`checks.py`). Thư có đủ ý và dễ đọc không thì cần model.
- Evaluator chỉ ra từng chỗ sai kèm câu trích và lý do. Code tính điểm "Đúng với kết quả" từ các chỗ sai đó, và không tin câu trả lời nào trích chữ không có trong thư.

### 2. Rubric và thư để chấm
- **Mình chốt** bốn tiêu chí: đúng 40%, đủ ý 30%, bước tiếp theo 20%, dễ đọc 10%. Thư đạt khi được từ 80 điểm **và** tiêu chí "đúng" được trọn 2 điểm.
- 40 lá thư do hệ thống viết cho 20 email giả. 16 lá bị cố ý làm hỏng và trộn lẫn.

### 3. Người chấm cũng có thể bỏ sót lỗi
- Lần đầu, mình chỉ bắt được 1 trong 6 lá bị làm sai sự thật. Nếu dùng điểm đó, một evaluator luôn cho 2 điểm cũng giống mình 16/16 ở nhóm dev.
- **Mình đồng ý** chấm lại riêng tiêu chí này, dò từng câu. Lần hai bắt được cả 6. Trước khi chấm lại, mình đã được cho biết lỗi ở hai lá L19 và L37 và cách dò, nên kết quả tốt hơn một phần nhờ vậy. Cả hai lần chấm đều được giữ lại.

### 4. Lần đo thứ nhất: chưa đạt
- Phần lớn chỗ khác nhau nằm ở **lời hứa**. Rubric chưa nói lời hứa nào được phép, nên chính mình cũng chấm không đều: "sẽ thông báo cho bạn" lúc được 1, lúc được 2.
- Điểm cũ không bị sửa để cho khớp.

### 5. Làm rõ quy tắc rồi đo lại bằng thư mới
- **Mình chốt** chữ "sớm" được 1 điểm, và bảng sáu quy tắc về lời hứa. Câu hỏi chung: theo kết quả, có ai đang thật sự làm việc này không?
- Prompt v2, quy tắc và ba điều kiện được khóa bằng commit trước khi mình chấm 24 lá mới.
- **Mình đề nghị** mỗi ý trong thư xuống một đoạn riêng. Prompt viết thư có bản `write-letter.v3.md`. Thử với 4 email thì cả 4 lá đều xuống dòng đúng (`layout-try.json`).

## Kết quả

| Điều kiện trên 24 lá | Cần | Lần 1 | Lần 2 |
|---|---|---|---|
| Cho đạt lá mình chấm 0 ở "Đúng với kết quả" | 0 | 0 | **0** |
| Cùng kết luận đạt hay không đạt | 20 | 18 | **21** |
| Cùng điểm "Đúng với kết quả" | 18 | 16 | **22** |
| Kết luận | | Chưa đạt | **Đạt** |

Baseline của lần 2: luôn nói "đạt" thì đúng 15/24, luôn cho 2 điểm "Đúng với kết quả" thì đúng 17/24.

| Tiêu chí khác, cùng điểm | Lần 1 | Lần 2 |
|---|---|---|
| Đủ ý | 21/24 | 22/24 |
| Khách biết bước tiếp theo | 20/24 | **16/24** |
| Lịch sự, dễ đọc | 23/24 | 24/24 |

- Ở lần 2, cả ba lá khác kết luận đều là evaluator **chặt hơn** mình: hai lá có chữ "sớm" (M11, M19), và một lá không hỏi lại tên game (M18).
- Trên 10 lá bị cố ý làm hỏng của lần 2, mình trừ điểm đúng tiêu chí ở 9 lá, evaluator ở cả 10 lá.
- Kiểm tra bằng code bắt được 3 lá sai và không báo nhầm lá nào trong 64 lá. Nó chỉ tìm được vài loại lỗi, nên không thay được evaluator.

**Chọn model:** trên 16 lá dev, mỗi lá chấm 3 lần, Sonnet 5.6 cùng kết luận với mình 14/16 cả ba lần. Haiku 5.5 được 11 đến 12/16, và có một lần cho đạt một lá sai.

## Điều chưa chắc chắn

- 24 lá là ít. Cùng kết luận 21/24 (88%) nghĩa là mức thật có thể nằm trong khoảng 69% đến 96%.
- Tiêu chí "Khách biết bước tiếp theo" chỉ giống nhau 16/24, và evaluator luôn chấm thấp hơn mình. Chưa nên tin riêng điểm này.
- Chỉ có một người chấm. Bộ thư thứ hai mình chỉ chấm một lần, không ghi chú, và M11, M19 cho thấy mình vẫn có lúc bỏ qua quy tắc chữ "sớm".
- Lần đo 2 khác lần 1 ở nhiều thứ cùng lúc: quy tắc, prompt, thư và cách trình bày. Vì vậy không biết chắc thay đổi nào giúp nhiều nhất.
- Nhiều lỗi trong thư là cố ý tạo ra, nên có thể dễ thấy hơn lỗi thật.
- Evaluator tốn khoảng **0,011 USD** và 3,5 giây mỗi lá, trong khi budget của cả email là 0,005 USD. PR sau phải giải quyết việc này trước khi đưa evaluator vào ứng dụng.
- Prompt viết thư vẫn hay viết chữ "sớm", nên evaluator sẽ đánh trượt nhiều thư vì chữ này.
- Một lần thử prompt v2 trên 40 lá cũ bị dừng vì tài khoản API hết tiền. Khi đó code tính lỗi API thành "trượt". Code đã được sửa để dừng và không ghi gì.

## Bài học

- Trước khi hỏi evaluator có đúng không, phải hỏi điểm chuẩn có đúng không.
- Khi người và model chấm khác nhau, có thể lỗi nằm ở rubric chưa rõ.
- Đặt điều kiện trước khi đo thì mới dám ghi "chưa đạt".
- Lá thư đã xem để tìm lỗi thì không dùng để đo lại được nữa.

## Các file trong bài

- `rubric.json`, `rubric.md`: tiêu chí, trọng số và quy tắc về lời hứa.
- `targets.json`, `targets.md`: điều kiện đạt và lịch sử hai lần đo.
- `evaluator.py`, `evaluator.v1.md`, `evaluator.v2.md`: evaluator và hai bản prompt. Bản đang dùng là v2.
- `checks.py`: những điều code kiểm tra chắc chắn.
- `calibrate.py`, `calibration-*.json`: so với người chấm và kết quả. Nhóm đã đo thì không chạy lại được.
- `letter-emails.json`, `make_letters.py`, `flaws.json`, `build_letters.py`, `letters.json`, `letters-key.json`: cách tạo thư. Bộ thứ hai nằm trong `round-2/`.
- `rate.py`, `rate.html`: trang chấm. `human-ratings.json`, `human-ratings.second.json`, `round-2/human-ratings.json`: điểm của mình.
- `test_evaluator.py`: 25 test, không gọi API.
