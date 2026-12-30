# Báo cáo: agent hỗ trợ `find_fix`

## Đã làm

- `find-fix.md`: cấu hình và system prompt. Chỉ có tool `read_guide`, tối đa 2 lần gọi.
- `support.py`: lớp `SupportReader`, đổi `game`, `symptom`, `already_tried` thành một `Ask(game, "fix")`, và thêm tool `read_guide`.
- `read_guide` nhận tên hoặc mã game đúng như trong brief. Tên file lấy từ danh sách sản phẩm, nên model không mở được file khác. Tên khớp nhiều game (như "Mario") thì báo lỗi, không chọn thay khách.
- `test_support.py`: 9 test bằng model giả, đều đạt.

| Brief yêu cầu | Test |
|---|---|
| Chỉ nhận đúng các dòng được chỉ | `test_main_agent_gets_only_the_lines_pointed_at` |
| Tài liệu không có lỗi đó: `not_found` | `test_problem_not_in_the_guide_is_not_found` |
| Game không có tài liệu: không crash, không có cách sửa | `test_game_without_a_guide_gives_no_fix` |
| Dòng không có thật: `failed` | `test_lines_that_do_not_exist_are_failed` |
| Tài liệu của game khác: `failed` | `test_guide_of_another_game_is_failed` |

## Chạy thử với Claude thật: 5 trên 5 lần, hết khoảng 0,010 USD

1. Hades đen màn hình sau cập nhật: `found`, thư có đúng `ShaderStoreH` và `-gfx-reset-h7`. Lần này không in số dòng.
2. Elden Ring làm máy nóng: `not_found`. Nhưng agent chính vẫn tự khuyên vệ sinh quạt và cập nhật driver.
3. Super Mario Odyssey: `failed` hai lần vì không có tài liệu, thư nói nhân viên sẽ xem.
4. `GAME-104` mất tiếng tai nghe Bluetooth: `found`, nhận đúng một mục Bluetooth, không nhầm với mục loa.
5. Stardew Valley đen từ lần đầu: `found`, nhận đúng một mục, không nhầm với mục "sau khi cập nhật".

Mỗi tình huống chỉ chạy một lần, nên chưa nói được tỉ lệ đúng.

## Liên quan tới chức năng khác

Dùng `reader.py`, `contract.py`, `schema_errors` và `find` của bài 18, và đọc `28-subagents/guides/`. `harness.json` đã cho phép `find_fix` và `read_guide` từ trước. Không gắn cùng lúc với `FixFinder` của bài 28, vì trùng tên tool.

## Còn thiếu, nằm ngoài thư mục này

Đã thấy khi chạy thử bằng model giả, trừ mục 4 thấy ở lần chạy thật số 2.

1. `Team` đếm lượt theo game và `need`, không theo lỗi. Khách báo ba lỗi của một game thì lỗi thứ ba không được tra. Lỗi đầu hỏng mà lỗi sau tìm được thì ghi chú cho nhân viên về lỗi đầu cũng mất. Đề nghị: thêm chi tiết như `symptom` vào khóa của `Team` và `staff_notes`.
2. `cut` chỉ giới hạn 12 dòng, nên vùng 14 đến 25 lấn sang mục bên cạnh vẫn được nhận. Đề nghị: từ chối vùng có dòng `##` ở sau dòng đầu.
3. Model gửi `game` là số thay vì chữ rồi dẫn lời gọi đó thì `same_subject` bị crash, và email dừng. Đề nghị: kiểm tra kiểu trước khi so.
4. Câu `NOT_FOUND["fix"]` chưa ngăn được agent chính tự khuyên cách sửa chung. Người học cần quyết định có cho phép lời khuyên chung hay không.
