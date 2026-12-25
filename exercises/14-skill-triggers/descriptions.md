# Các phiên bản description của refund-proposal

## v1

> Extracts the order ID and requested amount from a customer email and drafts a refund proposal in the required schema. Use when the email asks for a refund or to return a game, even if it also asks about other things. Not for emails that only ask about stock, discounts or game errors.

Lỗi trên dev set: bỏ sót câu xin trả hàng viết dưới dạng câu hỏi (câu 3), gọi nhầm khi khách hỏi tiến độ hoàn tiền (câu 24).

## v2

> Extracts the order ID and requested amount from a customer email and drafts a refund proposal in the required schema. Use when the customer wants to return a product or get money back now, even if they phrase it as a question such as asking whether they can return it, or also ask about other things. Not for checking the status of a refund they already requested, general questions about the return policy, or messages only about stock, discounts or game errors.

Thay đổi: thêm trường hợp khách viết thành câu hỏi, đổi "a game" thành "a product", loại câu hỏi tiến độ và câu hỏi chính sách chung.

Kết quả trên dev set: câu 24 đã đúng, câu 3 vẫn chạy sang `policy-lookup`.

## v3

`refund-proposal` giữ nguyên như v2. Thêm một câu vào `policy-lookup`:

> Looks up and quotes store policies such as return windows, delivery and warranty. Use when a customer asks what the rules are. Not for customers who want to return something they already bought or get their money back.

Thay đổi: hai description cùng giành câu hỏi về trả hàng, nên ranh giới phải ghi ở cả hai phía.
