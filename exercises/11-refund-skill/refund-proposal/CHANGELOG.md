# Changelog

Version theo Semantic Versioning. Các bản `0.x` chỉ dùng trong lúc phát triển, chưa phát hành cho ai.

## 1.0.0-rc.1 (2026-12-25)

- Bản ứng viên cho lần phát hành đầu tiên. Thêm version, owner và changelog.
- Lên `1.0.0` khi đạt mọi điều kiện trong release evaluation, gồm cả peer review.

## 0.3.0 (2026-12-25)

- Thêm: validator và vòng lặp kiểm tra tối đa 3 lần trước khi trả kết quả.
- **Thay đổi có thể làm hỏng app đang đọc output:** khi không hoàn thành được, skill trả báo cáo bằng lời cho nhân viên, không trả JSON.

## 0.2.0 (2026-12-25)

- Thêm: nhận yêu cầu trả mọi sản phẩm, kể cả khi khách viết dưới dạng câu hỏi.
- Đổi: không còn nhận câu hỏi về tiến độ của yêu cầu hoàn tiền đã gửi.

## 0.1.1 (2026-12-25)

- Sửa: field `status` có lúc là `ok` dù không có số tiền. Giờ script điền field này.

## 0.1.0 (2026-12-25)

- Bản đầu: đọc email, kiểm tra đơn và số tiền, tạo bản đề xuất hoàn tiền.
