# Bài 14: Description và trigger (S04)

**Checkpoint:** S04 Description and trigger engineering. Artifact: bộ câu thử, confusion matrix với sibling skills, description trước và sau.

**Tình huống:** shop có 4 skill. Agent phải chọn đúng skill cho từng tin nhắn của khách, chỉ dựa vào `name` và `description`.

**Kết quả chính:** trên holdout set, `refund-proposal` bản v3 có precision 34/35 và recall 34/36. Bản v1 là 32/32 và 32/36. v3 đạt ngưỡng tạm 90% ở cả hai chỉ số.

## Từng bước

### 1. Vẽ ranh giới
- **Mình quyết định** ba trường hợp khó: hỏi quy định trả hàng thuộc `policy-lookup`; hỏi tiến độ hoàn tiền và xin đổi sản phẩm thì không có skill phù hợp.
- Quy tắc nằm ở `boundary.md`.

### 2. Tạo và label câu thử
- Một phiên `claude-sonnet-5-6` riêng viết 48 tin nhắn, chia ngẫu nhiên thành 24 câu dev và 24 câu holdout. Mỗi bộ có 12 câu nên gọi và 12 câu không nên gọi.
- **Mình label** cả 48 câu, khớp hoàn toàn với ý định của phiên viết câu.

### 3. Sửa description từ lỗi trên dev set
- **v2:** mình đề xuất loại câu hỏi trạng thái hoàn tiền. Claude thêm trường hợp khách xin trả hàng dưới dạng câu hỏi.
- **v3:** câu xin trả hàng vẫn chạy sang `policy-lookup`, vì hai description chồng lấn. **Mình thêm** ranh giới cho `policy-lookup`: không dùng khi khách muốn trả sản phẩm.
- **Mình chọn dừng ở v3** vì đã đạt ngưỡng, và chấp nhận một điểm yếu đã biết: câu xin đổi sản phẩm có thể bị gọi nhầm.

## Kết quả

Model `claude-haiku-5-5`, mỗi câu 3 lần, mỗi lần một phiên mới.

| | Dev v1 | Dev v2 | Dev v3 | Holdout v1 | Holdout v3 |
|---|---|---|---|---|---|
| Precision | 33/36 | 33/33 | 36/38 | 32/32 | 34/35 |
| Recall | 33/36 | 33/36 | 36/36 | 32/36 | 34/36 |
| Chọn đúng trong 4 skill | 56/72 | 59/72 | 60/72 | 59/72 | 64/72 |

Confusion matrix của v3 trên holdout set. Hàng là skill đúng, cột là skill agent chọn:

| | refund-proposal | game-troubleshooting | policy-lookup | stock-and-sale | không gọi |
|---|---|---|---|---|---|
| `refund-proposal` | **34** | 0 | 1 | 0 | 1 |
| `game-troubleshooting` | 0 | **6** | 0 | 0 | 0 |
| `policy-lookup` | 0 | 0 | **9** | 0 | 0 |
| `stock-and-sale` | 0 | 0 | 0 | **6** | 0 |
| Không skill nào | 1 | 0 | 5 | 0 | **9** |

## Giới hạn

- Mức cải thiện trên holdout nhỏ: recall tăng 2 lượt, đến từ 2 câu. Một phần có thể là ngẫu nhiên.
- Ngưỡng 90% là tự đặt, vì khóa học chưa cho biết "team threshold".
- Dev và holdout đến từ cùng một phiên viết câu, nên cách viết khá giống nhau.
- Script chỉ ghi skill đầu tiên được gọi. Agent có thể tự sửa sau đó, nhưng phép đo này không thấy được.
- Ba sibling skills là skill mẫu, chỉ dùng để đo việc chọn.
- `policy-lookup` còn nhận nhầm câu xin đổi sản phẩm.

## Ý cần nhớ

1. Agent chọn skill bằng `name` và `description`, và so với mọi skill đang cài.
2. Precision thấp là gọi nhầm. Recall thấp là bỏ sót.
3. Confusion matrix cho biết câu sai chạy sang skill nào, nên biết phải sửa description nào.
4. Ranh giới giữa hai skill phải được ghi ở cả hai phía.
5. Sửa một description xong phải đo lại toàn bộ, vì có thể làm hỏng câu khác.

## File trong bài

- `boundary.md`, `criteria.md`: quy tắc label và cách chấm.
- `messages.dev.json`, `messages.holdout.json`, `prompt-generator.md`: câu thử, label và đề bài tạo câu.
- `trigger-table.md`: từng câu đã thử và số lượt skill được gọi.
- `descriptions.md`, `versions.json`: các phiên bản description.
- `siblings/`: ba skill mẫu.
- `measure.py`, `results.*.json`: script đo và kết quả.
