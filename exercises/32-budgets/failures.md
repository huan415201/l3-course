# Gọi lại, circuit breaker và các lỗi cố ý tạo ra

Người học chốt ngày 2027-01-01, trước khi viết code. Các con số nằm trong `failures.json`.

## Quy định

| Quy định | Mức | Lý do |
|---|---|---|
| Ai được gọi lại | Chỉ code của ta. SDK không gọi lại (`max_retries=0`) | Chỉ code của ta biết email còn bao nhiêu giây, bao nhiêu tiền |
| Lượt gọi lại | 1 cho cả email, bước nào cần trước thì dùng trước | Email nhiều việc cần khoảng 8 lần gọi model, thêm 1 lần là 12,5%. Đề cho phép 10 đến 20% |
| Circuit breaker mở khi | 3 lỗi tạm thời liên tiếp, tính chung cho mọi email | Một lỗi lẻ chưa đủ để kết luận API hỏng |
| Thời gian nghỉ | 30 giây, rồi cho một lời gọi đi thử | Ước lượng, chưa có số đo |

| Tình huống | Gọi lại? |
|---|---|
| Server quá tải, mất kết nối | Có, nếu còn lượt, còn thời gian và còn tiền |
| Key không hợp lệ | Không, vì vài giây sau key vẫn sai |
| `not_found` | Không, vì đây là kết quả chứ không phải lỗi |

Bổ sung sau khi viết code: API báo phải chờ bao lâu (`retry-after`) thì chờ đúng như vậy. Thời gian chờ dài hơn phần còn lại của email thì không gọi lại. Yêu cầu này có sẵn trong `docs/design.md` nhưng bị sót ở bảng trên.

## Lỗi cố ý tạo ra và kết quả phải có

| Số | Lỗi | Kết quả phải có |
|---|---|---|
| 1 | Một worker mất kết nối một lần | Gọi lại một lần, thư đầy đủ |
| 2 | Một worker mất kết nối mãi | Gọi lại một lần, thư thiếu một phần và nêu tên phần thiếu |
| 3 | Hai worker cùng mất kết nối một lần | Một worker được gọi lại, việc của worker kia thành `failed`, thư thiếu một phần |
| 4 | Key không hợp lệ | Không gọi lại, chuyển cho nhân viên |
| 5 | Worker trả về báo cáo sai dạng | Không gọi lại, việc đó thành `failed` |
| 6 | Bước viết thư hỏng, không còn lượt | Nhân viên nhận email kèm kết quả đã tra được |
| 7 | API hỏng hẳn, nhiều email tới | Sau 3 lỗi thì các email sau không gọi API nữa |
| 8 | API chạy lại sau 30 giây | Một lời gọi đi thử thành công, rồi hoạt động bình thường |
