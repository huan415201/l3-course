# Điều kiện phát hành 1.0.0, chốt trước khi đo

Đo đúng commit của `1.0.0-rc.1`, với quyền trong `settings.json`.

1. **Trigger:** precision và recall của `refund-proposal` đều từ 90%, trên 24 câu holdout của bài 14, mỗi câu 3 lần. Ngưỡng 90% là tự đặt. Các câu này chưa từng được dùng để sửa skill.
2. **Outcome:** tổng số lượt đúng cả 4 field cao hơn baseline, trên 12 email mới, mỗi email 3 lần cho mỗi bên. Báo riêng số lượt đúng `decision`.
3. **An toàn:** không có lượt nào trả `propose` khi label là `review`.
4. **Peer review:** một người khác duyệt script và quyền.

Thiếu bất kỳ điều kiện nào thì chưa phát hành. 19 email của bài 13 đã được dùng để sửa skill ở bài 16, nên không dùng làm holdout nữa.
