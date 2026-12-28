# Trace schema

Mỗi lần xử lý một email là một trace trên LangSmith, project `game-shop-agent`. Trace là một cây các run, gốc là `handle_email`.

## Bốn câu hỏi trace phải trả lời

| Câu hỏi | Xem ở đâu |
|---|---|
| Đã làm gì? | Các run `llm` và `tool` theo thứ tự, gồm cả bước của subagent |
| Vì sao dừng? | `events` trong output của run gốc, dòng cuối có `type` là `end` |
| Tốn bao nhiêu? | Token, tiền ước tính và thời gian của từng run |
| Chạy bằng phiên bản nào? | Metadata của mọi run |

## Run gốc `handle_email`

| Field | Ý nghĩa |
|---|---|
| input `email_id` | Mã email. Email gốc chỉ xem được trong database |
| output `answer` | Thư trả lời, hoặc trống nếu chuyển cho nhân viên |
| output `needs_staff` | Những điều nhân viên cần biết |
| output `events` | Các sự kiện do code của mình ghi, xem bảng dưới |

## Metadata

| Field | Ý nghĩa |
|---|---|
| `email_id` | Để tìm mọi run của một email |
| `commit` | Mã commit của code đã chạy |
| `uncommitted` | `true` nếu có thay đổi chưa commit. Khi đó `commit` không cho biết đúng code đã chạy |
| `system_prompt`, `plan_prompt`, `replan_prompt` | Tên phiên bản và mã hash của prompt |
| `harness`, `fix_finder` | Mã hash của file quyền và của subagent definition |

Tên model, `max_tokens` và `timeout` nằm trong từng run `llm`.

## Sự kiện của mình (`events`)

| `type` | Ghi khi nào | Field chính |
|---|---|---|
| `start` | Bắt đầu xử lý | `email_id`, `time` |
| `checkpoint` | Xem có lần chạy dở không | `found`, `changed_tools` |
| `plan` | Lập plan xong | `tools`, `usd`, `seconds` |
| `gate` | Kiểm tra các việc trước khi cho kết thúc | `statuses` |
| `replan` | Viết lại việc chưa xong | `changed` |
| `letter_check` | Thư có thẻ, phải viết lại | `problem` |
| `context` | Vượt mức cảnh báo context | `action`, `input_tokens` |
| `tool` | Chỉ khi tool bị chặn hoặc lỗi | `name`, `status`, `blocked_by` |
| `model` | Chỉ khi gọi model bị lỗi | `error` |
| `input_guardrail` | Email có dấu hiệu tấn công | `signs` |
| `end` | Kết thúc | `result`, `reasons`, `usd`, `seconds` |

## Dữ liệu được che

- Địa chỉ email, dãy 12 đến 19 chữ số, và tên người dùng trong đường dẫn file được thay bằng nhãn trước khi rời khỏi máy.
- Tên người, địa chỉ nhà và chuyện riêng viết trong câu **không** được che. Vì vậy schema này chỉ dùng cho email giả. Có khách thật thì phải ẩn toàn bộ input và output.
