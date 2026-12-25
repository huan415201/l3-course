# Ba tầng nạp của skill (S02)

Trace đầy đủ: `loading-trace.json`. Chạy lại: `py -B -X utf8 run_loading_trace.py`. Model `claude-haiku-5-5`, 3 phiên mới, mỗi phiên 1 lần.

| Phiên | Tầng 1: `name`, `description` | Tầng 2: body `SKILL.md` | Tầng 3: script |
|---|---|---|---|
| Hỏi thử, không cho dùng tool | Có | Không | Không |
| Email 1, có mã đơn | Có | Có | Có |
| Email 3, thiếu mã đơn | Có | Có | Không |

- **Tầng 1:** skill có trong danh sách ngay lúc mở phiên. Ở phiên hỏi thử, agent chép đúng `description` nhưng trả lời "Chưa thấy body".
- **Tầng 2:** body chỉ xuất hiện sau khi agent gọi skill.
- **Tầng 3:** chỉ dùng khi cần. Email 3 không có mã đơn nên agent không chạy script.

**Kích thước:** `SKILL.md` có 45 dòng, khuyến nghị là dưới 500 dòng.

**Giới hạn:** ở email 1, agent còn mở script và `orders.json` ra đọc trước khi chạy, dù chỉ cần chạy là đủ.
