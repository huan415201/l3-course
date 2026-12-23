# Tóm tắt bài 1 (P01): tách chỉ dẫn, ngữ cảnh, dữ liệu và hợp đồng output

**Mục tự đánh giá:** Writes prompts with separated instructions, context and data (XML tags) and an explicit output contract (P01).

**Kết quả:** Đạt. PR: https://github.com/huan415201/l3-course/pull/1

## Tình huống
Cửa hàng game nhận email của khách. Model đọc email và trả về JSON gồm loại yêu cầu, mã đơn hàng và tóm tắt, để code chuyển email đến đúng bộ phận.

## Các bước đã làm

### 1. Chỉ dẫn (`<instructions>`)
- **Mình viết:** đọc email, phân tích và trả về loại yêu cầu, mã đơn, tóm tắt để chuyển đến đúng bộ phận.
- **Đã sửa:** thay "analyze" bằng các động từ cụ thể: classify, extract, summarize. Thêm quy tắc chọn loại theo điều khách muốn được giải quyết.
- **Bài học:** nêu rõ việc cần làm và lý do.

### 2. Ngữ cảnh (`<context>`)
- **Mình viết:** cửa hàng game và 4 loại: refund, stock check, sale check, support. Email còn lại cho vào spam.
- **Vấn đề:** khách thật cần giúp, như đổi địa chỉ, cũng bị cho vào spam.
- **Đã sửa:** tách thành `spam` (quảng cáo, không liên quan) và `other` (khách thật nhưng không thuộc loại nào, để một người xem).
- **Bài học:** luôn có lối thoát (escape hatch) cho trường hợp model không chắc.

### 3. Hợp đồng output (`<output_format>`)
- **Mình viết:** 3 mục. Thiếu thông tin thì `request_type` là `other`, `order_number` là `null`.
- **Đã sửa:** "Meaningless email" thành "No clear request", "3 câu" thành "tối đa 3 câu", và chỉ trả về JSON.
- **Bài học:** nói trước phải ghi gì khi thiếu thông tin, để model không bịa.

### 4. Email test
- Viết 5 email kèm đáp án **trước khi** chạy model.
- Email đổi game Skyrim làm lộ chỗ thiếu trong prompt, nên thêm loại `exchange` vào cả prompt và schema.
- Email đổi địa chỉ: ban đầu chọn `support`, sau đổi thành `other`, vì `support` trong prompt chỉ là hỗ trợ kỹ thuật.

### 5. Chạy thử và sửa prompt
- Lần chạy đầu với v1 đúng 4/5. Model chép nguyên mã 6 số `ORD-199333` dù prompt yêu cầu 5 số. Schema bắt được lỗi này.
- v2 ghi rõ đúng 5 chữ số. Mã sai dạng thì trả về `null` và ghi mã đó vào tóm tắt để nhân viên hỏi lại khách.

## Kết quả đo
Model `claude-haiku-5-5`, 7 email (5 email ban đầu và 2 email mới), mỗi email 3 lần.

| | v1 | v2 |
|---|---|---|
| Đúng schema | 15/21 (71%) | 21/21 (100%) |
| Đúng đáp án | 15/21 (71%) | 21/21 (100%) |

Giới hạn: chỉ có 7 email ngắn và mới thử trên một model.

## Kiến thức ôn lại
- **Prompt nằm ở đâu:** ô chat, file hướng dẫn cho agent, hoặc file văn bản trong code của ứng dụng. Code đọc file, điền dữ liệu rồi gửi cho model.
- **System prompt:** phần cố định gửi kèm mỗi lần gọi model (vai trò, quy tắc). User turn là phần thay đổi (email). Đuôi file không quyết định, mà là code gửi nội dung vào đâu.
- **Thẻ XML:** tách chỉ dẫn khỏi dữ liệu. Thẻ giúp giảm rủi ro prompt injection nhưng không chặn được hẳn.

## Ba ý cần nhớ
1. Tách rõ chỉ dẫn, ngữ cảnh và dữ liệu.
2. Luôn cho model lối thoát như `null` hoặc `other`.
3. Prompt để giảm lỗi, schema để chặn lỗi.

## File trong bài
| File | Nội dung |
|---|---|
| `prompt.v1.md`, `prompt.v2.md` | Hai phiên bản prompt |
| `schema.json` | Hợp đồng output để code kiểm tra |
| `cases.json`, `cases_new.json` | Email test và đáp án |
| `run.py` | Chạy model và kiểm tra kết quả |
| `results.prompt.v1.json`, `results.prompt.v2.json` | Kết quả gốc |
