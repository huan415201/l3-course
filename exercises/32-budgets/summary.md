# Bài 32: budget, fallback và xử lý khi hỏng (O02)

**Yêu cầu:** đặt giới hạn về thời gian, số bước, token, tiền và số worker chạy cùng lúc cho cả một email, và định trước cách xử lý khi chạm từng giới hạn. Khi một worker hỏng, hệ thống vẫn phải trả về phần còn lại.

**Kết quả chính:** mọi bước dùng chung một bộ đếm. Chạm giới hạn thì hệ thống vẫn trả về phần đã làm được, có nêu tên phần thiếu. Mỗi cấu hình mới chạy một lần, nên đây là chạy thử, **không phải phép đo**.

## Các từ cần biết

- **Budget:** mức tối đa mà cả một lần xử lý email được dùng.
- **Fallback:** cách xử lý đã định trước khi chạm giới hạn.
- **Reserve:** phần budget để dành cho một bước bắt buộc ở sau.
- **Retry ownership:** quy định chỉ một tầng được quyền gọi lại trên mỗi đường gọi.
- **Retry budget:** số lần gọi lại tối đa của cả email.
- **Circuit breaker:** phần code tạm ngừng gọi một dịch vụ khi dịch vụ đó hỏng liên tiếp.
- **Failure injection:** cố ý tạo ra lỗi để xem hệ thống xử lý thế nào.
- **Partial result:** kết quả chưa đủ, nhưng nói rõ thiếu phần nào.

## Từng bước

### 1. Vì sao cần giới hạn chung
- **Mình tính đúng:** 9 lần giao việc, 3 worker cùng lúc, mỗi lần 8 giây thì mất khoảng 24 giây. Từng worker không vượt giới hạn, nhưng cả email vượt 20 giây.

### 2. Các con số
- **Mình chọn** để dành 8 giây cho bước viết thư, vì thư thiếu một phần vẫn có ích hơn không có thư.
- **Mình đồng ý** với bảng trong `budgets.md`. Bảng được commit trước khi viết code, và code đọc trực tiếp từ `budgets.json`.

### 3. Fallback lùi từng bước
1. `complete`: thư trả lời đủ.
2. `partial`: thư thiếu một phần, code nêu tên phần thiếu.
3. `needs_staff`: không có thư, nhân viên nhận email kèm những kết quả đã tra được.

### 4. Lỗi tìm được khi chạy với Claude thật
- Lần đầu, worker được gọi tool dù phần còn lại không đủ cho bước báo cáo. Kết quả là 7 lần gọi tool đã chạy nhưng không giữ được kết quả nào, và ở cấu hình thật thì việc sửa Hades cũng bị hỏng.
- Test bằng model giả lúc đó vẫn đạt, vì chưa test nào kiểm tra điều này.
- Cách sửa: chỉ cho worker gọi tool khi còn đủ chỗ cho cả bước báo cáo. Không đủ thì phải báo cáo ngay, hoặc không bắt đầu. Các con số trong bảng không đổi.
- Trace của lần đầu vẫn được giữ ở `first-try-traces.md`.

### 5. Gọi lại và circuit breaker (phần 2)
- **Mình tính đúng:** code gọi 4 lần, mỗi lần SDK gọi 3 lần thì tối đa là 12 lời gọi. Mình chọn để code giữ quyền gọi lại. Lý do đầy đủ là SDK không biết email còn bao nhiêu thời gian và tiền.
- **Mình chọn** cả email có 1 lượt gọi lại, bước nào cần trước thì dùng trước.
- **Mình phân loại đúng:** server quá tải và mất kết nối thì gọi lại. Key sai và `not_found` thì không.
- **Mình trả lời đúng** rằng bộ đếm của circuit breaker không được về 0 ở mỗi email, vì nó theo dõi API chứ không theo dõi một email.
- Quy định và kết quả phải có nằm trong `failures.md`, được commit trước khi viết code.
- Code thêm bốn chi tiết ngoài bảng: chờ đúng thời gian API yêu cầu (`retry-after`), câu trả lời bị cắt rồi gọi lại cũng tính vào lượt chung, breaker đã mở thì không gọi lại nữa, và hết giờ vì email chỉ còn dưới 8 giây thì không tính là lỗi của API.

## Kết quả chạy thử

### Chạm từng giới hạn

Cùng một email giả có 8 việc, đã dùng ở các bài trước. Mỗi lần hạ một giới hạn.

| Cấu hình | Trạng thái | Việc làm được | Thời gian | Tiền |
|---|---|---|---|---|
| Cấu hình thật | `complete` | 8 trên 8 | 16,78 giây | 0,004174 USD |
| Thời gian 17,5 giây | `partial` | 2 trên 8 | 15,47 giây | 0,003443 USD |
| Thời gian 16 giây | `needs_staff` | 0 trên 8 | 8,08 giây | 0,001669 USD |
| Tiền 0,004 USD | `partial` | 6 trên 8 | 12,93 giây | 0,002462 USD |
| Token 22.000 | `partial` | 1 trên 8 | 12,44 giây | 0,001939 USD |
| Gọi tool 4 lần | `partial` | 4 trên 8 | 16,80 giây | 0,00383 USD |

