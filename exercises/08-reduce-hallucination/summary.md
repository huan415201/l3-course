# Bài 8: Giảm bịa thông tin bằng nhiều lớp

**Mục checklist:** Reduces hallucination in layers: quote-first or citations, an explicit "insufficient evidence" outcome, and an abstention rate tracked next to accuracy.

**Tình huống:** chatbot của cửa hàng game trả lời khách, chỉ dựa vào 3 câu chính sách trong `policy.md`.

**Kết quả chính:** khi chỉ được nói yes/no, model trả lời sai 12/24 lần. Khi được nói "không đủ thông tin", model đúng 24/24.

## Từng bước

### 1. Vì sao cần trích dẫn?
- Khách nói "I want my money back" nhưng model ghi 45 USD. Số này đúng schema và qua hết quy tắc của bài 7, dù là số bịa.
- **Mình nghĩ ban đầu:** so với tổng tiền trong db. Db chỉ cho biết khách đã **trả** bao nhiêu, không cho biết khách **đòi** bao nhiêu.
- **Mình sửa:** tìm trong email gốc. Muốn biết model có bịa không thì phải so với nơi nó lấy thông tin.

### 2. Đóng vai chatbot
- **Mình nhầm:** "digital code chưa xem mã có được hoàn tiền không?", mình trả lời "yes".
- **Đúng là** `insufficient evidence`. Chính sách chỉ nói **đã xem** thì không được hoàn, không nói gì về **chưa xem**.
- **Bài học:** câu trích có thật vẫn có thể không chứng minh được câu trả lời.

### 3. Viết câu hỏi để thử model
- Mình viết 4 câu: 2 câu trả lời được, 1 câu ngoài chính sách, 1 câu bẫy.
- **Mình nhầm:** một câu ghi "yes" trong khi khách chưa nói game đã mở hay chưa. Mình sửa câu hỏi cho rõ là đã chơi vài lần, đáp án "no".
- Chính sách cũng được viết rõ hơn: "returned" thành "returned for a full refund".
- Đáp án được commit trước khi chạy model.

### 4. Bot lười
Một bot hỏi gì cũng từ chối thì trả lời sai 0 câu, nhưng không giúp được ai. Vì vậy phải nhìn số câu trả lời sai **cùng với** tỉ lệ từ chối.

### 5. Trích dẫn phải đi trước
- Prompt 3 dặn "First copy... Then answer", nhưng `quote` chỉ đứng trước `answer` 13/24 lần. Đặt `quote` trước trong schema cũng không đủ.
- Prompt 4 thêm một câu dặn rõ thứ tự kèm lý do: 24/24 lần đi trước.

## Kết quả đo

8 câu hỏi, mỗi câu chạy 3 lần. Có 4 câu không trả lời được, nên tỉ lệ từ chối hợp lý là 12/24.

| Prompt | Đúng | Từ chối | Trả lời sai | Từ chối nhầm |
|---|---|---|---|---|
| 1. Chỉ yes/no | 12/24 | 0/24 | 12 | 0 |
| 2. Thêm `insufficient_evidence` | 24/24 | 12/24 | 0 | 0 |
| 3. Thêm trích dẫn | 24/24 | 12/24 | 0 | 0 |
| 4. Trích dẫn đi trước | 24/24 | 12/24 | 0 | 0 |
| Bot lười (không gọi model) | 12/24 | 24/24 | 0 | 12 |

Test code soát câu trích: 7/7 qua.

## Giới hạn

- Lớp `insufficient_evidence` tạo ra toàn bộ phần cải thiện. Bài này **không** cho thấy trích dẫn làm model đúng hơn, vì prompt 2 đã đúng hết.
- Chỉ có 8 câu hỏi và 3 câu chính sách, quá dễ để phân biệt prompt 2, 3 và 4. Tài liệu thật dài hơn có thể cho kết quả khác.
- Prompt 1 bắt buộc chọn yes/no nên chắc chắn sai ở 4 câu không trả lời được.
- Code chỉ biết câu trích **có thật**, không biết nó có **chứng minh** được câu trả lời không. Có một test ghi lại giới hạn này.
- Model chưa bịa câu trích lần nào, nên phần code chặn chỉ được thử bằng output viết sẵn.

## Ý cần nhớ

1. Muốn biết model có bịa không, so với nguồn mà nó phải dựa vào.
2. Cho phép nói "không đủ thông tin".
3. Tài liệu không nói tới thì đừng tự suy ra.
4. Luôn đo tỉ lệ từ chối cùng với độ chính xác.

## File trong bài

- `policy.md`, `questions.json`: chính sách, câu hỏi và đáp án.
- `prompt.1-basic.md` đến `prompt.4-quote-first.md`: bốn prompt, bản dùng là số 4.
- `ask.py`: gọi model và soát câu trích.
- `test_check.py`: test phần soát, `py test_check.py`.
- `run.py`, `results.json`: chạy đo và kết quả.
