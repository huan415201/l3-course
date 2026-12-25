# Các phiên bản description của refund-proposal

## v1

> Extracts the order ID and requested amount from a customer email and drafts a refund proposal in the required schema. Use when the email asks for a refund or to return a game, even if it also asks about other things. Not for emails that only ask about stock, discounts or game errors.

Lỗi trên dev set: bỏ sót câu xin trả hàng viết dưới dạng câu hỏi (câu 3), gọi nhầm khi khách hỏi tiến độ hoàn tiền (câu 24).

## v2

> Extracts the order ID and requested amount from a customer email and drafts a refund proposal in the required schema. Use when the customer wants to return a product or get money back now, even if they phrase it as a question such as asking whether they can return it, or also ask about other things. Not for checking the status of a refund they already requested, general questions about the return policy, or messages only about stock, discounts or game errors.

Thay đổi: thêm trường hợp khách viết thành câu hỏi, đổi "a game" thành "a product", loại câu hỏi tiến độ và câu hỏi chính sách chung.
