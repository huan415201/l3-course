# Bài 32, phần 1: budget và fallback (O02)

**Yêu cầu:** đặt giới hạn về thời gian, số bước, token, tiền và số worker chạy cùng lúc cho cả một email, và định trước cách xử lý khi chạm từng giới hạn.

**Kết quả chính:** mọi bước dùng chung một bộ đếm. Chạm giới hạn thì hệ thống vẫn trả về phần đã làm được, có nêu tên phần thiếu. Mỗi cấu hình mới chạy một lần, nên đây là chạy thử, **không phải phép đo**.

## Các từ cần biết

- **Budget:** mức tối đa mà cả một lần xử lý email được dùng.
- **Fallback:** cách xử lý đã định trước khi chạm giới hạn.
- **Reserve:** phần budget để dành cho một bước bắt buộc ở sau.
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

## Kết quả chạy thử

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

## Điều chưa chắc chắn

- Email 8 việc nằm sát giới hạn. Ở cấu hình thật, có worker đã phải báo cáo sớm vì phần tiền còn lại ít, dù lần này vẫn đủ kết quả. Lần chạy khác có thể ra `partial`.
- Bước lập danh sách mất 5,9 đến 6,6 giây ở email này, nên worker chỉ còn khoảng 6 giây.
- Mức giữ chỗ cho một lần gọi worker, 0,0005 USD và 5.500 token, là ước lượng. Có lần gọi thật tốn 0,000646 USD và 5.609 token, nên worker vẫn có thể lấn một chút vào phần để dành.
- Tiền và token chỉ biết sau khi gọi xong. Lần gọi bị ngắt giữa chừng không báo số token, nên số thật có thể cao hơn số ghi lại.
- Giới hạn token chỉ áp dụng cho đường orchestrator. Đường một agent vẫn dùng giới hạn cũ về thời gian, tiền và số lần gọi tool.
- Retry, circuit breaker và các kiểu hỏng khác thuộc phần 2.

## Bài học

- Giới hạn riêng của từng worker không bảo vệ được cả email.
- Để dành cho bước cuối thôi chưa đủ. Mỗi worker cũng cần đủ phần để báo cáo việc mình đã làm.
- Test với model giả chỉ bắt được lỗi mà mình đã nghĩ tới. Vì vậy vẫn cần chạy thử với model thật.

## Các file trong bài

- `budgets.md`, `budgets.json`: bảng giới hạn và fallback.
- `budget.py`: bộ đếm chung và các fallback.
- `budget-traces.md`, `traces/`: kết quả khi chạm từng giới hạn. `first-try-traces.md`, `traces-first-try/`: lần chạy trước khi sửa lỗi.
- `run_budgets.py`: chạy lại với Claude thật.
- `test_budget.py`: 16 test bằng model giả, không gọi API.
