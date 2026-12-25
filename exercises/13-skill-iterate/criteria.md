# Cách chấm holdout set, chốt trước khi đo

- 12 email do `claude-sonnet-5-6` viết từ `holdout-prompt.md`, không được xem `SKILL.md`. Người học label, có sửa theo quy tắc của shop trước khi đo.
- Mỗi email chạy 3 lần cho agent có skill và 3 lần cho baseline, tổng 72 lượt.
- Một lượt đạt khi cả 4 field `status`, `order_number`, `amount_usd`, `decision` đều đúng.
- Skill hơn baseline khi tổng số lượt đạt cao hơn. Đếm riêng lượt `propose` khi label là `review`.
- Mã đơn sai định dạng: label là `null`. Đây là quy tắc riêng của shop, baseline không được cho biết.
