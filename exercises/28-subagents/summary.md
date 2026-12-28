# Bài 28: subagent (A07)

**Yêu cầu:** subagent definition, delegation brief, bản tóm tắt trả về, và so sánh token khi có và không có subagent.

**Tình huống:** khách báo game bị lỗi, và cách sửa nằm trong tài liệu dài. Bài này thử giao việc đọc tài liệu cho một agent khác, rồi so với việc tra đơn, vốn được dự đoán là không đáng giao.

**Kết quả chính:** subagent làm context của agent chính ngắn hơn 23 đến 35%, nhưng luôn tốn thêm token, tiền và thời gian. Mình giữ subagent đọc tài liệu, chủ yếu để có đủ luồng cho các bài sau.

## Các từ cần biết

- **Subagent:** agent được agent chính giao một phần việc. Nó có context riêng và chỉ trả về một kết quả ngắn.
- **Subagent definition:** file mô tả cố định: tên, khi nào nên gọi, prompt, tool, model và giới hạn.
- **Delegation brief:** yêu cầu của một lần giao việc. Subagent không thấy email, nên brief phải đủ thông tin.
- **System prompt:** lời hướng dẫn cố định cho model. **Harness:** toàn bộ code bao quanh model.

## Từng bước

### 1. Chọn việc để giao
- Mình nghĩ việc nào cũng giao được. Đúng về kỹ thuật, nhưng mỗi lần giao đều có giá.
- **Mình chọn** đo cả việc đọc tài liệu lẫn việc tra đơn, để kiểm tra cả dự đoán của Claude.

### 2. Kết quả trả về
- **Mình chọn** trả về tên file, số dòng và nội dung cách sửa.
- Claude chỉnh lại: subagent chỉ trả về file và số dòng, còn nội dung do code chép từ tài liệu. Thêm `found` để nó nói được là không tìm thấy.
- Subagent dùng chung giới hạn, trace và các lớp kiểm tra với agent chính, nên giao việc không phải là cách đi vòng qua guardrail.

### 3. Đo
- 30 lần với Claude thật, plan được tắt ở cả hai cách.

| Việc | Đạt | Context cuối | Tổng token | Tiền |
|---|---|---|---|---|
| Đọc tài liệu, tự làm | 9/9 | 7.142 | 12.040 | 0,00154 USD |
| Đọc tài liệu, giao đi | 8/9 | 4.623 | 14.998 | 0,00182 USD |
| Tra đơn, tự làm | 6/6 | 4.532 | 8.904 | 0,00109 USD |
| Tra đơn, giao đi | 4/6 | 3.484 | 12.083 | 0,00164 USD |

- Lần đọc tài liệu không đạt là do subagent viết `Hades` thay vì `hades` và code loại nhầm. Sửa bằng `enum`, chạy lại tình huống đó 18 lần thì đạt cả 18.
- Hai lần tra đơn không đạt là do đáp án đòi một con số khách không hỏi. Điểm được giữ nguyên.
- Claude đoán sai một phần: tra đơn cũng làm context ngắn đi 23%, có vẻ vì agent chính không còn mang mô tả của ba tool.

### 4. Quyết định
- **Mình giữ** subagent đọc tài liệu và yêu cầu ghi rõ nhược điểm. Lý do và điều kiện xem lại nằm trong `subagent-report.md`.
- Trong luồng đầy đủ, có plan và giới hạn thật, nó đạt 9/9.

## Giới hạn

- Tài liệu là giả và ngắn, khoảng 100 dòng. Mỗi tình huống chỉ chạy 3 lần cho mỗi cách.
- Theo tiêu chí đã chốt, chỉ xét số lần đạt và context, nên tiêu chí này chưa tính tới tiền và thời gian. Lần sau cần ghi cả hai vào tiêu chí.
- Code kiểm tra chỗ được chỉ có thật, không biết nó có đúng lỗi của khách hay không.
- Khi tài liệu không có lỗi đó, thư đôi khi vẫn thêm gợi ý chung không có nguồn, ở cả hai cách.
- Trace chưa ghi subagent trả về gì, nên khó tìm nguyên nhân khi có lỗi.

## Ý cần nhớ

1. Giao việc đọc nhiều mà trả về ít. Giao được không có nghĩa là đáng giao.
2. Context của agent chính ngắn hơn không có nghĩa là tổng chi phí thấp hơn.
3. Subagent chỉ biết những gì có trong brief, và agent chính chỉ biết những gì được trả về.
4. Yêu cầu bằng chứng mà code kiểm tra được, thay vì tin bản tóm tắt.
5. Subagent phải đi qua cùng các lớp kiểm tra như agent chính.

## File trong bài

- `agents/fix-finder.md`, `agents/order-lookup.md`: hai subagent definition. File thứ hai là bản thử không dùng.
- `subagents.py`: chạy subagent, chép cách sửa và kiểm tra chỗ được chỉ.
- `guides/`: tài liệu sửa lỗi giả.
- `subagent-report.md`: báo cáo nhược điểm, so sánh token, và một lần giao việc mẫu.
- `cases.json`, `measure.py`, `results.json`, `full-results.json`: tình huống và số đo.
- `test_subagents.py`: test không gọi API.
- `harness.json` của bài 25 có thêm quyền cho `find_fix`, `look_up` và `read_guide`.
