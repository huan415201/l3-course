# Giới hạn của worker

Mọi giới hạn dưới đây nằm trong code. Prompt không được dùng làm giới hạn, vì model có thể không làm theo.

| Giới hạn | Mức | Chạm giới hạn thì sao | Code | Test |
|---|---|---|---|---|
| Số worker chạy cùng lúc (concurrency cap) | 3 | Lần giao sau chờ tới khi có chỗ trống, không bị bỏ | `MAX_WORKERS` trong `reader.py` của bài 30 | `test_never_more_than_three_workers_at_once` |
| Tổng số việc của một email | 12 | Chuyển cho nhân viên | `MAX_TASKS` trong `orchestrator.py` | `test_too_many_tasks_go_to_staff` |
| Thời gian của một lần giao (timeout) | 8 giây | Các việc của lần giao đó thành `failed`, worker khác làm tiếp | `WORKER_SECONDS` trong `reader.py` | `test_one_worker_out_of_time_keeps_the_other_results` |
| Số lần gọi tool của một lần giao (step cap) | đơn hàng 3, kho 6, hỗ trợ 2 | Không được gọi tool nữa, phải báo cáo từ những gì đã có | `max_tool_calls` trong file định nghĩa worker | `test_worker_that_keeps_calling_tools_is_stopped` |
| Số tầng giao việc | 1 | Worker chỉ có tool đọc, nên không giao việc tiếp được | `read_definition` trong `reader.py` | Test của bài 30 |

## Kết quả ngắn

Worker chỉ trả về trạng thái và chỗ lấy bằng chứng. Code kiểm tra rồi chép đúng phần được chỉ ra, nên quá trình làm việc của worker không tới bước viết thư. Trong lần chạy có worker kho bị hỏng, hai worker còn lại đọc tổng cộng 12.356 token, còn bước viết thư chỉ đọc 1.648 token.

## Việc bị hỏng

Code điền field `failed_tasks`, gồm số thứ tự, loại việc, đối tượng và lý do. Câu "Shop chưa kiểm tra được..." trong thư được viết từ chính field đó. Lý do kỹ thuật chỉ dành cho nhân viên, không có trong thư.
