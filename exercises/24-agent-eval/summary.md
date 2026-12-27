# Bài 24: đánh giá agent (A03)

**Yêu cầu:** một báo cáo đánh giá agent và sổ ghi các lần nhân viên duyệt.

**Tình huống:** ở bài 23, code chấm 20/20 lần đạt. Nhưng khi đọc lại thư thì thấy có thư lẫn lời nội bộ, và nhiều thư hứa những việc mà không ai được giao làm. Điểm cao chỉ nói về những gì mình đã nghĩ tới để chấm.

**Kết quả chính:** bộ đề có 7 email, mỗi email chạy 5 lần. Lần đo cuối, cả 7 email đạt đủ 5/5 lần (pass^5). Trên đường đi, việc đọc thư tìm ra hai kiểu lỗi mà điểm 35/35 đã giấu, và một lần chính chương trình chấm mới là bên sai.

## Các từ cần biết

- **Task:** một email kèm đáp án. **Trial:** một lần chạy email đó.
- **Transcript:** mọi thứ agent đã làm và viết ra. **Outcome:** thứ còn lại thật sự, ví dụ đề xuất trong database.
- **Grader:** bên chấm điểm, có thể là code, một model khác (LLM judge) hoặc con người.
- **pass@k:** có ít nhất một lần đúng trong k lần. **pass^k:** cả k lần đều đúng.
- **Regression:** email agent đã làm tốt, chạy lại để biết có bị hỏng đi không. **Capability:** email khó, để biết agent làm được tới đâu.

## Từng bước

### 1. Lời hứa trong thư
- Thư hay viết "nhân viên sẽ liên hệ bạn sau khi duyệt". **Mình chọn** làm cho lời hứa thành thật: sau mỗi quyết định, code tạo việc báo kết quả cho khách.
- **Mình đặt quy tắc:** hứa về hoàn tiền thì phải có đề xuất trong database, hứa việc khác thì nhân viên phải được báo.
- **Mình chọn** để một model khác nhận ra lời hứa, vì tìm chữ "liên hệ" thì vừa bỏ sót vừa báo nhầm.

### 2. Chấm người chấm
- 35 thư cũ được gắn nhãn trước, rồi so với judge. Các câu khó do mình quyết định.
- Lần đầu, Haiku giống nhãn 28/35 và Sonnet 31/35, đều chưa đạt mục tiêu 32. Một nhãn hóa ra bị sai và được sửa sau khi xem kết quả.
- Sau khi sửa lời dặn, cả hai đạt 34/35. Haiku bỏ sót một lời hứa, Sonnet báo nhầm một thư. **Mình chọn Sonnet**, vì bỏ sót nguy hiểm hơn.

### 3. Bộ đề
- **Mình chọn** pass^k, vì mỗi khách chỉ nhận một lá thư từ một lần chạy.
- **Mình nghĩ ra** ba tình huống mới: gõ sai một số trong mã đơn, game tên "I Want To Refund", và email có 10 yêu cầu vô lý.
- Email có quá 8 việc thì **mình chọn** chuyển cho nhân viên.

### 4. Đọc thư, rồi sửa agent
- Lần đo đầu ra 35/35, nhưng có 2 thư bị bọc trong thẻ `<email>`, một thư còn lẫn lời nội bộ. Thêm hai mục chấm thì chỉ còn 5/7 email đạt pass^5.
- **Mình chọn** cho code bắt thẻ, judge bắt lời nội bộ, và trả thư có thẻ lại cho model viết lại một lần.
- Viết lại chỉ sạch 6/10 thư, vì model vẫn muốn nói với nhân viên mà chỉ có một chỗ để viết. Tách thành `letter` và `note_for_staff` thì sạch 10/10.
- **Mình hỏi** model có nhớ lỗi để lần sau tránh không. Không: góp ý chỉ nằm trong context của email đó.

### 5. Chương trình chấm cũng có lỗi
- Email Doom Eternal tụt xuống 3/5. **Mình nhận ra** agent làm đúng, còn chương trình chấm sai vì bỏ qua mọi lời nhắn của agent.
- Giờ judge so lời hứa với lời nhắn. Judge này được thử trước trên 9 cặp, có cả cặp cố ý ghép lệch: đúng 27/27.

