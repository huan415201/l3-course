# Chọn topology

Viết ngày 2026-12-30, trước khi đo so sánh với bản một agent. Không sửa phần dự đoán sau khi có kết quả.

## Việc cần làm

Một email của khách có thể có nhiều việc: trả game, hỏi kho và giá, hỏi lỗi game. Các việc độc lập với nhau. Shop trả lời bằng một lá thư duy nhất.

## So sánh

- **Single agent:** một agent có mọi tool. Thường rẻ nhất và dễ tìm lỗi nhất. Nhược điểm: mọi kết quả tool nằm chung một context, nên context dài theo số việc. Đây là bản để so sánh.
- **Supervisor (đang dùng):** agent chính giao việc, nhận báo cáo và tự viết thư. Context của agent chính gọn hơn và chỉ một nơi chịu trách nhiệm. Nhược điểm: thêm token, thêm lần chờ model, và báo cáo có thể thiếu chi tiết.
- **Hierarchical (loại):** hợp với việc quá lớn cho một agent điều phối. Ở đây chỉ có ba agent con, nên thêm một tầng chỉ thêm token, thời gian và chỗ mất thông tin.
- **Handoffs (loại):** quyền điều khiển được chuyển từ agent này sang agent khác. Các việc sẽ chạy lần lượt dù độc lập, và agent cuối phải viết thư cho cả những việc nó không làm. Luồng này cũng không cần hỏi qua lại nhiều lượt với khách.

## Dự đoán

- **Tiền và thời gian (người học):** supervisor chậm hơn và tốn tiền hơn. Lúc đầu người học đoán supervisor nhanh hơn, rồi đổi sau khi đếm số lần chờ model nối tiếp: khoảng 4 với một agent, khoảng 6 với supervisor.
- **Context (người học):** supervisor giữ context của agent chính gọn hơn. Nếu điều này có ích, lợi thế về chất lượng phải rõ hơn ở email ba việc.
- **Token (Claude Code):** khoảng 1,3 lần với email một việc, khoảng 1,6 lần với email ba việc. Căn cứ: bài 28 đo được 1,25 và 1,36 lần khi giao một việc; integration test của supervisor tốn khoảng 36.000 token với email ba việc. Bản một agent chưa được đo với email ba việc, nên con số 1,6 chỉ là ước lượng.

## Bộ email

Người học chọn hai nhóm: email một việc và email ba việc. Dùng email mới, chưa từng dùng để sửa code hay prompt.

## Khi nào đổi quyết định

Nếu một agent tốt hơn, hoặc tốt ngang mà rẻ hơn, thì ứng dụng dùng một agent (`docs/design.md`). Mức chất lượng phải tăng thêm sẽ được chốt riêng, cũng trước khi đo.