Số worker cùng lúc được kiểm tra bằng test với model giả, không có dòng riêng trong bảng.

Các mức hạ thấp được chỉnh sau lần chạy đầu để thấy được fallback: thời gian từ 14 lên 16 rồi thêm 17,5 giây, tiền từ 0,0032 lên 0,004 USD. Cấu hình thật không bị chỉnh.

### Cố ý tạo ra lỗi

Cả 8 lỗi trong `failures.md` được thử bằng model giả và đều cho kết quả đúng như đã ghi trước. Năm lỗi được thử thêm với Claude thật, trên một email ba yêu cầu:

| Lỗi | Kết quả | Thời gian |
|---|---|---|
| 1. Một worker mất kết nối một lần | Gọi lại một lần, `complete` | 14,1 giây |
| 2. Một worker mất kết nối mãi | Gọi lại một lần, `partial`, thư nêu tên phần thiếu | 10,61 giây |
| 4. Key sai | Không gọi lại, `needs_staff` | 0,28 giây |
| 7. API hỏng hẳn, ba email | `needs_staff` cả ba. Email thứ ba không gọi API | 5,33, rồi 2,03, rồi 0 giây |
| 8. API chạy lại sau 30 giây | Lời gọi đi thử thành công, `complete` | 9,48 giây |

Lỗi 1 và 2 do code tạo ra. Lỗi 4 dùng key sai thật, còn lỗi 7 gọi tới một địa chỉ không có server.

## Điều chưa chắc chắn

- Mức 3 lỗi và 30 giây của circuit breaker là ước lượng, chưa có số đo. Ba worker cùng mất mạng là đủ để ngắt ngay trong một email.
- Circuit breaker nằm trong bộ nhớ của chương trình. Tắt rồi bật lại, hoặc chạy nhiều chương trình cùng lúc, thì không biết chung tình trạng của API.
- Email đi đường một agent cũng chỉ được dùng lượt gọi lại còn lại, và bước lập danh sách của nó vẫn qua circuit breaker. Nhưng lỗi xảy ra trong lúc một agent chạy thì chưa được circuit breaker đếm.
- Mức 12,5% tính trên 8 lần gọi. Email ít việc gọi ít lần hơn, nên một lần gọi lại chiếm hơn 20%.

- Email 8 việc nằm sát giới hạn. Ở cấu hình thật, có worker đã phải báo cáo sớm vì phần tiền còn lại ít, dù lần này vẫn đủ kết quả. Lần chạy khác có thể ra `partial`.
- Bước lập danh sách mất 5,9 đến 6,6 giây ở email này, nên worker chỉ còn khoảng 6 giây.
- Mức giữ chỗ cho một lần gọi worker, 0,0005 USD và 5.500 token, là ước lượng. Có lần gọi thật tốn 0,000646 USD và 5.609 token, nên worker vẫn có thể lấn một chút vào phần để dành.
- Tiền và token chỉ biết sau khi gọi xong. Lần gọi bị ngắt giữa chừng không báo số token, nên số thật có thể cao hơn số ghi lại.
- Giới hạn token chỉ áp dụng cho đường orchestrator. Đường một agent vẫn dùng giới hạn cũ về thời gian, tiền và số lần gọi tool.
- Trong các trace, có email đã trả lời đủ mà vẫn có ghi chú "Email đã chạm giới hạn". Ghi chú này chỉ có nghĩa là worker phải báo cáo sớm, nên sau đó code chỉ ghi khi có việc bị hỏng.

## Bài học

- Giới hạn riêng của từng worker không bảo vệ được cả email.
- Để dành cho bước cuối thôi chưa đủ. Mỗi worker cũng cần đủ phần để báo cáo việc mình đã làm.
- Fallback dành cho phần đã hỏng, retry dành cho lỗi ngắn, circuit breaker dành cho sự cố kéo dài.
- Test với model giả chỉ bắt được lỗi mà mình đã nghĩ tới. Vì vậy vẫn cần chạy thử với model thật.

## Các file trong bài

- `budgets.md`, `budgets.json`: bảng giới hạn và fallback.
- `budget.py`: bộ đếm chung và các fallback.
- `budget-traces.md`, `traces/`: kết quả khi chạm từng giới hạn. `first-try-traces.md`, `traces-first-try/`: lần chạy trước khi sửa lỗi.
- `run_budgets.py`: chạy lại với Claude thật.
- `failures.md`, `failures.json`: quy định gọi lại, circuit breaker và kết quả phải có của từng lỗi.
- `failures.py`: circuit breaker. Phần gọi lại nằm trong `budget.py`.
- `run_failures.py`, `failure-traces.md`, `traces-failures/`: cố ý tạo ra lỗi khi chạy với Claude thật.
- `test_budget.py`, `test_failures.py`: 16 và 20 test bằng model giả, không gọi API.
