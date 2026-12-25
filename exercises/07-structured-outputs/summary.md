# Bài 7: Structured outputs, lối thoát và quy tắc trong code

**Mục checklist:** Uses structured outputs or strict tool schemas for machine-read output, with an escape-hatch value such as cannot_extract, and still checks ranges and business rules in code.

**Tình huống:** đọc email đòi hoàn tiền, lấy ra mã đơn và số tiền để team Finance xử lý.

**Kết quả chính:** model lấy đúng 4/4 email, 5/5 lần mỗi email. Khi bỏ lối thoát, model ghi số tiền `0` không có trong email ở 4/5 lần. Quy tắc trong code chặn được cả 4 lần đó.

## Từng bước

### 1. Đoán output cho 4 email

Đơn `ORD-10001`, khách đã trả 60 USD.

| Email | Mình trả lời | Đúng phải là |
|---|---|---|
| A. Đòi 59,99 USD | `ok`, 59.99 | như mình trả lời |
| B. Không nói số tiền | `cannot_extract`, `null` | như mình trả lời |
| C. Mua 2 bản giá 30 USD, hoàn 1 bản | `ok`, 30 | như mình trả lời |
| D. Đòi 5.000 USD | `cannot_extract`, 5000 | `ok`, 5000 |

- **Mình nhầm ở D:** số 5.000 đáng ngờ, nhưng email có nói rõ nên model vẫn lấy được.
- **Bài học:** model trả lời "email nói gì?". Code trả lời "có được phép không?".
- **Thêm quy tắc:** `cannot_extract` mà vẫn có số tiền thì chuyển cho người xem.

### 2. Quy tắc mình đặt cho code
1. Số tiền phải lớn hơn 0.
2. Số tiền không được lớn hơn số khách đã trả.

### 3. Tìm lỗ hổng
Khách trả 60 USD, đã được hoàn 50 USD, rồi đòi thêm 20 USD.

- Hai quy tắc trên vẫn cho qua, vì 20 nhỏ hơn 60.
- Tổng hoàn là 70 USD, tức là cửa hàng trả nhiều hơn số đã thu 10 USD.
- **Mình sửa:** mỗi đơn chỉ hoàn một lần. Lần sau thì chuyển cho người xem.
- **Cách khác:** cho hoàn nhiều lần, miễn là tổng không quá số khách đã trả. Cách này linh hoạt hơn nếu khách mua nhiều món.

## Kết quả đo

| Email | Output đúng | Code quyết định |
|---|---|---|
| A | 5/5 | Hoàn 59,99 USD |
| B | 5/5 | Người xem, hỏi lại khách |
| C | 5/5 | Hoàn 30 USD |
| D | 5/5 | Người xem, quá số đã trả |

Email B khi có và không có lối thoát:

| | Kết quả 5 lần |
|---|---|
| Có `cannot_extract` | 5 lần `cannot_extract`, `null` |
| Không có | 4 lần ghi `0`, 1 lần không trả về output |

Test quy tắc trong code: 8/8 qua. Quy tắc "hoàn một lần" được kiểm tra bằng output viết sẵn, không gọi model.

## Giới hạn

- Chỉ có 4 email, mỗi loại một email. Đơn hàng là dữ liệu giả.
- Chạy qua Claude Code CLI (`--json-schema`), chưa thử gọi thẳng API.
- Bài này chưa kiểm tra người gửi có phải chủ đơn không. Phần đó nằm trong `gate.py` của bài 3.
- Code chỉ đọc `refunded_usd`, chưa ghi lại sau khi hoàn. Hệ thống thật phải ghi ngay, và phải chặn trường hợp hai yêu cầu cho cùng một đơn chạy cùng lúc.

## Ý cần nhớ

1. Schema chỉ bảo đảm **đúng khuôn**, không bảo đảm **đúng sự thật**.
2. Luôn cho model một lối thoát, để nó không phải điền bừa.
3. Model đọc, code quyết định.
4. Đặt quy tắc xong thì thử tìm cách lách qua nó.

## File trong bài

- `prompt.md`, `schema.json`: bản có lối thoát.
- `prompt.no-hatch.md`, `schema.no-hatch.json`: bản không có lối thoát, để so sánh.
- `extract.py`: gọi model và các quy tắc kiểm tra.
- `test_extract.py`: test các quy tắc, `py test_extract.py`.
- `run_cases.py`, `cases.json`, `results.json`: chạy 4 email và kết quả.
- `orders.json`: đơn hàng giả.
