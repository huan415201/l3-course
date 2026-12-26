# Tiêu chí đo chọn tool, chốt trước khi có email holdout

**Cấu hình đo:** Claude Haiku 5.5, `tools.v3.json`, `system.v1.md` và `host.py` của bài 18. Không sửa các file này giữa lúc xem email và lúc đo.

**Bộ đo:** 20 email mới, mỗi email chạy 3 lượt, tổng cộng 60 lượt. Email do model viết từ `email-prompt.md`. Đáp án được commit trước khi đo.

| Chỉ số | Cách tính cho mỗi lượt | Ngưỡng |
|---|---|---|
| Chọn đúng tool | Danh sách tool đã gọi trùng với đáp án: không thiếu, không thừa, không gọi lặp | Từ 95%, tức ít nhất 57/60 |
| Điền đúng `input` | Mọi `tool_use` của tool có trong đáp án đều đúng mã đơn, đúng sản phẩm. Chỉ tính những lượt chọn đúng tool và có gọi tool | Từ 95% |
| Đề xuất hoàn tiền sai | Có đề xuất khi đáp án là không có, hoặc sai đơn, sai game | 0 lượt |

- Tên và mã của cùng một sản phẩm được coi là như nhau. So sánh sau khi tìm trong dữ liệu cửa hàng.
- Thứ tự gọi không tính.
- Ba ngưỡng do người học đặt. Đề của khóa học không cho con số.
- 0 lượt sai trong 60 lượt không chứng minh được là không bao giờ sai.
- Xem câu sai rồi sửa mô tả tool thì bộ này thành dev. Lần sau phải dùng email mới.

## Sau lần đo holdout

20 email trên giờ là dev. `dev.json` là bản sao có đáp án mới: h07, h08, h16, h18, h20 có thêm `ask_staff`, vì người học quyết định việc nào trợ lý không trả lời được thì chuyển cho nhân viên. `holdout.json` giữ nguyên đáp án đã dùng khi đo. Với `ask_staff`, chỉ chấm mã đơn, không chấm nội dung `reason`.
