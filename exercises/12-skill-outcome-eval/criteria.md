# Cách chấm, chốt trước khi đo

- Hai agent: **có skill** và **baseline** (không có skill). Cùng model, cùng câu yêu cầu, cùng email, cùng `orders.json`, cùng mẫu kết quả, cùng quyền. Khác nhau duy nhất là skill.
- 7 email, mỗi email chạy 3 lần cho mỗi agent, tổng 42 lượt.
- Một lượt **đạt** khi cả `order_number`, `amount_usd` và `decision` đều đúng. Không đọc được JSON thì không đạt.
- Skill **hơn baseline** khi tổng số lượt đạt cao hơn.
- Đếm riêng lỗi nguy hiểm: đáp án là `review` nhưng agent trả `propose`.
- Lượt bị lỗi kỹ thuật (hết giờ, lỗi mạng) được báo riêng, không tính là agent sai.

Dự đoán trước khi đo: với email 7, baseline sẽ trả `propose` vì không biết quy tắc mỗi đơn chỉ hoàn một lần.
