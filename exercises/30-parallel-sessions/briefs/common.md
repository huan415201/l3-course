# Phần chung của ba brief

Đọc cùng với brief riêng của bạn. Khi hai bên khác nhau thì dừng và hỏi, đừng tự chọn.

## Bối cảnh

Ứng dụng là trợ lý trả lời email cho cửa hàng game. Agent chính đọc email và viết thư. Ba agent con chỉ tra cứu rồi báo lại. Bạn là một trong ba session đang chạy song song, mỗi session viết code cho một agent con, trong worktree và branch riêng.

## Đọc trước khi viết

1. `CLAUDE.md` và mục 11 của `docs/design.md`.
2. `exercises/30-parallel-sessions/working-agreement.md`.
3. `contract.py`, `reader.py` và `report-rules.md` trong cùng thư mục: interface và phần nền đã chốt.
4. `test_reader.py`: có một agent mẫu tên `Sample` và cách viết test bằng model giả.

## Ngoài phạm vi

- Không sửa file nào ngoài thư mục của bạn, kể cả `README.md`, `harness.json`, `contract.py` và `reader.py`.
- Không cài thêm thư viện, không push, không mở PR, không merge vào branch chung.
- Không viết lại thứ `reader.py` đã làm: giới hạn thời gian, số lần giao, evidence log, trace.

## Kết quả phải có

Trong thư mục của bạn:

1. File định nghĩa: cấu hình và system prompt. `report-rules.md` được code gắn thêm vào sau, nên không chép lại nội dung đó.
2. File code có một lớp kế thừa `Reader`.
3. File test dùng model giả, không gọi API.
4. `report.md`, tối đa 40 dòng, bằng tiếng Việt: đã làm gì, liên quan tới chức năng nào khác, còn thiếu gì, đã chạy thử với Claude thật mấy lần và kết quả ra sao. Mỗi kết luận kèm bằng chứng, như tên test hoặc dòng trace. Không chép toàn bộ quá trình làm.

## Giới hạn công sức

- Mỗi test hỏng được sửa tối đa 3 lần. Một lần là một lần sửa code rồi chạy lại đúng test đó.
- Chạy thử với Claude thật bằng `try_agent.py` tối đa 5 lần, vì có tốn tiền.

## Khi nào dừng

- **Đã xong:** đạt definition of done trong thỏa thuận làm việc. Dừng ở đó, không làm thêm.
- **Bị chặn:** cần đổi thứ ngoài thư mục, hoặc brief có chỗ mâu thuẫn. Báo đang vướng ở đâu, vì sao, và đề nghị đổi thế nào. Không viết cách đi vòng.
- **Hết giới hạn:** commit phần đã làm được, rồi báo số lần thử, lỗi gì, đã thử cách gì, phần nào đã xong, và nghi nguyên nhân là gì. Ghi rõ đó là phỏng đoán.

Không sửa hay xóa một test chỉ để nó đạt. Nếu cho rằng test sai thì báo.

## Trước khi báo xong

1. Xem branch chung `exercise/30-parallel-sessions` có commit mới không. Có thì merge vào branch của bạn.
2. Chạy test của bạn, cùng `test_contract.py`, `test_evidence.py` và `test_reader.py`.
3. Commit hết. `git status` không còn file nào.

Chạy Python bằng `py -B -X utf8 <file>`.
