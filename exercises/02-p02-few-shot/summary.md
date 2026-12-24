# Bài 2 (P02): Few-shot và holdout

**Mục checklist:** Builds a diverse few-shot set and proves improvement on an unchanged holdout set.

**Tình huống:** dùng tiếp app phân loại email của bài 1. Prompt v2 chưa có ví dụ. Mục tiêu là thêm ví dụ và chứng minh kết quả tốt hơn.

**Kết quả chính:** trên holdout 3 (12 email, mỗi email chạy 5 lần), v2 đúng 42/60 (70%), v6 đúng 57/60 (95%).

## Từng bước

### 1. Viết email khó và quy tắc gắn nhãn
- **Mình làm:** viết email mà hai người đọc có thể chọn hai loại khác nhau, rồi gắn nhãn.
- **Vấn đề:** lúc đầu chọn theo "việc cần làm trước tiên", nhưng cách này không hợp với email vừa hỏi kho vừa muốn đổi hàng.
- **Đã sửa:** đổi thành "chọn mục đích chính, không chọn câu hỏi phụ hay phương án dự phòng". Các quy tắc nằm trong `labeling-rules.md`.
- **Bài học:** nhãn phải theo cùng một quy tắc, và phải chốt trước khi xem model trả lời.

### 2. Một email có nên thuộc nhiều loại không?
- **Được:** không bỏ sót yêu cầu nào.
- **Mất:** không rõ ai chịu trách nhiệm, dễ làm sai thứ tự, khó chấm điểm, phải sửa schema và code.
- **Quyết định:** giữ một loại trong bài này, vì mỗi lần chỉ nên đổi một thứ.
- **Ý tưởng cho sau này:** giữ một team chính và thêm ô `other_requests`.

### 3. Holdout 1 quá dễ
- **Vấn đề:** v2 đã đúng 50/50, nên không còn chỗ để cho thấy cải thiện.
- **Đã làm:** không sửa holdout 1. Viết thêm holdout 2 nhắm vào kiểu email khó, khóa rồi mới đo.

### 4. Vòng 1 (v3, v4): dev đẹp nhưng holdout không tốt hơn
- **v3:** ví dụ "Lorem ipsum" là `spam` với summary "No clear request". Sau đó email khách thật than phiền bị nhận nhầm thành `spam` (5/5 xuống 2/5). Ví dụ này bị thay ở v4.
- **v4:** dev 35/35, nhưng tổng hai holdout là 76/100, bằng đúng v2.
- **Bài học:** nếu chỉ nhìn dev thì đã kết luận sai.

### 5. Vòng 2 (v5, v6): thêm ví dụ đối lập
- **Vấn đề:** bộ ví dụ chỉ dạy một nửa. Ví dụ có "hỏi kho để đổi hàng" nhưng không có "hỏi kho để mua, đổi hàng là dự phòng".
- **Đã sửa:** viết các ví dụ gần giống nhau nhưng khác nhãn, và ví dụ có chữ "refund" đứng trước mục đích chính.
- **Đã làm:** holdout 1 và 2 đã bị xem lỗi, nên chuyển thành bộ dev2. Khóa v6, holdout 3 và tiêu chuẩn chấm rồi mới đo.

## Kết quả đo

Model `claude-haiku-5-5`, mỗi email chạy 5 lần. Đúng nghĩa là đúng schema, đúng `request_type` và đúng `order_number`.

| Bộ email | v2 | v3 | v4 | v5 | v6 |
|---|---|---|---|---|---|
| dev (7) | 32/35 | 32/35 | 35/35 | | |
| holdout 1 (10) | 50/50 | | 46/50 | | |
| holdout 2 (10) | 26/50 | | 30/50 | | |
| dev2 = ba bộ trên (27) | 108/135 | | 111/135 | 116/135 | 124/135 |
| **holdout 3 (12)** | **42/60** | | | | **57/60** |

Điểm dev2 của v2 và v4 được cộng từ ba bộ đo riêng.

Tiêu chuẩn chốt trước khi đo holdout 3: tổng điểm cao hơn, và số email tốt lên nhiều hơn số email tệ đi. Kết quả: 5 email tốt lên, 0 email tệ đi, 7 email giữ nguyên 5/5.

## Giới hạn

- Holdout 3 chỉ có 12 email do AI viết, không phải email thật. Một nửa là kiểu có phương án dự phòng, nên mức tăng 70% lên 95% không đại diện cho mọi email.
- AI viết holdout 3 khi đã biết các ví dụ trong v6. Nhãn do mình chốt, nhưng 3 nhãn được sửa sau khi AI chỉ ra chỗ trái với quy tắc.
- v6 vẫn có lỗi đã biết: email than phiền về vỏ chuối trong cửa hàng chỉ đúng 2/5, còn lại bị nhận nhầm thành `spam`. Email "refund, unless there's a sale" chỉ đúng 1/5.
- v6 có 6 ví dụ, nhiều hơn mức gợi ý 3–5.
- Chưa thử cách khác: viết thẳng quy tắc "chọn mục đích chính" vào instructions.

## Ý cần nhớ

1. **Đa dạng** là có ví dụ đối lập: gần giống nhau nhưng khác nhãn. Nhiều ví dụ cùng kiểu có thể dạy sai.
2. Model bắt chước cả lỗi nhỏ trong ví dụ, như `"null"` có ngoặc kép hay dấu cách thừa.
3. Dev để xem lỗi và sửa. Holdout để chấm. Đã xem lỗi của holdout rồi thì nó thành dev, phải làm bộ mới.
4. Chốt nhãn và tiêu chuẩn chấm trước khi đo.
5. Thêm ví dụ có thể làm hỏng chỗ đang tốt, nên phải đo lại tất cả.

## File trong bài

- `prompt.v2.md` đến `prompt.v6.md`: các phiên bản prompt. v6 là bản cuối.
- `labeling-rules.md`: quy tắc gắn nhãn và tiêu chuẩn chấm.
- `cases_*.json`: các bộ email có nhãn.
- `run.py`: script đo điểm, ví dụ `py run.py holdout3 prompt.v2.md prompt.v6.md`.
- `results.*.json`: kết quả chi tiết của từng lần đo.
- `schema.json`: quy định format của output.
