# Lý do chọn kiến trúc: routing hay orchestrator

Người học quyết định ngày 2026-12-31, trước khi có code và trước khi đo.

## Các từ cần biết

- **Routing:** gán nhãn cho yêu cầu, rồi code chuyển nó tới đường xử lý ứng với nhãn.
- **Orchestrator:** phần đọc yêu cầu, viết ra danh sách việc cụ thể, giao cho các worker rồi gộp kết quả.
- **Worker:** bên nhận một phần việc, làm trong context riêng và trả về kết quả ngắn.

## Quyết định

1. **Email một việc** thì dùng routing để đưa tới một agent, vì nguy cơ bị sót việc thấp, và không có gì để chia hay gộp nên orchestrator chỉ làm tốn thêm.
2. **Email nhiều việc** thì thử orchestrator, vì chọn nhiều nhãn không cho code một danh sách việc cụ thể để giao và để kiểm tra việc nào bị sót.
3. **Cái giá phải trả** là tốn tiền hơn, có thể chậm hơn, và có thêm nhiều chỗ có thể hỏng.
4. **Ta sẽ bỏ orchestrator** nếu trên email mới có nhiều việc, tỷ lệ thư đạt không cao hơn một agent đủ mức đã chốt trước, hoặc nếu nó vượt giới hạn thời gian hay tiền.

## Vì sao cách rẻ hơn có thể chưa đủ

Ta đã biết trước các **loại** việc: đơn hàng, kho, lỗi game. Ta chưa biết email có mấy việc, và mỗi việc nói về game hay đơn nào.

- Chọn nhiều nhãn rồi đưa cả email cho từng worker vẫn có thể trả lời đúng. Nhưng worker quên một game thì code không biết, vì không có danh sách để so.
- Chạy song song không phải là lý do để chọn orchestrator, vì chọn nhiều nhãn cũng chạy song song được.

**Giới hạn của lý do này:** danh sách việc do model viết nên chính nó cũng có thể thiếu. Code phát hiện được việc có trong danh sách mà chưa làm, nhưng không phát hiện được việc chưa từng được ghi. Các loại việc lại cố định, nên bài này nằm gần ranh giới giữa routing và orchestrator. Số đo ở bài 34 mới quyết định có giữ hay không.
