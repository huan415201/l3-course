# Bài 18: Tool schema và vòng lặp gọi tool (T01)

**Yêu cầu:** thiết kế tool có tên, mô tả, kiểu dữ liệu và lỗi rõ ràng. Nộp tool schema và log gọi tool.

**Tình huống:** khách gửi email hỏi đơn, hỏi hàng và xin hoàn tiền. Claude yêu cầu chạy tool, code của mình (host) kiểm tra, chạy, rồi trả kết quả.

**Kết quả chính:** bốn tool ở strict mode chạy được với Claude Haiku 5.5. Trong lần đo cuối, 28/30 lượt đúng về đề xuất hoàn tiền. Hai lượt sai đều bị gắn cảnh báo cho nhân viên. 49 test qua.

## Từng bước

### 1. Model yêu cầu, host mới chạy
- **Mình trả lời đúng:** lúc host nhận `tool_use` thì chưa có đề xuất nào được tạo.
- Một tool `check_amount` kèm lời dặn "luôn gọi trước" vẫn là soft limit, vì model quyết định có gọi hay không. Quy tắc phải nằm trong chính tool `propose_refund`.

### 2. Lời báo lỗi
- **Mình viết ban đầu:** "Đơn này đã được hoàn". Model có thể hiểu là yêu cầu vừa rồi đã hoàn xong.
- Lỗi tốt nói ba điều: việc đã xảy ra chưa, sai ở đâu, nên làm gì tiếp.
- "Không có" và "chưa kiểm tra được" là hai sự thật khác nhau. Lúc đầu mình viết lẫn hai cái này.

### 3. Thiết kế input
- **Mình chọn** `check_stock` nhận tên hoặc mã sản phẩm trong một field. Khớp hơn 3 sản phẩm thì hỏi lại khách.
- **Mình chọn** `propose_refund` nhận tên game thay vì số tiền. Code tính tiền, nên model không còn chỗ để điền sai số.
- Field có thể `null` để model nói được "khách chưa nói rõ".

### 4. Mỗi đơn một đề xuất
- Idempotency key chỉ chặn được việc gọi lại cùng một yêu cầu. Hai email khác nhau cần thêm quy tắc.
- **Mình chọn** cập nhật đề xuất cũ nếu nhân viên chưa mở ra xem.
- **Mình nghĩ ban đầu** là dặn trong skill phải gọi `get_order`, rồi tự nhận ra đó vẫn là lời dặn. Bản đúng: model phải ghi `pending_proposal_id`, thiếu hoặc sai thì tool không sửa gì.

### 5. Host và giới hạn
- **Mình chọn** tối đa 10 `tool_use` mỗi email, vì email mẫu ba việc cần 4. Trong các lần đo, nhiều nhất cũng là 4.
- Chạm giới hạn thì gọi lần cuối với `tool_choice: none`. Lúc đầu mình chọn ép gọi `check_stock`, nhưng như vậy model không viết được thư.

### 6. Đọc log thật và sửa
- Thư viết "đã chuyển cho nhân viên" trong khi không ai được báo. **Mình chọn** đổi quy tắc: đơn đã hoàn một lần thì từ chối luôn. Ở những chỗ tool còn hứa nhân viên sẽ xem, code ghi vào `needs_staff`.
- Khách chỉ viết "Cho tôi hoàn tiền đơn ORD-10001" mà model tự đề xuất hoàn cả hai game. **Mình chọn** bắt model trích nguyên văn email, và gắn cảnh báo khi câu trích không nhắc tên game.

## Kết quả đo

Đáp án được commit trước lần đo đầu và không sửa sau đó. "Đúng tool" là gọi đúng y danh sách trong đáp án.

| Lần đo | Thay đổi trước khi đo | Đúng tool | Đúng đề xuất |
|---|---|---|---|
| 1 | Bản đầu | 11/15 | 15/15 |
| 2 | Từ chối hoàn lần hai, báo nhân viên | 11/15 | 14/15 |
| 3 | Thêm `customer_quote` | 23/30 | 29/30 |
| 4 | Thêm cảnh báo | 22/30 | 28/30 |

- Mọi lượt sai đề xuất đều ở email không nói game nào: 4/18 lượt model tự chọn cả hai game.
- **Trích dẫn không làm lỗi này giảm.** Model trích "Cho tôi hoàn tiền đơn ORD-10001", câu có thật nhưng không nhắc game nào.
- Email của đơn đã hoàn: 18/18 lượt model vẫn gọi `propose_refund` và bị tool từ chối. Đáp án của mình là không gọi, nên các lượt này tính là sai tool dù không gây hại.
- Lần đo 1 có một lượt model quên `check_stock`, và thư không nhắc gì tới tồn kho.
- Tổng chi phí khoảng 0,07 USD.

## Giới hạn

- Chỉ có 5 email, và mình đã sửa thiết kế theo chúng, nên đây là tập dev. Bài 19 phải dùng email mới.
- `get_order` chưa kiểm tra đơn có phải của người gửi không. Phần này làm ở T03.
- Chưa có màn hình duyệt, nên cảnh báo mới chỉ nằm trong dữ liệu.
- Cảnh báo chỉ tìm chữ. Với câu "đừng hoàn Hades", nó vẫn thấy tên game và không cảnh báo.
- Đề xuất và idempotency key nằm trong bộ nhớ, tắt chương trình là mất.
- Giới hạn, retry và lỗi quyền mới được test bằng model giả. Chưa gặp trong lần chạy thật.
- Chưa có tool `search_policy`.
- Skill `refund-proposal` vẫn theo quy tắc cũ cho đơn đã hoàn.

## Ý cần nhớ

1. Model đề nghị, host quyết định và chạy.
2. Thứ gì code tính được thì đừng bắt model điền.
3. Muốn chắc model đã xem một thông tin, hãy bắt nó ghi lại thứ chỉ có trong thông tin đó.
4. Strict mode bảo đảm hình thức, không bảo đảm sự thật.
5. Lỗi của model phải bị chặn lại hoặc được nhìn thấy.

## File trong bài

- `tools.json`: schema của bốn tool.
- `tools.py`, `store.json`: code của tool, quy tắc và dữ liệu giả.
- `host.py`, `system.v1.md`: vòng lặp, giới hạn, log và system prompt.
- `emails.json`: năm email và đáp án.
- `run.py`: chạy với Claude thật, `py -B -X utf8 run.py --runs 6`. Có tốn tiền API.
- `tool-log.jsonl`, `results.json`: log và kết quả của lần đo 4. Các lần trước nằm trong lịch sử commit.
- `test_tools.py`, `test_host.py`: test, không gọi model.
