# Failure taxonomy

Mỗi lỗi có một nhãn nơi sai đầu tiên, dùng để đếm, và một nhãn triệu chứng. Người học chọn cách ghi này. Từng lỗi kèm bằng chứng nằm ở `failures.json`.

Nguồn: 351 lần chạy đã đo từ bài 22 đến 28, trong đó 21 lần không đạt.

## Các nhóm

| Nơi sai đầu tiên | Định nghĩa | Số lần |
|---|---|---|
| Model viết thư | Dữ liệu và plan đều đúng, nhưng thư viết sai | 8 |
| Chương trình chấm | Agent làm đúng, còn đáp án hoặc cách chấm sai | 6 |
| Quản lý context | Thông tin cần thiết không còn trong context | 4 |
| Plan | Việc trong plan thiếu hoặc không thể hoàn thành | 2 |
| Subagent | Sai trong lúc subagent làm hoặc trao đổi với agent chính | 1 |
| Chưa rõ | Không đủ bằng chứng để chọn nhóm | 0 |

## Theo triệu chứng

| Triệu chứng | Số lần | Nơi sai đầu tiên |
|---|---|---|
| Thư đúng nhưng bị chấm hỏng | 6 | Chương trình chấm |
| Thư có lời nội bộ | 6 | Model viết thư |
| Thư thiếu thông tin | 4 | Quản lý context |
| Không có thư | 2 | Plan |
| Thư nói sai việc đã làm | 1 | Model viết thư |
| Thư chép lại số thẻ | 1 | Model viết thư |
| Thư báo chưa tìm được cách sửa | 1 | Subagent |

## Điều rút ra

- Sáu trên 21 lần là lỗi của chương trình chấm. Điểm tụt thì phải đọc thư và trace trước khi sửa agent.
- Còn một lỗi chưa sửa: thư nói "đã ghi nhận" dù không lưu gì.
- Lỗi mất giới hạn khi lập plan không nằm trong bảng, vì nó chưa làm hỏng lần chạy nào. Xem `root-cause.md`.

## Giới hạn

- **21/351 không phải là tỷ lệ lỗi của agent.** Số này gộp nhiều phiên bản và nhiều bài đo khác nhau, có cả bản thử đã bỏ.
- Chỉ gồm lỗi mà chương trình chấm báo. Thư sai mà vẫn được chấm đạt thì không có ở đây.
- Claude gán nhãn sau khi đọc thư và kết quả đo. Các lần chạy cũ không có trace trên LangSmith để đối chiếu.
