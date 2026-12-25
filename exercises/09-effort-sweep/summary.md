# Bài 9: Chọn mức suy nghĩ cho từng route

**Mục checklist:** Picks reasoning depth per route with an effort sweep on the evaluation set, and uses tagged reasoning (`<thinking>` / `<answer>`) only where an auditable trace is needed.

**Tình huống:** app của cửa hàng game có 3 route: phân loại email, tính tiền hoàn và lấy mã đơn.

**Kết quả chính:** cả 3 route đều dùng được mức `low`. Chỉ route tính tiền hoàn cần ghi lại cách tính, và code soát đúng 36/36 bản ghi.

## Từng bước

### 1. Đoán trước khi đo

| Route | Mình đoán | Sau khi đo |
|---|---|---|
| R1. Phân loại email | `medium`, vì cần suy nghĩ | `low` |
| R2. Tính tiền hoàn | `low`, vì chỉ là tính toán | `low` |
| R3. Lấy mã đơn | `low`, vì chỉ là tìm string | `low` |

**Bài học:** nghe có vẻ cần suy nghĩ chưa chắc đã cần mức cao. Phải đo.

### 2. Chốt cách chọn trước khi đo
Chọn mức thấp nhất mà vẫn đủ đúng. R2 và R3 không được kém mức tốt nhất. R1 được kém tối đa 3 điểm %.

### 3. Chọn route cần ghi lại cách nghĩ
- **Mình chọn R2**, vì liên quan tới tiền và cần người kiểm tra.
- Mình tự điền mẫu cho một đơn: tổng 110, đã trả 99, giữ lại 80, mã hết hiệu lực, hoàn 19 USD. Đúng hết.
- Nếu chỉ thấy số 19, kế toán sẽ thắc mắc vì sao không phải 27 USD (30 trừ 10%). Bản ghi trả lời được câu đó.

### 4. Sửa mẫu ghi
- **Lần đầu 31/36:** số tiền đúng cả 36 lần, nhưng 4 lần model viết thêm chữ sau con số, 1 lần ghi nhầm dòng 4.
- Mẫu cũng thiếu dòng cho khoản trừ 20% khi game đã mở.
- **Sau khi sửa: 36/36.**

## Kết quả đo

| Route | low | medium | high |
|---|---|---|---|
| R1. Phân loại (39 email, 1 lần) | 34/39, 266 token | 35/39, 324 token | 35/39, 407 token |
| R2. Tính tiền (12 email, 3 lần) | 36/36, 340 token | 36/36, 359 token | 35/36, 433 token |
| R3. Mã đơn (12 email, 2 lần) | 22/24, 89 token | 22/24, 91 token | 22/24, 98 token |

Token là số output token trung bình mỗi lần gọi.

- **R3:** cả ba mức đều sai cùng một email, lấy `ORD-120934` có 6 số. Thêm một dòng kiểm tra format trong code thì cả ba mức đạt 24/24. Nghĩ nhiều hơn không sửa được lỗi này.
- **R2 có ghi cách tính:** 455 token, nhiều hơn khoảng 34% so với bản không ghi (340).

## Giới hạn

- R1 mới chạy 1 lần mỗi email. Kém 1 câu chưa đủ để nói mức nào tốt hơn.
- 39 email của R1 là bộ dev đã dùng nhiều lần, không phải holdout.
- R2 và R3 chỉ có 12 email mỗi route, do Claude viết. Bài khó hơn có thể cần mức cao hơn.
- Mẫu ghi được sửa rồi đo lại trên cùng 12 email, nên 36/36 có thể hơi đẹp hơn thực tế.
- Không so chi phí USD, vì cache làm lệch: mức chạy trước phải trả tiền ghi cache.
- `<thinking>` là phần model viết ra cho người đọc, chưa chắc là cách nó thật sự nghĩ. Vì vậy phải soát từng dòng.
- Code soát đang dùng số liệu nhập sẵn của từng email. App thật phải lấy giá từ db. Khi đã có giá, nên để code tính tiền luôn.

## Ý cần nhớ

1. Chọn mức thấp nhất mà vẫn đủ đúng, dựa vào số đo.
2. Lỗi format thì sửa bằng code, không phải bằng cách nghĩ nhiều hơn.
3. Chỉ bắt ghi cách nghĩ khi có người cần kiểm tra lại, vì nó tốn thêm token.
4. Có bản ghi rồi thì phải có người hoặc code đọc nó.

## File trong bài

- `sweep.py`, `results.json`: đo 3 route ở 3 mức, `py sweep.py`.
- `cases_refund.json`, `cases_order.json`, `refund.py`: câu hỏi và cách tính đáp án.
- `prompt.refund.md`, `prompt.order.md`: prompt của R2 và R3. R1 dùng `prompt.v8.md` của bài 6.
- `prompt.refund-trace.md`, `trace.py`, `results.trace.json`: bản ghi cách tính và phần soát.
- `prompt.refund-trace-v1.md`, `results.trace-v1.json`: mẫu ghi trước khi sửa.
- `order_check.py`, `test_checks.py`: kiểm tra mã đơn và các test, `py test_checks.py`.
