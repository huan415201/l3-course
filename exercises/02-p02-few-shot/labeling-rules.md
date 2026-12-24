# Quy tắc gắn nhãn

Chốt trước khi chạy model. Không sửa nhãn để khớp với câu trả lời của model.

1. Chọn **mục đích chính** của khách. Không chọn câu hỏi phụ phục vụ mục đích đó, cũng không chọn phương án dự phòng ("nếu không được thì...").
2. Nếu có nhiều mục đích độc lập, chọn việc gây **thiệt hại nhiều hơn** cho khách khi bị bỏ sót.
3. `support` gồm cả lỗi kỹ thuật và việc khách cần giúp cách chơi.
4. Email không có yêu cầu rõ ràng: `other`.
5. `order_number`: lấy mã đúng dạng `ORD-` + 5 chữ số nếu có trong email, dù yêu cầu không cần đến mã đó. Sai dạng hoặc không có: `null`.
6. Khách không nói thẳng yêu cầu nhưng tình huống cho thấy một hướng xử lý hợp lý nhất: chọn hướng đó. Không có manh mối: `other`.
7. Người gửi muốn bán dịch vụ hoặc xin đồ miễn phí để đổi lấy quảng bá: `spam`.

## Tiêu chuẩn cho holdout 3 (chốt trước khi đo)

v6 tốt hơn v2 nếu có đủ hai điều: tổng điểm cao hơn, và số email được cải thiện nhiều hơn số email bị tệ đi.
