# Bài 6: Quy tắc rõ ràng, có lý do

**Mục checklist:** States the reader, purpose, length and what to do when data is missing (a "none" or "unknown" value), gives the reason behind each constraint, and uses no shouted rules (ALL CAPS, MUST).

**Tình huống:** soi lại prompt v7 của app phân loại email, bổ sung lý do cho những quy tắc còn thiếu.

**Kết quả chính:** `prompt.v8.md` có đủ các ý trong đề. Đúng 108/117, v7 đo cùng lúc được 107/117, tức là coi như bằng nhau.

## Từng bước

### 1. Soi prompt v7

| Điều cần có | Nằm ở đâu |
|---|---|
| Reader | Chương trình đọc JSON, nhân viên đọc `summary` |
| Purpose | Chuyển email tới đúng team |
| Length | `summary` tối đa 3 câu ngắn |
| Thiếu dữ liệu | `other`, `null`, "No clear request" |
| Thiếu lý do | Quy tắc của `request_type` và `summary` |

- **Mình tìm đúng** hai chỗ thiếu lý do.
- **Mình nhầm:** "5 digits" là format của mã đơn, không phải độ dài câu trả lời.

### 2. Purpose và reason khác nhau thế nào?
- **Purpose:** vì sao cần làm cả công việc.
- **Reason:** vì sao có một quy tắc cụ thể.
- **Mẹo:** xóa quy tắc đi. Nếu câu giải thích không còn nghĩa thì nó là reason.

### 3. Thêm lý do

| Quy tắc | Mình viết | Bản trong v8 |
|---|---|---|
| Dùng `other`, không đoán | Có nhân viên xử lý, thay vì chuyển nhầm team | a person reads those emails, while a wrong guess sends the email to the wrong team |
| "No clear request" | Nhân viên nhìn lướt là biết loại thư | so staff can see at a glance that nobody asked for anything |
| Tối đa 3 câu | 3 câu là đủ mô tả một email | because they read many emails and need the main point quickly |

"3 câu là đủ" mới nói quy tắc hợp lý, chưa nói vì sao cần quy tắc đó.

### 4. Bỏ câu quát
- **Trước:** `NEVER INVENT AN ORDER NUMBER!!! YOU MUST ONLY USE THE ONE IN THE EMAIL!!!`
- **Mình sửa:** Do not guess order number, use the one with correct format existed in the email.
- **Bản trong v8:** Copy it from the email and do not guess one, because staff use it to look up the order and a wrong number could open another customer's order.

### 5. Sửa chỗ lệch
v7 viết `use "No clear request"`, trong khi ví dụ ghi thêm nội dung sau câu đó. v8 đổi thành `start with`.

## Kết quả đo

39 email dev, mỗi email chạy 3 lần:

| | v7 | v8 |
|---|---|---|
| Đúng nhãn và mã đơn | 107/117 | 108/117 |
| Đúng schema | 117/117 | 117/117 |
| `summary` dài quá 3 câu | 0 | 2 |

Bài 5 đo cùng prompt v7 được 110/117. Vậy cùng một prompt có thể lệch khoảng 3 câu giữa hai lần đo.

## Giới hạn

- Số liệu không cho thấy thêm lý do làm model trả lời đúng hơn. Ích lợi thấy được là người đọc prompt hiểu vì sao có từng quy tắc.
- Đây là bộ dev đã dùng nhiều lần, không phải holdout.
- 2/117 `summary` của v8 dài 4 câu. Giới hạn độ dài trong prompt chỉ là lời dặn. Muốn chắc chắn thì phải kiểm tra bằng code.

## Ý cần nhớ

1. Mỗi quy tắc nên trả lời được câu "vì sao?".
2. Luôn nói rõ phải làm gì khi thiếu dữ liệu, để model không phải bịa.
3. Quát to hơn không làm quy tắc rõ hơn.
4. Ví dụ và quy tắc phải khớp nhau.

## File trong bài

- `prompt.v7.md`, `prompt.v8.md`: trước và sau khi sửa.
- `compare.py`: so các phiên bản, `py compare.py prompt.v7.md prompt.v8.md`.
- `results.prompt.v7.json`, `results.prompt.v8.json`: kết quả chi tiết.
- `schema.json`: chép từ bài trước.
