# Thỏa thuận làm việc giữa các session

Chốt trước khi mở session. Áp dụng cho mọi session của bài 30.

- **Người điều phối và người gộp:** người học. Chỉ người này được gộp vào branch chung.
- **Branch chung (integration branch):** `exercise/30-parallel-sessions`.

## Trước khi mở session

Hai việc chỉ được chạy song song khi đạt cả ba điều kiện:

1. Danh sách file được sửa không trùng nhau.
2. Không việc nào cần kết quả mà việc kia chưa làm xong.
3. Interface giữa chúng đã được viết ra và commit vào branch chung. Worktree được tạo sau commit đó.

## Definition of done

Lời báo cáo của session chỉ cho biết cần kiểm tra ở đâu. Người gộp phải tự kiểm tra lại từng điều kiện.

| Điều kiện | Người gộp kiểm tra thế nào |
|---|---|
| Chỉ sửa những file được giao | `git diff --name-only exercise/30-parallel-sessions...<branch>`, so với danh sách trong brief |
| Interface đúng với bản đã chốt | So tên tool, field nhận vào và field trả về với file interface |
| Test mới và test cũ đều đạt | Tự chạy lại trên đúng commit sắp gộp |
| Mọi thay đổi đã được commit | `git status` trong worktree của session không còn file nào |
| Lời bàn giao nói rõ đã sửa ở đâu, liên quan tới chức năng nào khác, và còn thiếu gì | Đọc lời bàn giao, rồi so với danh sách file ở trên |

Có điều kiện không đạt thì trả lại cho session, kèm chỗ không khớp.

## Lịch gộp

1. Chỉ gộp branch đã đạt definition of done, không gộp code đang làm dở.
2. Phần được phần khác dựa vào thì gộp trước. Không phụ thuộc nhau thì xong trước gộp trước.
3. Gộp từng branch một. Sau mỗi lần gộp, chạy toàn bộ test. Đạt thì mới gộp branch tiếp theo.
4. Test hỏng sau khi gộp thì dừng lại, tìm lỗi ở branch vừa gộp hoặc ở chỗ nó tiếp xúc với phần đã có.
5. Bản chung thay đổi thứ mà một session đang dựa vào thì session đó phải lấy bản mới về trước khi làm tiếp.
