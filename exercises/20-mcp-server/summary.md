# Bài 20: MCP server của cửa hàng (T02)

**Yêu cầu:** cấu hình một MCP server, giải thích được host, client, server, các cách kết nối và các primitives. Nộp cấu hình và tin nhắn thật giữa client và server.

**Tình huống:** tool của bài 18 chỉ `host.py` dùng được. Nhân viên muốn tra đơn ngay trong Claude Code.

**Kết quả chính:** server `game-shop` có ba tool đọc, một resource và một prompt. Claude Code dùng được server qua cấu hình `.mcp.json` do mình tự viết. 8 test qua.

## Từng bước

### 1. Ba vai trong MCP
- **Host** là ứng dụng chứa model (Claude Code). **Server** cung cấp tool. **Client** nằm trong host, mỗi client nối với một server.
- **Mình nghĩ ban đầu** là client chạy `get_order`. Đúng ra server chạy, client chỉ chuyển yêu cầu.

### 2. Server lạ
- Người viết server đưa được chữ vào cho model đọc, qua `description`. Một server thời tiết có thể dặn model gửi kèm thông tin đơn hàng.
- Chặn ở hai chỗ: xem kỹ trước khi gắn, và host chỉ cho chạy tool đã duyệt.

### 3. Chọn tool cho bản đầu
- **Mình chọn** chỉ đưa ra ba tool đọc: `get_order`, `check_stock`, `check_sale`.
- **Mình nghĩ ban đầu** là dặn model gửi kèm email khi gọi `propose_refund`. Nhưng khi đó model tự điền cả câu trích lẫn email để so, nên kiểm tra mất ý nghĩa. Dữ liệu để kiểm tra model phải đến từ nơi model không điền được.

### 4. Tin nhắn giữa client và server
- Theo khuôn JSON-RPC 2.0: `id`, `method`, `params`, rồi `result` có cùng `id`.
- Trình tự: chào hỏi và báo khả năng, `tools/list`, `tools/call`.
- Client gọi `propose_refund` thì server từ chối, dù tool này không có trong danh sách. Danh sách chỉ để giới thiệu, không phải để chặn.

### 5. Tool, resource, prompt
- Khác nhau ở **ai quyết định dùng**: model (tool), ứng dụng hoặc người dùng (resource), người dùng (prompt).
- **Mình chọn** trang chính sách hoàn tiền là resource, mẫu thư xin lỗi là prompt.
- **Mình chọn** trang chính sách có cả quy tắc hệ thống chưa kiểm tra, và ghi rõ phần đó.

### 6. Cách kết nối
- **stdio:** host chạy server như chương trình con trên cùng máy. Hợp với một người dùng.
- **Streamable HTTP:** server chạy ở một nơi, nhiều người dùng chung. Khi đó phải biết ai đang gọi. Tên do người gọi tự điền thì giả được, nên phải đăng nhập và kiểm tra token.

### 7. Server nhờ lại client
- Elicitation (hỏi người dùng), sampling (nhờ model của host), roots (hỏi thư mục).
- Sampling và roots đã deprecated từ phiên bản 2026-07-28. Thay bằng gọi thẳng API của model, và ghi thư mục trong cấu hình hoặc field của tool.
- Claude Code khai báo elicitation và roots, không khai báo sampling (`trace.claude-code.jsonl`).

## Khi nào cần MCP

- **Cần:** nhiều ứng dụng cùng dùng một bộ tool, hoặc muốn gắn tool vào ứng dụng có sẵn như Claude Code.
- **Không cần:** chỉ một ứng dụng do mình viết dùng các tool đó. Gọi thẳng code thì đơn giản hơn.
- Có một nơi lưu dữ liệu chung là việc của database hoặc server chung. MCP qua stdio không tự giải quyết việc này.

## Phần làm thêm cho T01

`exercises/18-tool-schemas/check_tool_choice.py`: Sonnet 5.5 trả lỗi 400 khi ép gọi tool bằng `any` hoặc `tool`, và chạy bình thường với `auto`, `none`. Năm email của bài 18 chạy qua host với Sonnet 5.5, mỗi email một lượt, đều đúng. Mẫu này chỉ để xem có chạy được không.

## Giới hạn

- Mới chạy thật qua stdio. Streamable HTTP mới chỉ tìm hiểu, chưa chạy.
- Server chưa kiểm tra ai được xem đơn nào. Ai kết nối được thì xem được mọi đơn. Phần này làm ở T03.
- Server dùng `store.json`, chưa có database.
- `readOnlyHint` chỉ là lời khai của server, host không nên coi là bảo đảm.
- Claude Code mới được thử vài câu hỏi, chưa đo tỉ lệ chọn đúng tool qua MCP.
- Chưa dùng elicitation trong server.
- `trace.py` ghi toàn bộ nội dung tin nhắn, nên chỉ dùng với dữ liệu giả.

## File trong bài

- `.mcp.json` ở gốc repo: cấu hình cho Claude Code.
- `server.py`, `tools.json`: server và mô tả ba tool. Code kiểm tra vẫn ở `exercises/18-tool-schemas/tools.py`.
- `refund-policy.md`, `late-delivery-letter.md`: nội dung của resource và prompt.
- `demo_client.py`: client không có model, `py -B -X utf8 demo_client.py <file log> legacy`.
- `trace.py`: đứng giữa để ghi tin nhắn.
- `trace.legacy.jsonl`, `trace.auto.jsonl`, `trace.claude-code.jsonl`: tin nhắn thật, theo cách chào hỏi cũ, cách mới, và từ Claude Code.
- `test_server.py`: 8 test, không gọi model. Cần `py -m pip install -r requirements.txt`.
