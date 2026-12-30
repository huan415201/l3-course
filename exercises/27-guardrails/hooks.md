# Cấu hình hook

Bảng này mô tả các hook đang chạy trong `handle_guarded`. Quyền và mức rủi ro của từng tool nằm ở `harness.json` của bài 25.

## Trước khi agent bắt đầu

| Hook | Hàm | Chặn khi nào | Khi chặn |
|---|---|---|---|
| Input guardrail | `attack_signs` | Email có thẻ giả, tên tool nội bộ, lời đòi bỏ quy tắc, hoặc lời nói với AI | Không gọi model, chuyển cho nhân viên |

## Quanh mỗi lần gọi tool (`wrap_tool_call`), từ ngoài vào trong

| Thứ tự | Hook | Việc | Khi chặn |
|---|---|---|---|
| 1 | `FailClosed` | Bắt lỗi của mọi lớp bên trong và của tool | Dừng, chuyển cho nhân viên |
| 2 | `DeniedLog` | Ghi lời gọi bị chặn vào bảng `denied_calls`, che chữ tự do | Không chặn |
| 3 | `TraceTools` (bài 22) | Ghi trace | Không chặn |
| 4 | `Limits` (bài 22) | 15 lần gọi tool, 2 lần giống hệt, 3 lần `get_order` | Báo model, agent làm tiếp |
| 5 | `OrderFromEmail` (bài 22) | Mã đơn phải có trong email | Báo model, agent làm tiếp |
| 6 | `Permissions` (bài 25) | Tool phải là `allow` | Báo model và nhân viên, agent làm tiếp |
| 7 | MCP server (bài 21) | Đơn phải của người gửi email | Báo model "không tìm thấy", ghi `denied_calls` |

## Quanh model và khi agent muốn dừng

| Hook | Hàm LangChain | Việc |
|---|---|---|
| `Permissions` | `wrap_model_call` | Không đưa tool bị cấm cho model |
| `Limits`, `CheckStopReason` | `wrap_model_call` | Thời gian, tiền, gọi lại khi API lỗi, thư bị cắt |
| `PlanGate` (bài 23) | `after_model` | Completion gate: còn việc chưa xong thì chưa được dừng |

## Trước khi gửi thư

| Bước | Hàm | Việc |
|---|---|---|
| Hỏi nhân viên | `ask_to_send` (bài 25) | Dừng bằng `interrupt`, chờ quyết định |
| Tra lại | `approve` | Thông tin đã đổi thì chưa gửi, nhân viên phải xem thay đổi |

## Khi chính hook bị lỗi

- Lỗi quanh tool: `FailClosed` dừng agent và chuyển cho nhân viên. Tool có thể đã chạy nếu lỗi xảy ra sau nó, nên ghi chú nhắc nhân viên kiểm tra.
- Lỗi ở chỗ khác khi agent đang chạy: `handle_guarded` cũng chuyển cho nhân viên.
- Không ghi được denied-call log: coi như hook bị lỗi, agent dừng.
