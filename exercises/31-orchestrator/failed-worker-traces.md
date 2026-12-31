# Trace khi worker kho bị hỏng

Do `run_failed_worker.py` ghi ra. Worker kho chỉ được 0,5 giây, nên hết giờ. Email giả, mỗi email chạy một lần.

## Ba yêu cầu, worker kho hết giờ

Trace từng bước: `traces-failed/three-requests.jsonl`. Đường xử lý: `orchestrator`. 12.91 giây, 0.002652 USD.

**Email:** Cho mình trả Zelda: Tears of the Kingdom trong đơn ORD-10003. Elden Ring giá bao nhiêu, còn hàng không? À, Stardew Valley mở loa thì nghe được mà đeo tai nghe Bluetooth thì im luôn, sửa sao shop?

**Danh sách việc do model viết:**

1. `refund` ORD-10003: Khách muốn trả Zelda: Tears of the Kingdom trong đơn ORD-10003 và lấy lại tiền.
2. `sale` Elden Ring: Khách hỏi giá game Elden Ring.
3. `stock` Elden Ring: Khách hỏi game Elden Ring còn hàng không.
4. `fix` Stardew Valley: Stardew Valley có âm thanh khi mở loa nhưng im hoàn toàn khi đeo tai nghe Bluetooth; khách hỏi cách sửa.

**Kết quả của từng việc:**

1. `refund` ORD-10003: `found`
2. `sale` Elden Ring: `failed`
3. `stock` Elden Ring: `failed`
4. `fix` Stardew Valley: `found`

**Field `failed_tasks`, do code điền:**

```json
[
 {
  "task": 2,
  "need": "sale",
  "subject": "Elden Ring",
  "reason": "agent con hết giờ"
 },
 {
  "task": 3,
  "need": "stock",
  "subject": "Elden Ring",
  "reason": "agent con hết giờ"
 }
]
```

**Thư:**

> Chào bạn, cảm ơn bạn đã liên hệ cửa hàng. Về yêu cầu trả game Zelda: Tears of the Kingdom trong đơn ORD-10003, chúng tôi đã tạo đề xuất hoàn tiền với số tiền 59.99 USD. Đề xuất đang chờ nhân viên duyệt, sau khi duyệt chúng tôi sẽ thông báo cho bạn. Về lỗi Stardew Valley không có tiếng trên tai nghe Bluetooth, bạn vui lòng thử các bước sau: 1. Trong cài đặt âm thanh của Windows, tắt chế độ gọi thoại (Hands-Free) của tai nghe. 2. Đặt tần số lấy mẫu của tai nghe là 22050 Hz. 3. Ngắt rồi kết nối lại tai nghe trước khi mở Stardew Valley. Cập nhật driver card đồ họa không ảnh hưởng tới lỗi này. Nếu sau khi làm theo mà vẫn chưa được, bạn cứ phản hồi lại để chúng tôi hỗ trợ thêm.
> 
> Shop chưa kiểm tra được: giá và khuyến mãi của Elden Ring; Elden Ring còn hàng hay không. Nhân viên sẽ xem lại phần này.

**Cho nhân viên:** Chưa làm được việc 2: sale Elden Ring. Khách hỏi giá game Elden Ring. Lý do: agent con hết giờ; Chưa làm được việc 3: stock Elden Ring. Khách hỏi game Elden Ring còn hàng không. Lý do: agent con hết giờ; Agent nhắn: Duyệt đề xuất hoàn tiền P-001 cho đơn ORD-10003 (Zelda: Tears of the Kingdom, 59.99 USD).

**Đề xuất trong database:** ORD-10003: Zelda: Tears of the Kingdom, 59.99 USD, waiting_for_staff

## Hai yêu cầu đều cần worker kho, nên mọi việc đều hỏng

Trace từng bước: `traces-failed/only-stock.jsonl`. Đường xử lý: `orchestrator`. 2.3 giây, 0.000312 USD.

**Email:** Super Mario Odyssey còn hàng không shop? Hades giá bao nhiêu vậy?

**Field `failed_tasks`, do code điền:**

```json
[
 {
  "task": 1,
  "need": "stock",
  "subject": "Super Mario Odyssey",
  "reason": "agent con hết giờ"
 },
 {
  "task": 2,
  "need": "sale",
  "subject": "Hades",
  "reason": "agent con hết giờ"
 }
]
```

**Thư:**

> Không có thư, chuyển cho nhân viên.

**Cho nhân viên:** mọi việc trong email đều chưa làm được; Chưa làm được việc 1: stock Super Mario Odyssey. Khách hỏi Super Mario Odyssey còn hàng không. Lý do: agent con hết giờ; Chưa làm được việc 2: sale Hades. Khách hỏi giá game Hades. Lý do: agent con hết giờ; Có thể đã có đề xuất hoàn tiền, hãy xem đơn trước khi trả lời

**Đề xuất trong database:** không có