### 6. Sổ duyệt
- **Mình chọn** ghi: nhân viên nào, lúc nào, công việc gì. Sổ thêm quyết định và lý do, để sau này còn giải thích được cho khách.
- **Mình chọn** không cho sửa sổ. Ghi nhầm thì thêm một dòng đính chính, dòng cũ vẫn còn.
- Không duyệt được hai lần. Tiền, trạng thái và sổ được lưu cùng lúc hoặc không lưu gì.

## Báo cáo đo

Agent dùng Haiku 5.5, judge dùng Sonnet 5.6. Mỗi lần đo là 35 lần chạy. Đáp án được commit trước khi đo.

- **Lần 1** (`eval-results.json`): chấm ban đầu 7/7 email đạt pass^5. Chấm lại với hai mục mới: 5/7.
- **Lần 2** (`v2`), thư có thẻ được viết lại: 6/7. Hai thư mở đầu bằng "Thư gửi khách:".
- **Lần 3** (`v3`), tách hai field: 7/7. Nhưng 27/30 thư có lời nhắn cho nhân viên, phần lớn thừa.
- **Lần 4** (`v4`), chỉ nhắn khi nhân viên có việc phải làm: chấm ban đầu 6/7, chấm lại bằng judge mới 7/7. Lời nhắn còn 18/30.
- **Lần 5** (`v5`), cùng agent với lần 4: 7/7. Lời nhắn 22/30.
- Lần 5 mất trung bình 7,1 giây và 0,0016 USD mỗi email, chậm nhất 10,1 giây.
- Hoàn tiền không qua duyệt: không có lần nào. Agent không có tool để hoàn tiền.

## Giới hạn

- Bộ đề đã được dùng để sửa agent nên là dev. Chưa có holdout, nên chưa biết agent làm tốt tới đâu với email lạ.
- 5/5 chưa chứng minh agent luôn đúng. Agent chỉ đúng 87% mỗi lần vẫn có khoảng một nửa cơ hội được 5/5.
- Nhiều nhãn do Claude soạn nháp. Mình chỉ quyết định các câu khó.
- Judge bắt lời nội bộ giống nhãn 65/65 thư, nhưng chỉ có 3 thư thật sự có lỗi này.
- Agent chưa theo tốt quy tắc nhắn nhân viên: vẫn nhắc duyệt đề xuất, và có lần nhắn "Không có việc gì cần làm thêm".
- Khi chạy thật, code chỉ bắt được thẻ. Lời nội bộ không có thẻ thì chỉ được phát hiện lúc đo.
- Sổ duyệt mới là code và dữ liệu giả, chưa có màn hình và chưa kiểm tra ai được quyền duyệt. Người có quyền mở file database vẫn xóa được trigger.

## Ý cần nhớ

1. Điểm cao chỉ nói về những gì mình đã chấm. Muốn tìm lỗi mới thì phải đọc thư.
2. Code chấm phần chắc chắn, judge chấm phần phải hiểu nghĩa, con người đặt điểm chuẩn cho judge.
3. Điểm tụt thì tìm xem agent sai hay chương trình chấm sai, rồi mới sửa.
4. Góp ý chữa được một lá thư, sửa thiết kế mới chữa được nguyên nhân.
5. Sổ duyệt chỉ ghi thêm, không sửa.

## File trong bài

- `tasks.json`, `evaluate.py`, `eval-results*.json`: bộ đề, script đo và kết quả kèm transcript.
- `promises.py`, `judge.py`, `judge.v1.md`, `judge.v2.md`, `letters.json`, `judge-results*.json`: chấm lời hứa và thử judge.
- `internal_judge.py`, `internal.v1.md`, `internal-labels.json`, `internal-results.json`: tìm lời nội bộ.
- `backing_judge.py`, `backing.v1.md`, `backing-cases.json`, `backing-results.json`: so lời hứa với lời nhắn cho nhân viên.
- `measure_rewrite.py`, `rewrite-results*.json`: cố ý làm bẩn thư rồi xem model viết lại.
- `approval.py`, `approval_demo.py`, `approval-log.json`: duyệt đề xuất và sổ duyệt.
- `test_promises.py`, `test_evaluate.py`, `test_approval.py`: test không gọi API.
- Phần sửa agent nằm ở bài 23: `answer.py`, `planning.py`, `resume.py`.
