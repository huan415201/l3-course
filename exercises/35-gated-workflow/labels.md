# Quy tắc gán nhãn

Người học chốt ngày 2027-01-02, trước khi đo. Đáp án và prompt của bước đọc email cùng theo bản này.

- **`stock`:** khách hỏi một game còn hàng không.
- **`sale`:** khách hỏi giá hoặc khuyến mãi của một game. Hỏi cả giá lẫn tồn kho của cùng một game là một yêu cầu, và `stock` hay `sale` đều được tính đúng.
- **`refund`:** khách nói muốn trả game hoặc lấy lại tiền trong một đơn. Trả nhiều game trong cùng một đơn vẫn là một yêu cầu.
- **`fix`:** khách cần cách sửa khi game bị lỗi.
- **`many`:** khách có từ hai yêu cầu trở lên, hoặc hỏi về từ hai game trở lên.
- **`unclear`:** không thấy yêu cầu rõ ràng, hoặc yêu cầu không thuộc các nhãn trên. Khách chỉ chê game mà không nói muốn trả thì cũng là `unclear`, không được đoán là hoàn tiền.
