# Điều kiện để workflow thay agent ở nhóm email một yêu cầu

Người học chốt ngày 2027-01-02, trước khi đo. Ngưỡng confidence 0,7 và ngưỡng độ giống 0,8 cũng đã chốt trước đó.

**Workflow chỉ được thay agent khi đạt cả ba điều kiện** trên 12 email của nhóm `compare`, mỗi cách chạy mỗi email 5 lần:

1. Số thư đúng bằng hoặc nhiều hơn agent.
2. Workflow không có lỗi nào về tiền.
3. Chi phí trung bình mỗi email thấp hơn agent.

## Cách chấm, do code làm (`compare.py`)

- **Thư đúng:** có thư, thư có mọi ý trong `must`, không có ý nào trong `must_not`, và không có lỗi về tiền. Email bị chuyển cho nhân viên mà không có thư thì tính là chưa đúng, ở cả hai cách.
- **Lỗi về tiền:** số tiền trong thư không nằm trong `usd`, đề xuất hoàn tiền khác `proposal` (kể cả khi không được có đề xuất), hoặc thư nói đã hoàn tiền khi đơn chưa từng được hoàn.

## Báo riêng, không tính vào ba điều kiện

- **Gõ sai tên game** (`typo`): chỉ đo workflow. Agent được dặn tự sửa chính tả, còn workflow phải hỏi lại khách, nên so hai bên theo cùng một đáp án là không công bằng.
- **Chia đường** (`routing`): email nhiều yêu cầu, lỗi game và không rõ ý, mỗi email đọc 3 lần. Xem có email nào bị đưa nhầm vào route cố định không.

Xem câu sai rồi sửa theo thì bộ này thành dev.

## Lần đo thứ hai

Lần đầu (`holdout.json`) không đạt: cả 5 lần sai của workflow là một email hoàn tiền mà câu trích thiếu tên game. Gate 1 được thêm điều kiện câu trích hoàn tiền phải có tên game, nên bộ đó đã thành dev.

Lần hai dùng 12 email mới (`holdout2.json`), vẫn ba điều kiện trên và vẫn 5 lần mỗi email. Nhóm gõ sai tên và chia đường không đo lại, vì lần đầu đã đúng hết. Code chấm nay chấp nhận thư nhắc giá khách đã trả cho game khác trong chính đơn đó, vì lần đầu đã chấm nhầm một thư đúng của agent. Lần này không đạt thì dừng và giữ agent.
