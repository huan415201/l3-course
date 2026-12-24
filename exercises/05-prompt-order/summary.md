# Bài 5: Thứ tự các phần trong prompt

**Mục checklist:** Orders the prompt stable to variable (role, instructions, context, examples, then input and output format), with long documents first and the question last, so the stable prefix can be cached.

**Tình huống:** xem lại prompt v6 của app phân loại email, sắp xếp để phần ổn định cache được mà không làm giảm độ chính xác.

**Kết quả chính:** bản cuối là `prompt.v7.md` = v6 thêm role, giữ thứ tự của đề. Đúng 110/117, so với v6 107/117. Chênh lệch này nhỏ, chưa đủ để nói v7 tốt hơn.

## Cache hoạt động thế nào?

- API so prompt mới với phần đã lưu, từ đầu xuống. Gặp chỗ khác đầu tiên thì từ đó trở đi không dùng cache được.
- Với Haiku 5.5: ghi cache 5 phút tốn 1,25 lần giá thường, đọc cache tốn 0,1 lần. Phần cache phải dài ít nhất 512 token, ngắn hơn thì API không cache và không báo lỗi. Nguồn: https://platform.claude.com/docs/en/build-with-claude/prompt-caching

## Từng bước

### 1. Mình đề xuất thứ tự khác
- **Mình nghĩ:** context, instructions, output format, examples, email. Mọi phần ổn định đều đứng trước email.
- **Đúng về cache:** khi gửi phần ổn định bằng system prompt, thứ tự này đọc 1.429 token từ cache, thứ tự của đề đọc 1.204.
- **Role còn thiếu:** mình viết "you are a staff who handling emails", sửa thành "You sort incoming customer emails for the staff of a video game retail store."

### 2. Đo độ chính xác
39 email đã có nhãn từ bài 2, mỗi email chạy 3 lần:

| Prompt | Trong user message | Trong system prompt |
|---|---|---|
| v6, không role | 107/117 | 86/117 |
| **Thứ tự của đề, có role (v7)** | **110/117** | 72/117 |
| Thứ tự của mình, có role | 102/117 | 97/117 |
| Thứ tự của mình, không role | 98/117 | chưa đo |

- **Lỗi thí nghiệm:** lần đầu đổi cùng lúc thứ tự, role và chỗ gửi, nên điểm tụt mà không biết vì sao. Phải tách từng thay đổi và đo lại v6 làm mốc.
- **Quyết định:** giữ thứ tự của đề. Thứ tự của mình chỉ cache thêm 225 token, khoảng 0,02 USD cho 1.000 email.

### 3. Khi có tài liệu dài
- Prompt gồm câu hỏi, chính sách 50 trang, role + hướng dẫn, và ngày giờ đến từng giây.
- **Mình xếp:** role + hướng dẫn, chính sách, ngày giờ, câu hỏi.
- Nếu đặt ngày giờ lên đầu thì prompt khác nhau ngay từ dòng đầu, nên không dùng cache được phần nào.

## Giới hạn

- Mình đo qua Claude Code CLI, không gọi API trực tiếp. CLI tự chèn thêm nội dung, nên điểm và số token có thể khác khi dùng API.
- Với v7 trong user message, CLI chưa cache phần ổn định của prompt. Muốn cache phải gọi API và đặt `cache_control` ngay trước `<email>`. Phần này chưa thử.
- 39 email này đều đã dùng để sửa hoặc đã xem lỗi, nên đây là bộ dev, không phải holdout.
- Chưa đo với tài liệu dài thật.

## Ý cần nhớ

1. Phần giống nhau đặt trước, phần thay đổi đặt sau. Ngày giờ hay ID ở đầu prompt làm mất cache.
2. Với tài liệu dài: tài liệu đứng trước, câu hỏi ở cuối.
3. Cache tốt hơn chưa chắc trả lời đúng hơn. Đổi thứ tự prompt cũng phải đo lại.
4. Mỗi lần chỉ đổi một thứ.

## File trong bài

- `prompt.v7.md`: bản cuối, giống `prompt.checklist-order.md`.
- `prompt.stable-first.md`, `prompt.stable-first-no-role.md`: thứ tự của mình, có và không có role.
- `run_order.py`: đo cache và độ chính xác, ví dụ `py run_order.py eval prompt.v6.md:user prompt.v7.md:user`.
- `order-results.*.json`: kết quả chi tiết của từng cấu hình.
