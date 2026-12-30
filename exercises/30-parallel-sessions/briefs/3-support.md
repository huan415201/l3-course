# Brief 3: agent hỗ trợ

**Thư mục được sửa:** `exercises/30-parallel-sessions/support/`. **Branch:** `exercise/30-support`.

## Mục tiêu

Khách báo game bị lỗi, agent con tìm trong tài liệu của cửa hàng đúng một mục khớp với lỗi đó, rồi chỉ ra số dòng để code chép.

## Interface

- Tên tool: `find_fix`. Tên trong evidence log: `support`.
- Input: `game`, `symptom` (lỗi khách mô tả) và `already_tried` (những gì khách đã thử, không có thì ghi "không rõ"). Thành một `Ask(game, "fix")`, còn hai field kia là chi tiết thêm.
- File: `find-fix.md`, `support.py` (lớp `SupportReader`), `test_support.py`, `report.md`.

Đây là bản mới của `find_fix` ở `exercises/28-subagents/`. Được đọc và dùng lại ý của bản cũ, nhưng không sửa bản cũ, vì bài đo cũ còn cần nó.

## Tool của agent con

Chỉ `read_guide`, với `max_tool_calls: 2`. Tool này chưa có sẵn trong `Reader.sources`, nên lớp của bạn phải thêm. Tài liệu nằm ở `exercises/28-subagents/guides/`. Hàm trả về nội dung gốc, không tự đánh số dòng, vì `reader.py` đã làm việc đó.

## Ngoài phạm vi của agent này

Không tra đơn hay kho, không đề xuất hoàn tiền. Không tự nghĩ ra cách sửa, và không sửa nội dung tài liệu.

## Test phải có

- Lỗi có trong tài liệu: agent chính nhận đúng các dòng được chỉ, không nhận phần còn lại của tài liệu.
- Tài liệu không có lỗi đó: `not_found`.
- Game không có tài liệu: không bị crash, và agent chính không nhận cách sửa nào.
- Agent con chỉ dòng không có thật, hoặc mở tài liệu của game khác: `failed`.
