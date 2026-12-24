# Bài 4: Kiểm tra output bằng schema trước khi dùng

**Mục checklist:** Validates structured output with a schema before any downstream use.

**Tình huống:** app phân loại email trả về JSON. Mục tiêu là không phần nào phía sau (chuyển email cho team, lưu dữ liệu, hoàn tiền) nhận được output sai khuôn.

**Kết quả chính:** output sai được model sửa, tối đa 2 lần. Vẫn sai thì code báo lỗi (`raise`) và trả lại email để đưa cho người xem. 6/6 test qua. Với model thật, 4 kiểu lỗi đều được sửa xong sau 1 lần (5/5 mỗi kiểu).

## Từng bước

### 1. Tìm lỗi trong 4 output
- **Mình đoán đúng:** `"null"` có ngoặc kép bị chặn, thiếu `summary` bị chặn, output D hợp lệ.
- **Mình đoán sai:** nghĩ `Refund` viết hoa sẽ lọt qua. Thực tế bị chặn, vì `Refund` và `refund` là hai giá trị khác nhau.
- **Bài học:** output D lọt qua dù `order_number` và `summary` ghi hai mã đơn khác nhau. Schema bắt lỗi khuôn, không bắt lỗi nội dung.

### 2. Khi output sai thì làm gì?
- **Mình viết lời nhắn sửa:** kiểm tra `request_type`, phải nằm trong danh sách, phân biệt chữ hoa.
- **Đã thêm:** thông báo lỗi chính xác, schema đầy đủ, và yêu cầu trả lại toàn bộ JSON. Lời nhắn nằm trong `repair.md`.
- **Mình chọn:** sau 2 lần sửa vẫn sai thì đưa cho người xem. Bỏ qua thì tệ cho khách, còn tự chọn `other` thì che mất lỗi.

### 3. Tìm chỗ sai trong code
- Đoạn code lưu và gửi dữ liệu trước rồi mới kiểm tra, nên việc kiểm tra không còn tác dụng.
- Chỉ `print` lỗi là chưa đủ, phải `raise` để chương trình dừng.

## Luồng xử lý

```text
email -> model -> kiểm tra schema -> gate (mã đơn, chủ đơn) -> team
                      | sai
                      v
          nhờ model sửa, tối đa 2 lần
                      | vẫn sai
                      v
          raise InvalidOutput -> người xem
```

## Giới hạn

- Output hỏng trong `try_repair.py` là viết sẵn, không phải lỗi model tự gây ra. Mỗi lỗi chỉ thử với một email.
- Chưa có hàng chờ thật cho người xem. `InvalidOutput` chỉ mang theo email và lý do.
- Trường hợp hết lượt sửa mới được test bằng model giả.
- Chưa so mã đơn trong `summary` với `order_number`, nên lỗi kiểu output D vẫn lọt.
- Mỗi lần sửa là thêm một lần gọi model, tức là chậm hơn và tốn hơn.

## Ý cần nhớ

1. Kiểm tra **trước**, dùng **sau**. Chỉ để một cửa duy nhất dẫn tới phần phía sau.
2. Nhờ sửa thì gửi kèm lỗi chính xác, không gửi lại y nguyên prompt cũ.
3. Giới hạn số lần sửa, hết lượt thì báo lỗi rõ ràng.
4. Đúng schema chưa chắc đúng sự thật, nên vẫn cần kiểm tra nghiệp vụ như `gate.py`.

## File trong bài

- `pipeline.py`: kiểm tra, sửa lỗi, và cửa `handle()` dẫn tới phần phía sau.
- `repair.md`: lời nhắn nhờ model sửa.
- `test_pipeline.py`: test bằng model giả, `py test_pipeline.py`.
- `try_repair.py`, `repair-results.json`: thử sửa lỗi với model thật và kết quả.
- `prompt.v6.md`, `schema.json`: chép từ bài 2.
