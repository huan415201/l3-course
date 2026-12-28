# Phân tích nguyên nhân gốc: mất giới hạn khi lập plan

**Trạng thái:** đã sửa. Bài kiểm tra gắn với lỗi: `test_call_limits.py`.

## Chuyện gì xảy ra

Mỗi lần gọi model phải có `max_tokens` là 2.000 và `timeout` bằng số giây còn lại của email. Lần gọi lập plan được gửi đi với `max_tokens` 128.000 và không có `timeout`. Lần gọi lập lại plan (replan) cũng bị.

**Tìm ra bằng cách nào:** người học hỏi về các số tiền trong trace đầu tiên trên LangSmith, và ảnh chụp có dòng `max_tokens 128000`. Trace JSON trước đây không ghi giới hạn của lần gọi lập plan, nên không thể thấy.

**Có từ khi nào:** từ bài 23 (27/12/2026) với plan, và từ bài 26 (28/12/2026) với replan.

## Ảnh hưởng

- Chưa thấy lần chạy nào hỏng vì lỗi này. Các plan đã xem chỉ dài vài trăm token.
- Trường hợp xấu nhất, một lần lập plan có thể tốn khoảng 0,064 USD (128.000 token × 0,50 USD mỗi triệu), gấp gần 13 lần ngân sách 0,005 USD của cả email. Nó cũng có thể chạy quá giới hạn 20 giây.
- Ngân sách tiền chỉ được kiểm tra sau khi model đã trả lời, nên không chặn được lần gọi đó.

## Lần ngược tới nguyên nhân gốc

1. **Vì sao lần gọi không có giới hạn?** Yêu cầu gửi tới Claude API không chứa hai giá trị mà code đã ghi.
2. **Vì sao hai giá trị bị mất?** `with_structured_output(..., include_raw=True)` trả về một chuỗi gồm nhiều bước, trong đó model nằm bên trong một `RunnableParallel`. Bước này gọi model mà không truyền tiếp các tham số của `invoke()`.
3. **Vì sao không ai biết?** LangChain bỏ các tham số đó mà không báo lỗi hay cảnh báo.
4. **Vì sao test không bắt được?** Test dùng hàm lập plan giả, nên chưa bao giờ xem yêu cầu thật sự được gửi đi.

**Nguyên nhân gốc:** code tin rằng giới hạn đã ghi là giới hạn được áp dụng, và không có bài kiểm tra nào xem yêu cầu ở bước cuối trước khi gửi.

## Đã sửa gì

- Thêm `ask_structured` trong `exercises/23-agent-state/structured.py`. Hàm này gọi thẳng model nên giới hạn được gửi đi. Cả plan và replan đều dùng nó.
- So yêu cầu trước và sau khi sửa: chỉ `max_tokens` và `timeout` thay đổi. Prompt và cấu trúc câu trả lời giữ nguyên.

## Ngăn lỗi quay lại

- `test_call_limits.py` chạy cùng các test khác, trước khi merge.
- `check_traces.py` đọc trace trên LangSmith và báo mọi lần gọi model thiếu giới hạn. Người học chọn phát hiện sau khi chạy, thay vì chặn trước, để phần chặn không làm dừng email của khách.
- Chạy thử trên ba trace đã có: báo đúng 2/17 lần gọi, đều là lần lập plan của hai trace trước khi sửa. Trace sau khi sửa không bị báo.

## Bằng chứng

| | Trước khi sửa | Sau khi sửa |
|---|---|---|
| `test_call_limits.py` | 0/2 đạt | 2/2 đạt |
| Trace thật, lần gọi lập plan | 128.000 token, không có timeout | 2.000 token, timeout 18,6 giây |
| Trace thật, năm lần gọi còn lại | 2.000 token, có timeout | 2.000 token, có timeout |

Test được viết và commit khi còn hỏng (`5eb46d8`), rồi code mới được sửa. Mỗi bên so một trace thật.

## Giới hạn

- Test chỉ kiểm tra hai hàm đã biết. Chỗ gọi model viết sau này thì nhờ `check_traces.py` phát hiện, nhưng chỉ sau khi đã chạy và chỉ khi có người chạy script.
- Replan chưa được xem trong trace thật sau khi sửa, chỉ có test.
- Ba judge ở bài 24 không đặt giới hạn nào. Chúng chỉ chạy lúc đo, không chạy khi xử lý email của khách.
