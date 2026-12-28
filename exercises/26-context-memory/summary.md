# Bài 26: context và memory (A05)

**Yêu cầu:** context budget plan, một bản compaction summary mẫu, progress file, và trace chạy tiếp từ checkpoint.

**Tình huống:** context của agent dài ra sau mỗi lần gọi tool. Bài này tìm xem khi nào phải dọn, dọn thế nào, và những gì cần giữ lại cho phiên sau.

**Kết quả chính:** agent này chưa cần dọn context. Xóa kết quả tool cũ làm thư hỏng ở cả 4 lần. Compaction giữ đủ thông tin (8/8) nhưng tốn thêm thời gian mà bớt được rất ít. Agent có thêm progress file, memory về khách, và được viết lại plan một lần.

## Các từ cần biết

- **Context:** mọi thứ model đọc được trong một lần gọi. **Context window** là số token tối đa model chịu được. **Context budget** là mức mình tự đặt, thấp hơn nhiều.
- **Context rot:** context càng dài thì model càng dễ bỏ sót. Prompt caching giảm tiền nhưng không giảm context rot.
- **Tool result clearing:** bỏ nội dung kết quả tool cũ. **Compaction:** thay các lượt cũ bằng một bản tóm tắt.
- **Checkpoint:** toàn bộ state để chương trình chạy tiếp. **Progress file:** bản ghi ngắn để phiên khác hiểu tình hình.
- **Long-term memory:** thông tin về khách được giữ qua nhiều email.
- **Replan:** lập lại plan khi plan cũ không còn đúng.

## Từng bước

### 1. Context budget
- **Mình chọn** budget cao hơn mức đang dùng nhưng không gần context window, vì context rot. Số đầu tiên là 8.000 token, bắt đầu dọn ở 6.000.
- Lúc đầu mình chọn compaction trước, rồi đổi sang xóa kết quả tool cũ trước theo lời khuyên của Claude.

### 2. Xóa kết quả tool cũ: không dùng
- Bản đầu tự sửa kết quả cũ thì API trả lỗi 400, vì Haiku 5.5 gắn phần suy nghĩ với đúng nội dung đứng trước. Bản sau để Claude API tự xóa.
- Đo: 0/4 lần đạt, trong khi không dọn thì 4/4. Hai lần agent mất thông tin rồi hết lượt gọi tool. Hai lần còn lại thư chỉ thiếu một giá.
- Lời khuyên của Claude không hợp với agent này, vì mọi kết quả đều còn cần tới lúc viết thư.
- **Mình chọn** tăng budget lên 12.000 và bỏ bước xóa.

### 3. Compaction: đã thử, chưa bật
- **Mình chia** việc giữ thông tin: lời khách, giá, các mã và trạng thái plan do code chép lại, còn lý do thì để model viết.
- Đo: 8/8 lần đạt, không phải tra lại. Nhưng lần gọi cuối chỉ ngắn đi khoảng 370 token, và tổng thời gian tăng từ 8,5 lên 14,0 giây.
- **Mình quyết định** không bật, vì context đang gọn sẵn. Code chỉ ghi cảnh báo khi vượt 9.000 token.

### 4. Progress file và chạy tiếp
- **Mình chọn** chỉ ghi progress file khi agent dừng, vì giữa chừng đã có checkpoint. Chuyển cho nhân viên cũng tính là dừng.
- Trong `resume-trace.jsonl`, chương trình bị tắt sau khi tạo đề xuất. Bật lại thì agent chỉ viết nốt thư, và vẫn chỉ có một đề xuất.

### 5. Memory về khách
- **Mình chọn** nhớ sở thích game và mức giá khách muốn, và chỉ lưu điều khách nói thẳng.
- **Mình xếp** `remember` và `recall` ở mức trung bình, `allow`.
- Code lấy khách từ người gửi email, kiểm tra câu trích có thật, ghi nguồn và ngày. Giá trị mới thay giá trị cũ.
- Đo 7 tình huống, mỗi tình huống 3 lần: memory đúng 21/21 ở cả hai lần đo.

### 6. Replan
- Khách hỏi "game mình thích còn hàng không" thì chỉ 1/3 lần có thư. Plan được lập khi chưa biết tên game, nên cửa kiểm tra coi việc đó mãi chưa xong.
- **Mình chọn** cho lập lại plan một lần, thay vì đưa memory vào mọi email. Sau đó đạt 3/3.
- Code không nhận plan mới nếu nó bỏ việc, đổi việc hoàn tiền, hoặc có tên game không có trong dữ liệu.

