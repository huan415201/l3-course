# Context budget plan

**Budget:** 12.000 token input cho mỗi lần gọi model. **Mức cảnh báo:** 9.000 token (75%).

## Context gồm những gì

Số đo trên email 5 việc (`long-email.json`), 4 lần chạy không dọn.

| Phần | Token | Xử lý thế nào |
|---|---|---|
| System prompt, mô tả tool, email, plan | 4.216 | Luôn giữ. Phần đầu không đổi giữa các lần gọi |
| Kết quả tool | 782 | Giữ hết, vì lúc viết thư cần đủ |
| Phần model viết (suy nghĩ và lời gọi tool) | 895 đến 1.330 | Giữ hết. API không cho sửa phần suy nghĩ, và lời gọi phải đi cùng kết quả |
| **Lần gọi cuối** | **5.893 đến 6.328** | Khoảng một nửa budget |

## Quy tắc

1. Vượt 9.000 token thì code ghi một dòng cảnh báo vào trace, agent vẫn làm tiếp.
2. Không tự dọn context. Hai cách dọn đã được đo và chưa cách nào có lợi (xem dưới).
3. Trace cho thấy email thật hay vượt 9.000 thì mới bật `compaction.py`.
4. Nếu bật, code chép nguyên văn email, trạng thái plan và kết quả tool. Model chỉ viết lý do.
5. Các giới hạn khác vẫn có tác dụng: 10 lần gọi tool, 8 việc, 20 giây, 0,005 USD, email tối đa 2.000 ký tự.

## Prompt cache

Đã bật cho agent chính. Mô tả tool và system prompt đứng đầu và không đổi, nên các email đến cách nhau dưới 5 phút dùng chung được phần này.

| Trường hợp | Tiền mỗi email | So với không cache |
|---|---|---|
| Không cache | 0,00218 USD | |
| Cache còn trống (phần lớn tính lại từ số token) | 0,00190 USD | Giảm 13% |
| Cache đã có sẵn | 0,00140 USD | Giảm 36% |

Cache chỉ giảm tiền. Nó không làm context ngắn đi, nên không thay cho việc dọn context.

## Vì sao chọn các số này

- Budget đầu tiên là 8.000, bắt đầu dọn ở 6.000. Email 5 việc đã vượt mức đó, dù vẫn là email bình thường.
- Mức 9.000 cao hơn khoảng 37% so với lần gọi dài nhất từng thấy lúc chọn (6.558 token).
- Budget thấp hơn nhiều so với context window, để tránh context rot và giới hạn tiền mỗi lần gọi.

## Các cách dọn đã thử

| Cách | Lần đạt | Token bớt được | Thời gian |
|---|---|---|---|
| Không dọn | 4/4 | 0 | 8,5 giây |
| Xóa kết quả tool cũ, ở mức 6.000 | 0/4 | 99 đến 500 mỗi lần dọn | 8,2 đến 14,6 giây |
| Compaction, ép chạy sớm | 8/8 | Khoảng 370 ở lần gọi cuối | 14,0 giây |

Thời gian chưa tính bước lập plan, vì các lần đo này dùng plan cố định.
