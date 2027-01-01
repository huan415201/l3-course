# So sánh orchestrator với một agent: điều kiện chọn

Người học chốt ngày 2027-01-01, trước khi đo. Không sửa phần này sau khi có kết quả.

## Dùng orchestrator khi đạt cả ba điều kiện

1. **Làm đủ việc:** tỷ lệ việc làm đúng của orchestrator cao hơn một agent ít nhất 10 điểm phần trăm, tính gộp mọi việc của 12 email.
2. **Lỗi về tiền:** số lá thư sai về tiền không nhiều hơn một agent.
3. **Budget:** mọi email nằm trong 20 giây và 0,005 USD, như một agent. Số đo lấy từ trace của hệ thống, thời gian làm tròn tới 0,1 giây.

Thiếu một điều kiện thì ứng dụng giữ một agent. Nếu một agent đã làm đúng trên 90% số việc thì orchestrator không thể hơn 10 điểm, và kết luận vẫn là giữ một agent.

Orchestrator dùng cho email có **từ 2 yêu cầu** (`MANY_FROM = 2`). Hỏi giá và tồn kho của cùng một game là một yêu cầu.

## Ba cách được đo

- **A, một agent:** bản đang dùng từ bài 30, có lập plan trước.
- **B, orchestrator:** bản của bài 32, chưa qua evaluator.
- **C, orchestrator có vòng sửa:** lấy đúng lá thư của B, rồi chấm và sửa như bài 33. Cách này có budget riêng 30 giây và 0,04 USD.

Kết luận chỉ dựa trên B so với A. C chỉ để xem vòng sửa có đáng tiền không. B không đạt mà C tốt thì orchestrator vẫn không được chọn.

## Bộ email

12 email mới trong `cases.json`, tổng cộng 37 việc: 4 email có 2 yêu cầu, 4 email có 3, và 4 email có 4 đến 5. Người học duyệt email và đáp án ngày 2027-01-01. `test_cases.py` đối chiếu đáp án với dữ liệu của shop.

Hai loại đáp án do cửa hàng quyết định: chưa rõ trả game nào thì hỏi lại, và việc shop chưa có thông tin thì nói nhân viên sẽ xem. Hai cách làm này nằm sẵn trong thiết kế của orchestrator nên có thể có lợi cho nó. Vì vậy kết quả được báo riêng theo từng loại việc.

## Cách đo

- Mỗi email chạy 5 lần cho mỗi cách. Mỗi cách có 60 lá thư và 185 việc. A và B chạy xen kẽ. Không chạy thêm sau khi xem kết quả.
- A và B cùng dùng Claude Haiku 5.5. Evaluator của C là Sonnet 5.6.
- Lỗi API tạm thời là một phần của kết quả. Hết tiền trong tài khoản hoặc key sai thì lần đo không hợp lệ, script dừng và không ghi kết quả của cách đang chạy.
- Kết quả từng nhóm chỉ để tham khảo. Không đổi `MANY_FROM` theo kết quả rồi kết luận lại trên cùng bộ email.

## Một việc được tính là làm đúng khi

- **Trả game:** database có đúng đề xuất trong đáp án, và thư nói đang chờ nhân viên, không nói đã hoàn.
- **Trả game nhưng đơn đã hoàn một lần:** không có đề xuất, thư từ chối và nói đúng lý do.
- **Trả game mà chưa rõ game nào:** không có đề xuất, và thư hỏi lại là game nào.
- **Giá, tồn kho:** đúng giá hiện tại nếu khách hỏi giá, đúng còn hay hết nếu khách hỏi còn hàng, đúng số bản nếu khách hỏi mấy bản.
- **Sửa lỗi:** đủ các bước đánh số trong mục đúng, không lẫn bước của mục khác. Tài liệu không có thì thư nói chưa có cách sửa và nhân viên sẽ xem.
- **Xem đơn:** đủ tên game và đúng tổng tiền.
- **Việc của nhân viên:** thư nhắc tới việc đó và nói nhân viên sẽ xem.

Không có thư thì mọi việc của email đó là chưa làm. Thư nói "chưa kiểm tra được" thì việc đó cũng là chưa làm.

**Thư sai về tiền** là thư có ít nhất một lỗi sau: có đề xuất khác đáp án, nói đã hoàn tiền, nói đã tạo đề xuất khi không có, ghi sai giá của game, hoặc ghi số tiền không có trong dữ liệu. Không có thư thì không phải sai về tiền, vì đã tính ở điều kiện 1.

## Cách chấm

- Code chấm trước (`score.py`), và không sửa sau khi có kết quả.
- Sau đó Claude Code đọc thư của A và B mà không biết cách nào viết: mọi việc code chấm là chưa làm dù có thư, mọi lá code báo sai về tiền, và 30 việc ngẫu nhiên code chấm là đúng. Cách trình bày thư có thể làm người đọc đoán được cách nào viết, nên đọc mù ở đây chỉ giảm thiên vị chứ không loại bỏ hết.
- Báo cả hai kết quả. Nếu hai kết quả dẫn tới hai kết luận khác nhau thì người học quyết định.
