# Bài 36: voting ở bước đọc email (W02)

**Yêu cầu:** làm một workflow chạy song song hoặc có evaluator, rồi so chất lượng với chi phí.

**Kết quả chính: voting đạt cả hai điều kiện mình chốt trước, nhưng chỉ vừa đủ.** Trên 24 email khó, số lần đọc sai lọt qua giảm từ 12,0% xuống 5,6%, và số email chuyển thừa cho nhân viên không tăng. Bước đọc tốn gấp 3 lần tiền. Mình quyết định dùng voting cho mọi email đi vào workflow.

## Các từ cần biết

- **Sectioning:** chia việc thành các phần khác nhau, chạy cùng lúc rồi ghép lại.
- **Voting:** làm cùng một việc nhiều lần rồi so các câu trả lời.
- **Fan-in:** bước gộp kết quả của các nhánh song song.
- **Majority và unanimous:** lấy theo đa số, và đòi mọi phiếu giống nhau (đồng thuận).
- **Race condition:** lỗi khi nhiều luồng cùng ghi vào một chỗ và ghi đè lên nhau.

Routing khác sectioning ở chỗ: routing chỉ chạy **một** nhánh, sectioning chạy **mọi** nhánh.

## Từng bước

1. **Mình chọn** voting, vì repo đã có sectioning (bài 31) và evaluator (bài 33).
2. **Mình chọn** quy tắc đồng thuận. Ở bộ dev của bài 35 có một email mà đa số lại sai, và email chuyển nhầm cho nhân viên thì ít hại hơn thư sai ý.
3. **Mình chốt** điều kiện: đọc sai lọt qua giảm ít nhất một nửa, chuyển thừa tăng không quá 10 điểm phần trăm, chấp nhận đắt hơn agent.
4. **Mình duyệt** 24 email và đáp án. Tất cả được commit trước khi đo.
5. Mỗi email được đọc 9 lần. Cách đọc một lần tính trên 216 lần đọc, voting tính trên 72 nhóm 3 lần.

## Kết quả

| | Đọc 1 lần | Voting 3 lần |
|---|---|---|
| Đọc sai lọt qua | 26/216 (12,0%) | **4/72 (5,6%)** |
| Chuyển thừa cho nhân viên | 9/135 (6,7%) | 3/45 (6,7%) |
| Tiền của bước đọc mỗi email | 0,00025 USD | 0,00076 USD |
| Thời gian của bước đọc | 1,4 giây | 1,6 giây |

## Chuyện gì đã xảy ra?

- Mọi lần lọt đều thuộc 4 email có đáp án `unclear`.
- **v16, "Hades có hay không shop?":** sai cả 9 lần với confidence từ 0,9, nên voting không chặn được. Voting không sửa được lỗi lần nào cũng xảy ra.
- **v19, "Mình mua nhầm Hades rồi...":** lọt 4/9 lần đọc, voting chặn cả 3 nhóm. Đây là lỗi đáng ngại nhất, vì workflow có thể tạo đề xuất hoàn tiền mà khách không yêu cầu.
- **v20 và v23:** lọt 13/18 lần đọc, voting để lọt 1/6 nhóm. Email không có tên game nên workflow sẽ hỏi lại khách, ít hại hơn.
- **Voting không hoạt động theo cách mình nghĩ.** Không nhóm nào bị chặn chỉ vì các nhãn khác nhau. Nhóm nào chặn được lỗi cũng có ít nhất một lần đọc dưới ngưỡng 0,7. Nhãn gần như không đổi, còn confidence dao động, nên đọc 3 lần cho thêm cơ hội thấy model không chắc.

## Kết luận

- `voting.py` có `handle_email`: workflow của bài 35 với bước đọc có voting. Ba lần đọc dùng chung ngân sách của email, và phiếu được ghi vào trace.
- Voting đổi tiền lấy độ tin cậy, còn thời gian tăng rất ít vì chạy song song.
- Ước tính mỗi email của workflow tăng từ khoảng 0,0004 lên 0,0009 USD, cao hơn agent ở bài 35 (0,0006 USD). Workflow không còn rẻ hơn agent. Mình chấp nhận điều này để ưu tiên chất lượng.

## Chạy thử cả workflow

Ba email được chạy với model thật, và trace nằm trong `traces/`. Đây là kiểm tra phần ghép, không phải phép đo.

- **v02:** ba phiếu `stock`, đi vào workflow, thư đúng giá và tồn kho. Tốn 0,0007 USD.
- **v12:** ba phiếu `many`, đi tới agent, và agent trả lời cả hai yêu cầu. Tốn 0,0031 USD.
- **v19:** phiếu là `unclear`, `unclear` và `refund` với confidence 0,9. Email chuyển cho nhân viên. Nếu chỉ đọc một lần và gặp đúng phiếu thứ ba thì email đã đi vào đường hoàn tiền.

## Giới hạn

- Khác biệt chỉ đến từ 3 email (v19, v20, v23). Voting lọt thêm 1 nhóm nữa là không đạt.
- Email do Claude Code soạn và cố ý khó, nên các tỷ lệ này không nói lên tỷ lệ lỗi với email thật.
- Chỉ đo bước đọc. Chưa đo lại chất lượng thư, và chưa so cả workflow có voting với agent.
- Email hỏi cả giá lẫn tồn kho có hai nhãn đều đúng. Các lần đọc chọn nhãn khác nhau thì email bị chuyển cho nhân viên dù không lần nào sai. Bộ này không có email như vậy.
- Mỗi lần đọc có lượt gọi lại riêng khi API lỗi, nên lúc API hỏng thì số lần gọi tăng theo số phiếu. Thời gian và tiền của cả email vẫn bị giới hạn.
- 24 email này đã thành bộ dev.

## Chi phí

Lần đo tốn 0,055 USD, và lần chạy thử tốn 0,005 USD.

## File

| File | Nội dung |
|---|---|
| `criteria.md`, `holdout.json` | Điều kiện, email và đáp án, commit trước khi đo |
| `voting.py` | Đọc 3 lần, gộp phiếu, và gắn vào workflow |
| `measure.py`, `results.json` | Script đo (có gọi API) và mọi lần đọc |
| `run_traces.py` | Chạy thử cả workflow với model thật, có gọi API |
| `traces/` | Trace và thư của ba email chạy thử |
| `test_voting.py` | Test, không gọi API |