### 7. Prompt cache (thêm sau, ngày 2026-12-28)
- **Prompt cache:** API giữ lại phần đầu giống hệt giữa các lần gọi. Lưu lần đầu đắt hơn 25%, đọc lại chỉ tốn 10% giá thường.
- Hàm tính tiền cũ coi mọi token input cùng một giá, nên phải sửa trước khi đo. Nếu không, giới hạn 0,005 USD cũng sai.
- **Mình chốt** ba tiêu chí trước khi đo, trong `cache-criteria.md`: tiền giảm ít nhất 10% kể cả khi cache còn trống, số lần đạt không giảm, không chậm thêm quá 1 giây.
- Đo 18 lần: tiền giảm 13% khi cache còn trống và 36% khi đã có sẵn. Cả hai cách đều đạt 9/9, thời gian 9,1 so với 9,2 giây.
- **Mình quyết định** bật cache cho agent chính.

## Giới hạn

- Cache chỉ được đo trên 3 email cùng loại việc. Chỉ 1 trong 9 lần thật sự bắt đầu với cache trống, các lần còn lại được tính lại từ số token. Email chỉ cần một lần gọi model có thể đắt hơn một chút khi cache còn trống.
- Bước lập plan và subagent chưa dùng cache.
- Mỗi cách chỉ được đo 3 đến 8 lần, trên một email hoặc bảy tình huống. Các tình huống đã được dùng để sửa agent nên là dev, chưa có holdout.
- Compaction bị ép chạy sớm, vì chưa email nào chạm 9.000 token. Phép đo chưa cho biết nó có lợi hay không khi context dài thật.
- Còn thư nói "đã ghi nhận" điều không được lưu: 1/3 lần ở tình huống khách nói không thích một game.
- Code kiểm tra câu trích có thật, không hiểu được nghĩa của nó. Memory chưa có hạn dùng, chưa có cách để khách xem hay xóa.
- Số thẻ được che trong thư, ghi chú và progress file, nhưng email gốc trong database vẫn còn. Lần đo thứ hai có một thư chép số thẻ, sau đó phần che mới được thêm và chỉ được thử bằng test.
- Trong một lần của tình huống hỏi lại sở thích, agent vẫn bỏ qua việc kiểm tra tồn kho dù đã biết tên game.
- Context editing của Claude API đang beta. Phần này chỉ có trong bản thử.

## Ý cần nhớ

1. Chỉ xóa thông tin mà các bước sau không cần nữa.
2. Đo trước khi thêm phần phức tạp. Không có lợi thì không bật.
3. Khi tóm tắt, thứ không được sai thì code chép lại, model chỉ viết phần diễn giải.
4. Checkpoint cho chương trình đọc, progress file cho phiên khác đọc. Trạng thái trong đó có thể đã cũ.
5. Memory phải có nguồn, có ngày, tách riêng từng khách, và không lẫn suy đoán.
6. Plan được viết lúc chưa biết hết, nên cần cho sửa, nhưng sửa trong giới hạn do code đặt.

## File trong bài

- `context-budget.md`: context budget plan.
- `compaction.py`, `measure_compaction.py`, `compaction-results.json`, `compaction-summary.md`: compaction, kết quả đo và bản tóm tắt mẫu.
- `clearing.py`, `measure_clearing.py`, `clearing-results.json`, `long-email.json`: bản thử xóa kết quả tool, không được dùng.
- `progress.py`, `progress-example.md`: progress file, cảnh báo context dài và phần che số thẻ.
- `resume_demo.py`, `resume-trace.jsonl`: tắt ngang rồi bật lại.
- `memory.py`, `memory-cases.json`, `measure_memory.py`, `memory-results.json`, `memory-results.v2.json`: memory về khách.
- `replan.py`, `replan.v1.md`: lập lại plan. Cửa kiểm tra nằm ở `planning.py` của bài 23.
- `cache-criteria.md`, `prompt_cache.py`, `measure_cache.py`, `cache-results.json`: prompt cache và kết quả đo. Cách tính tiền nằm ở `tracing.py` của bài 22.
- `test_*.py`: test không gọi API.
- `harness.json` của bài 25 có thêm quyền cho `remember` và `recall`. `resume.py` và `planning.py` của bài 23 được sửa để nhận replan.
