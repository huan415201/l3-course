# Tiêu chí đo prompt cache

Ghi trước khi đo. Không sửa tiêu chí sau khi đã thấy kết quả.

## Cách đo

- 3 email "đọc tài liệu" trong `28-subagents/cases.json`, luồng đầy đủ như thật. Mỗi email chạy 3 lần có cache và 3 lần không, tổng cộng 18 lần.
- Chỉ bật cache cho các lần gọi của agent chính. Bước lập plan và subagent giữ nguyên, nhưng tiền của chúng vẫn nằm trong tổng.
- Cache dùng loại 5 phút.
- **Cache đã có sẵn:** tiền thật của lần chạy, khi email trước đã lưu phần đầu chung.
- **Cache còn trống:** tính lại từ số token của chính các lần chạy đó, coi lần gọi đầu tiên của mỗi email không đọc được gì và phải lưu tất cả.

## Chỉ bật cache khi đạt cả ba

1. Tổng tiền trung bình mỗi email giảm ít nhất 10%, kể cả khi cache còn trống.
2. Số lần đạt không thấp hơn khi không có cache.
3. Thời gian trung bình không tăng quá 1 giây.

## Giới hạn biết trước

18 lần đủ để thấy số token và tiền, nhưng quá ít để kết luận chắc về chất lượng thư và thời gian.
