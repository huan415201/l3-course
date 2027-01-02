# Đường đi của workflow (W01)

Người học chốt ngày 2027-01-02, trước khi có code. Workflow chỉ xử lý email có một yêu cầu về tồn kho, khuyến mãi hoặc hoàn tiền. Email nhiều yêu cầu hoặc hỏi lỗi game vẫn do agent hiện tại làm.

```mermaid
flowchart LR
  E[Email khách] --> S0{Bước 0: code<br>kiểm tra email}
  S0 -->|quá dài, dấu hiệu tấn công| NV[Nhân viên xử lý]
  S0 -->|đạt| R[Bước 1: model<br>đọc email]
  R --> G1{Gate 1 và router}
  G1 -->|chưa đạt, còn 1 lượt| R
  G1 -->|hết lượt, không rõ,<br>dưới ngưỡng| NV
  G1 -->|nhiều yêu cầu, lỗi game| A[Agent hiện tại]
  G1 -->|stock, sale, refund| T[Bước 2: code<br>tra cứu]
  T --> G2{Gate 2}
  G2 -->|hệ thống hỏng| NV
  G2 -->|trả nhiều game<br>trong một đơn| A
  G2 -->|có kết quả, tên gần đúng<br>hoặc không tìm thấy| W[Bước 3: model<br>viết thư]
  W --> G3{Gate 3}
  G3 -->|chưa đạt, còn 1 lượt| W
  G3 -->|hết lượt| NV
  G3 -->|đạt| D[Bước 4: nhân viên<br>duyệt thư]
  A --> D
```

Hai vòng quay lại trong sơ đồ đều có bộ đếm, mỗi vòng tối đa 1 lần làm lại.

## Quy tắc

- **Gate 1:** nhãn nằm trong danh sách cho phép. Tên game, mã đơn và câu trích phải có thật trong email. Sai thì làm lại 1 lần kèm lý do.
- **Ngưỡng confidence:** dưới ngưỡng thì chuyển cho nhân viên, không làm lại. Con số được chọn sau khi đo trên bộ dev, và chốt trước khi đo holdout.
- **Tìm tên game:** chính xác, rồi một phần tên, rồi gần đúng (fuzzy).
- **Tên gần đúng:** luôn hỏi lại khách. Code bỏ giá và tồn kho, và không tạo đề xuất hoàn tiền.
- **Không tìm thấy:** là một câu trả lời thật, nên đi tiếp và báo cho khách.
- **Trả nhiều game mà không nói "cả đơn":** giao cho agent, vì bước đọc chỉ có một field cho một tên game. Người học chọn khi viết code mới thấy trường hợp này.
- **Câu trích hoàn tiền:** phải có tên game khách muốn trả. Thiếu thì làm lại 1 lần. Câu trích vừa nói "cả đơn" vừa nêu một game trong đơn nhiều game thì giao cho agent.
- **Hệ thống hỏng:** chỉ gọi lại khi lỗi là tạm thời, rồi chuyển cho nhân viên. Không được báo khách là "không có".
- **Gate 3:** giá và số lượng trong thư khớp với kết quả tra cứu. Tên gần đúng thì thư phải có câu hỏi lại.

## Giới hạn

Email có hai yêu cầu mà model chỉ thấy một thì các gate đều có thể cho qua, vì code không có gì để so với yêu cầu bị bỏ sót.
