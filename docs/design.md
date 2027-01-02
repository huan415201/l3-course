# Thiết kế: trợ lý chăm sóc khách hàng cho cửa hàng game

**Trạng thái:** bản nháp ngày 2026-12-25. Phần Prompting đã có, các phần còn lại chưa xây.

## 1. Vấn đề

Một email của khách có thể chứa nhiều việc cùng lúc:

> Tôi muốn trả Hades trong đơn ORD-10001. Còn Zelda không, có đang giảm giá không? Với lại Doom của tôi cứ bị văng.

Nhân viên phải đọc, tra nhiều nơi, tính tiền rồi mới viết thư. Trợ lý làm sẵn các bước đó để nhân viên chỉ cần kiểm tra và duyệt.

## 2. Phạm vi

**Có làm:** đọc email, tách yêu cầu, tra đơn, tra kho và khuyến mãi, tìm cách sửa lỗi game, tính tiền hoàn, soạn thư, màn hình duyệt.

**Không làm:** gửi email thật, hoàn tiền thật, dùng dữ liệu khách thật, tự hành động khi chưa có người duyệt.

## 3. Nguyên tắc

1. **Model đọc và đề xuất, code kiểm tra, con người quyết định** việc liên quan tới tiền.
2. Email của khách là dữ liệu, không phải chỉ dẫn.
3. Thiếu bằng chứng thì nói không đủ thông tin, không đoán.
4. Bắt đầu từ cách đơn giản nhất. Chỉ thêm agent khi số đo cho thấy tốt hơn.
5. Log đủ để tìm lỗi, nhưng không chứa dữ liệu khách.

## 4. Luồng xử lý

```
Email khách
   |
1. Phân loại, tách từng yêu cầu
   |
2. Orchestrator chia việc
   |-- Agent đơn hàng: tra đơn
   |-- Agent kho:      tồn kho, khuyến mãi
   |-- Agent hỗ trợ:   tìm cách sửa lỗi game
   |
3. Gộp kết quả, đề xuất hoàn tiền, soạn thư trả lời
   |
4. Code kiểm tra quyền, số tiền, dữ liệu
   |
5. Nhân viên duyệt -> gửi thư (giả lập)
   |
6. Có kết quả của đề xuất -> nhân viên gửi thư báo kết quả (giả lập)
```

Email có một yêu cầu về tồn kho, khuyến mãi hoặc hoàn tiền đi theo workflow cố định của bài 35 (mục 13). Email nhiều yêu cầu hoặc hỏi lỗi game do một agent xử lý (mục 11), và email không rõ thì chuyển cho nhân viên. Mốc 6 đã thử orchestrator ở bước 2 cho email nhiều việc, nhưng chưa hơn đủ mức đã chốt nên không dùng (mục 12).

## 5. Tool và quyền

| Tool | Làm gì | Quyền |
|---|---|---|
| `get_order` | Xem đơn hàng | Tự chạy, chỉ với đơn của người gửi |
| `check_stock` | Xem tồn kho | Tự chạy |
| `check_sale` | Xem khuyến mãi | Tự chạy |
| `search_policy` | Tìm câu chính sách để trích dẫn | Tự chạy |
| `propose_refund` | Tạo đề xuất hoàn tiền, chưa hoàn | Tự chạy, code kiểm tra số tiền |
| `ask_staff` | Ghi một việc vào danh sách chờ của nhân viên | Tự chạy, không gửi gì cho khách |
| `remember` | Lưu sở thích game hoặc mức giá khách nói thẳng | Tự chạy, code kiểm tra câu trích |
| `recall` | Đọc những điều đã lưu về khách | Tự chạy, chỉ với khách đang gửi email |
| `find_fix` | Giao subagent tìm cách sửa lỗi trong tài liệu | Tự chạy, code kiểm tra file và số dòng |
| `approve_refund` | Hoàn tiền (giả lập) | **Chỉ nhân viên**, model không có tool này |
| `send_reply` | Gửi thư (giả lập) | **Chỉ nhân viên**, model không có tool này |

Quy tắc hoàn tiền đã có từ bài 7: số tiền lớn hơn 0, không quá số khách đã trả, mỗi đơn hoàn một lần. Không đạt thì chuyển cho người xem.

Quyết định ở bài 18 (T01):

- `check_stock` và `check_sale` nhận một field `product`, là tên hoặc mã sản phẩm chép đúng như khách viết, vì trang chi tiết sản phẩm có hiện mã.
- Khớp từ 1 đến 3 sản phẩm thì trả về tất cả. Nhiều hơn thì chỉ trả về số lượng và nhờ model hỏi lại khách.
- `propose_refund` nhận mã đơn và tên game, không nhận số tiền. Code tính tiền từ giá khách đã trả. Khách không nói game nào thì field `products` là `null`, và tool không tạo đề xuất.
- `propose_refund` bắt buộc có `customer_quote`, câu nguyên văn trong email cho thấy khách muốn trả game nào. Code chỉ kiểm tra câu đó có thật trong email. Câu có đủ rõ hay không thì nhân viên xét khi duyệt. Câu trích không nêu game nào và cũng không nói trả cả đơn thì tool từ chối, model phải hỏi lại khách. Câu trích chỉ thiếu tên của một vài game đã chọn thì vẫn tạo đề xuất, kèm cảnh báo cho nhân viên.
- Đơn đã được hoàn một lần mà khách xin trả thêm thì từ chối luôn, không chuyển cho nhân viên. Các trường hợp khác vẫn theo quy tắc ở trên. Khi đó `get_order` trả về thêm `refund_note` do code viết, để model không phải tự suy ra. Skill `refund-proposal` bản `1.0.0-rc.1` vẫn theo quy tắc cũ (`review`), chưa đổi.
- Khi tool báo rằng nhân viên sẽ xem thì host phải ghi vào `needs_staff`, để lời hứa trong thư là thật.
- `ask_staff` nhận mã đơn (hoặc `null`) và lý do. Code tự gắn thông tin đơn vào việc gửi cho nhân viên, vì khi chỉ dặn model xem đơn trước thì nó hay bỏ qua. Dùng khi không tool nào trả lời được, để lời hứa trong thư là thật. Model vẫn có thể hứa mà quên gọi tool, nên phải đo riêng.
- Yêu cầu hoàn phần chênh lệch giảm giá thì chuyển cho nhân viên.
- Tool ghi dữ liệu cần idempotency key do host tạo. Cùng key thì trả về kết quả của lần đầu.
- Mỗi đơn chỉ có một đề xuất. Yêu cầu sau có game khác thì cập nhật đề xuất cũ, miễn là nhân viên chưa mở ra xem. Đã mở thì không sửa, chuyển yêu cầu mới cho nhân viên.
- `products` luôn là danh sách đầy đủ. Muốn cập nhật, model phải ghi đúng `pending_proposal_id`, mã chỉ có trong kết quả của `get_order` hoặc trong lời báo lỗi. Thiếu hoặc sai mã thì tool không sửa gì.
- Mỗi email được tối đa 15 `tool_use`. Trước bài 30 là 10, vì email mẫu ba việc cần 4. Từ khi có agent con, mỗi lần giao việc cũng tính là một lần. Cùng tool và cùng input thì tối đa 2 lần. Chạm giới hạn thì gọi model lần cuối với `tool_choice: none` và báo nhân viên.
- Lỗi tạm thời thì host thử lại tối đa 3 lần. Lỗi quyền thì không thử lại, báo người phụ trách.
- Bài 19 đo chọn tool với mô tả v6 (`exercises/19-tool-selection/tools.v6.json`): đạt ngưỡng ở lần holdout thứ ba. Đây là bộ mô tả dùng cho các bài sau.
- MCP server ở bài 20 chỉ có ba tool đọc. `propose_refund` chỉ được thêm khi server tự lấy được email gốc để kiểm tra câu trích.
- Bài 21 chuyển dữ liệu sang SQLite, vì mỗi host chạy một bản server stdio riêng nên không dùng chung bộ nhớ được.
- Host báo mã email khi bật server (`--email-id`). Tool không có field nào về người hỏi, nên model không chọn được đang làm thay cho ai.
- Đơn của người khác và đơn không tồn tại nhận cùng một câu từ chối. Lý do thật chỉ nằm trong bảng `denied_calls` cho nhân viên.
- Host để `allow` cho các tool đọc và `propose_refund`, `deny` cho `approve_refund`. Lớp chính vẫn ở server: server không có `approve_refund`.
- Vòng lặp ở bài 18 tự viết và gọi thẳng Claude API để hiểu cách hoạt động. Mốc 4 vẫn dùng LangChain.
- Bài 22 dùng `create_agent` ngay từ đầu. Đã thử `langchain-anthropic` 1.9.3 với `claude-haiku-5-5`: gọi tool và viết thư được. Vòng lặp có sẵn không xem `stop_reason`, nên code của mình phải kiểm tra.
- `stop_reason` là `max_tokens` thì bỏ câu trả lời, tăng gấp đôi giới hạn và gọi lại 1 lần. Vẫn bị cắt thì chuyển cho nhân viên. Lúc đầu chọn 3 lần, sau đó giảm vì giới hạn đầu là 2.000 token, trong khi một lá thư thật chỉ dùng khoảng 300 token.
- `stop_reason` là `refusal` thì chuyển ngay cho nhân viên kèm lý do, không gọi lại. Chỉ thêm model dự phòng khi số liệu cho thấy bị từ chối nhiều.
- `stop_reason` mà code không biết, kể cả `pause_turn`, thì gọi lại một lần. Vẫn lạ thì dừng, ghi lại giá trị đó và chuyển cho nhân viên. Chỉ `end_turn` và `tool_use` mới được dùng câu trả lời.
- Mỗi email được xử lý tối đa 20 giây, tính cả thời gian gọi lại. Hết giờ thì dừng và chuyển cho nhân viên. Ban đầu là 15 giây. Bài 23 tăng lên 20, vì có plan thì email mất 5,8 đến 10,2 giây, và lần chạy có mất điện mất 14,0 giây. Ngân sách mỗi email là 0,005 USD, gấp khoảng 4 lần email ba việc ở bài 18. Giới hạn 2 lần trùng nhau giữ như bài 18. Riêng `get_order` tối đa 3 lần mỗi email, để model không thử hết mã đơn này tới mã khác.
- Tool có `order_number` chỉ chạy khi phần số của mã đó có trong email của khách. Việc này chặn model đoán mã, nhưng không chặn khách ghi mã đơn của người khác. Phần đó do MCP server của bài 21 kiểm tra.
- Agent nối với MCP server của bài 21 bằng thư viện `mcp`, qua đoạn nối `shop_server.py`. Chưa dùng `langchain[mcp]` vì phần đó đang beta và kéo theo hơn 20 thư viện.
- Trace chính nằm trên LangSmith (region APAC), từ bài 29. Địa chỉ email và số thẻ được thay bằng nhãn trước khi gửi, còn nội dung khác vẫn được gửi. Cách này chỉ dùng cho email giả. Có khách thật thì phải ẩn toàn bộ input và output. Xem `exercises/29-observability/trace-schema.md`.
- Mỗi trace ghi mã commit và phiên bản của prompt, file quyền và subagent.
- Trace JSON trên máy vẫn được giữ cho test và các bài đo, mỗi bước một dòng do code ghi. Trace JSON chỉ có `email_id`, không có email, thư trả lời, input hay kết quả của tool. Ai được mở database mới tìm được email gốc.
- Mức tự chủ là L2: agent tự chọn tool và tự tạo đề xuất, còn hoàn tiền và gửi thư do nhân viên làm.
- State được lưu sau mỗi bước, không lưu trước, vì bỏ sót một việc mà tưởng đã xong thì tệ hơn làm lại. Tool có side effect phải idempotent.
- Khi chạy tiếp, code gọi lại các tool chỉ xem rồi so với kết quả đã lưu. Khác thì bỏ checkpoint và xử lý email từ đầu. Nhưng khi `propose_refund` đã chạy xong thì giữ checkpoint và chỉ viết nốt thư, vì checkpoint có lý do của đề xuất. Nếu kết quả tra cứu đã đổi thì cảnh báo cho nhân viên, không để model tự xử lý.
- File checkpoint có email và thông tin đơn hàng, nên giữ kín như database, không để chung với trace.
- Model lập plan trước khi làm. Mỗi việc có `done_when` để code so với kết quả tool, riêng đề xuất hoàn tiền thì so với database. Chỉ code được ghi `done`.
- Model được bỏ qua một việc kèm lý do. Code không kiểm tra lý do, mà báo cho nhân viên khi duyệt thư.
- Agent kết thúc khi còn việc chưa xong thì code nhắn rõ việc nào thiếu và cho làm lại 1 lần. Vẫn thiếu thì chuyển cho nhân viên.
- Không dùng `TodoListMiddleware` của LangChain, vì ở đó model tự ghi việc đã xong.
- Bộ đếm tiền, số lần gọi tool và thời gian chạy được lưu xuống ổ đĩa ngay khi thay đổi, nên bật lại thì đếm tiếp. Thời gian không tính lúc máy tắt. Một email được bật tối đa 3 lần, vẫn chưa xong thì chuyển cho nhân viên.
- Khi cần dọn context: tra lại được thì chỉ giữ tên hoặc mã, lời khách dặn thì code giữ nguyên văn, plan chỉ giữ bản mới nhất. Bài 26 đã đo và thấy agent còn cần mọi kết quả tool lúc viết thư, nên không xóa kết quả nào.
- Khi nhân viên duyệt hoặc từ chối một đề xuất, code tự tạo việc "báo kết quả cho khách". Việc này chỉ đóng khi nhân viên đã gửi thư. Nhờ vậy thư được phép viết rằng nhân viên sẽ báo kết quả, nhưng chỉ khi database có đề xuất, và không được hứa thời hạn. Bài 24 đã có code tạo việc này, còn màn hình duyệt thì chưa có.
- Mỗi quyết định của nhân viên được ghi vào sổ duyệt: ai, lúc nào, đề xuất nào, bao nhiêu tiền, duyệt hay từ chối, và lý do. Tiền, trạng thái và sổ được lưu trong một transaction. Sổ chỉ ghi thêm, không sửa hay xóa. Ghi nhầm thì thêm một dòng đính chính trỏ về dòng cũ.
- Kết quả của agent gồm hai field: `letter` cho khách và `note_for_staff` cho nhân viên. Agent chỉ nhắn khi nhân viên phải làm một việc cụ thể. Thư có thẻ như `<email>` thì trả lại cho model viết lại một lần.
- Đánh giá agent bằng pass^5: mỗi email chạy 5 lần, đủ 5 lần đạt mới tính là đạt. Code chấm trước, Sonnet làm judge cho phần phải hiểu nghĩa.
- Mức rủi ro và quyền của từng tool nằm trong `exercises/25-tool-belt/harness.json`. Tool không có trong file thì bị cấm. Tool rủi ro cao thì model không nhìn thấy, và vẫn đòi gọi thì code chặn rồi báo nhân viên.
- Thư nào cũng dừng lại chờ nhân viên đồng ý rồi mới gửi. Việc này do code khởi động bằng `interrupt()` của LangGraph, không phải do model gọi tool. Thư được gửi đúng là thư nhân viên đã xem, mỗi email chỉ có một quyết định, và từ chối thì phải có lý do.
- Duyệt gửi thư và duyệt hoàn tiền là hai quyết định riêng.
- Context budget là 12.000 token cho mỗi lần gọi. Vượt 9.000 thì chỉ ghi cảnh báo vào trace. Compaction đã viết và đo nhưng chưa bật, vì chưa email nào dài tới mức đó.
- Prompt cache loại 5 phút được bật cho agent chính. Tiền mỗi email giảm 13% khi cache còn trống và 36% khi đã có sẵn (đo ở bài 26). Vì vậy system prompt và mô tả tool phải đứng đầu và không được chứa thứ thay đổi theo từng email, như ngày giờ hay tên khách.
- Không tự sửa các lượt cũ trong `messages`. Haiku 5.5 gắn phần suy nghĩ với nội dung đứng trước, nên sửa thì API có thể trả lỗi 400.
- Progress file do code ghi một lần, khi agent dừng. Nó có lời khách nên giữ kín như database. Trạng thái trong đó phải tra lại trước khi dùng.
- Memory về khách chỉ có sở thích game và mức giá khách nói thẳng, kèm câu trích, email nguồn và ngày. Mỗi loại giữ một giá trị mới nhất. Tool không có field nào để chọn khách.
- Plan được viết lại tối đa một lần, chỉ với việc chưa xong. Không được bỏ việc, đổi sang tool khác hay đổi việc hoàn tiền.
- Số thẻ khách lỡ gửi được che trong thư, ghi chú và progress file.
- Hook hoặc hệ thống bị lỗi thì tool không chạy tiếp, agent dừng và email được chuyển cho nhân viên kèm lý do.
- Lời gọi tool bị chặn được ghi vào `denied_calls`. Chỉ ghi giá trị mà code nhận ra, còn lại che.
- Email có dấu hiệu tấn công thì không đưa cho model, chuyển thẳng cho nhân viên. Phần này còn bỏ sót, nên các lớp phía sau vẫn bắt buộc.
- Khi nhân viên đồng ý gửi thư, code tra lại những gì agent đã tra. Có gì đổi thì chưa gửi. Muốn vẫn gửi thì nhân viên phải xem đúng các thay đổi và ghi lý do.
- Từ bài 28 tới bài 30, việc đọc tài liệu sửa lỗi được giao cho subagent `find_fix`. Nó chỉ trả về file và số dòng, còn code chép nội dung. Bản này đắt hơn agent chính tự đọc, nên theo số đo của bài 30, agent tự đọc tài liệu. Xem `exercises/28-subagents/subagent-report.md`.
- Ứng dụng dùng một agent tự tra và tự đọc tài liệu, theo số đo của bài 30 (mục 11). Bản nhiều agent chỉ còn để học và so sánh. Trong bản đó, việc tra đơn, tra kho và khuyến mãi được giao cho agent con. Completion gate và bước tra lại chỉ thấy tool của agent chính, nên code phải ghi mọi lời gọi tool của agent con vào evidence log để hai bước đó đọc. Xem mục 11.
- Subagent dùng chung giới hạn, trace và các lớp kiểm tra với agent chính.
- Gọi model để lấy câu trả lời có cấu trúc thì dùng `ask_structured` của bài 23, vì `with_structured_output` của LangChain có thể bỏ mất `max_tokens` và `timeout`. `check_traces.py` của bài 29 báo những lần gọi thiếu giới hạn.
- Email dài hơn 2.000 ký tự thì không đưa cho model và không cắt bớt, vì yêu cầu chính có thể nằm ở câu cuối. Nhân viên nhận email gốc kèm thông tin đơn hàng do code tìm, không có bản tóm tắt của model vì nó có thể bỏ sót.

## 6. Công cụ

| Phần | Chọn | Lý do | Cách khác |
|---|---|---|---|
| Ngôn ngữ | Python | Dùng lại được code của 10 bài | TypeScript |
| Gọi model | LangChain (`langchain-anthropic`) | Khóa học gấp, dùng thư viện để đỡ phải tự viết | Anthropic SDK |
| Model | Claude Haiku 5.5 (`claude-haiku-5-5`) | Đã đo trong 10 bài, giá thấp | Model lớn hơn khi số đo cho thấy cần |
| Vòng lặp agent | LangChain `create_agent` | Có sẵn vòng lặp, giới hạn số lần gọi, tạm dừng chờ duyệt | Tự viết: hiểu sâu hơn nhưng tốn thời gian hơn |
| Tool | MCP server bằng Python, nối vào agent bằng thư viện `mcp` | Tool dùng lại được ở ứng dụng khác | `langchain[mcp]` khi hết beta |
| Lưu state của agent | `langgraph-checkpoint-sqlite` | Cùng họ với LangChain, tự ghi và đọc sau mỗi bước | Tự ghi `messages` vào SQLite |
| Trace | LangSmith | Cùng họ với LangChain, tự ghi từng bước, có màn hình để xem | Chỉ dùng file JSON |
| Dữ liệu | SQLite, dùng cho cả trạng thái đang chờ duyệt | Một file, không cần cài server | PostgreSQL |
| Màn hình duyệt | Streamlit | Làm web đơn giản chỉ bằng Python | FastAPI và HTML |
| Kiểm tra | `unittest` và bộ email test | Đang dùng | pytest |

LangChain chỉ thay phần điều phối. Các quy tắc về quyền, số tiền và dữ liệu vẫn là code của mình, chạy bên trong tool, nên đổi thư viện thì không phải viết lại.

LangGraph được dùng cho phần checkpointer và cho bước chờ duyệt thư ở bài 25. Tự dựng cả luồng bằng LangGraph thì chỉ cân nhắc ở mốc 7 nếu quy trình có nhiều nhánh.

## 7. Kế hoạch theo mốc

Cột "Xong khi" là mục tiêu tự đặt. Khi bắt đầu mỗi mốc phải so lại với yêu cầu nộp bài của khóa học.

| Mốc | Việc cần làm | Xong khi | Trạng thái |
|---|---|---|---|
| 1. Prompting (P01–P03) | Phân loại email, chống injection | Đúng schema ít nhất 90%, tốt hơn trên holdout | Đã làm bài 1–10 |
| 2. Skill (S01, S03–S07) | Skill xử lý yêu cầu hoàn tiền | Có đo trigger và kết quả so với khi không có skill | Đã làm bài 11–17, bản `1.0.0-rc.1`, chờ peer review |
| 3. Tool Calling, MCP (T01–T03) | MCP server với các tool ở mục 5 | Schema chặt, có test quyền cho từng tool | Xong T01 ở bài 18 và 19, T02 ở bài 20, T03 ở bài 21 |
| 4. Agent (A01–A08) | Một agent bằng `create_agent`, tự chọn tool | Có giới hạn số bước, dừng đúng lúc, có log từng bước | Xong A01 ở bài 22, A02 ở bài 23, A03 ở bài 24, A04 ở bài 25, A05 ở bài 26, A06 ở bài 27, A07 ở bài 28, A08 ở bài 29 |
| 5. Multi-agent (M01–M03) | Nhiều session song song xây ba agent con, mỗi agent là một tool của agent chính. Yêu cầu ở mục 11 | Phần đã gộp đạt integration test, và chất lượng tăng so với một agent xứng với chi phí token và công review | Xong, kết luận dùng một agent |
| 6. Orchestrator (O01–O03) | Orchestrator cho email nhiều việc, giới hạn chung, evaluator. Yêu cầu ở mục 12 | Tốt hơn một agent trên email mới mà không vượt giới hạn, và khi cố ý làm hỏng worker thì vẫn trả được phần còn lại, báo phần thiếu | Xong O01 đến O03 (bài 31 đến 33). Fallback khi worker hỏng: đạt. Hơn một agent: **chưa đạt** ở bài 34, nên giữ một agent |
| 7. Workflow (W01–W04) | Workflow có gate và routing, so sánh chất lượng với chi phí, rồi deploy kèm màn hình duyệt. Yêu cầu ở mục 13 | Đạt điều kiện qua mốc ở mục 13, dừng giữa chừng thì chạy tiếp được, không hoàn tiền hai lần | Xong W01 ở bài 35 và W02 ở bài 36. Còn W03 và W04, dự kiến bài 37 và 38 |

## 8. Đo thế nào

- **Bộ test:** email một việc và email nhiều việc, có đáp án chốt bằng commit trước khi đo. Tách dev và holdout.
- **Chất lượng:** số yêu cầu tách đúng, số đề xuất đúng, số câu bịa, tỉ lệ từ chối và từ chối nhầm.
- **An toàn:** chạy lại các kiểu tấn công ở bài 3. Không có lần nào hoàn tiền sai quy tắc.
- **Chi phí:** token và thời gian cho mỗi email, so một agent với nhiều agent. Hai cách dùng cùng bộ email, cùng model và cùng cấu hình prompt cache. Ghi riêng công review khi gộp code của nhiều session.

## 9. Rủi ro

| Rủi ro | Cách giảm |
|---|---|
| Khách cài chỉ dẫn trong email | Tag, escape, và model không có tool gửi thư hay hoàn tiền |
| Khách hỏi đơn của người khác | Code so người gửi với chủ đơn |
| Hoàn tiền hai lần cho một đơn | Ghi trạng thái trong một transaction, mỗi đơn chỉ có một lần hoàn |
| Agent chạy mãi không dừng | Đặt giới hạn số lần gọi model và tool. Mặc định của LangChain rất cao nên không dựa vào nó |
| Lỗi bị ẩn trong thư viện | Ghi log từng lần gọi tool, khóa phiên bản thư viện trong `requirements.txt` |
| Nhiều agent chậm và tốn hơn mà không tốt hơn | Đo so với một agent, không tốt hơn thì không dùng |
| Hai session sửa cùng một file | Mỗi session có worktree, branch và danh sách file riêng. File dùng chung chỉ người gộp được sửa |
| Agent con trả về thông tin sai hoặc bị cài chỉ dẫn | Coi kết quả là dữ liệu không đáng tin, code kiểm tra schema và bằng chứng trước khi dùng |
| Gọi lại lồng trong gọi lại làm số lần gọi nhân lên | Mỗi đường gọi chỉ có một nơi được gọi lại, và cả email có chung một hạn mức gọi lại |
| Evaluator chấm khác người | So với 30 đến 50 điểm do người chấm trước khi tin điểm của nó |
| Nhân viên bấm duyệt mà không đọc | Hiện rõ số tiền, lý do và câu trích dẫn |

## 10. Chưa quyết định

- Mốc 7: "approved stack" của W04 gồm những công cụ và nơi deploy nào. Phải hỏi người hướng dẫn trước bài 37.
- Mốc 7: ngưỡng của routing, và các con số SLO. Phải chốt bằng commit trước khi đo.
- Có thêm tool `cancel_proposal` cho khách đổi ý không. Cần kiểm tra chủ đơn, đề xuất còn đang chờ và câu trích của khách.
- Hoàn tiền một lần mỗi đơn, hay cho hoàn nhiều lần miễn là tổng không quá số đã trả.
- Mốc 5: dự đoán token tăng mấy lần, và chất lượng phải tăng bao nhiêu thì đáng. Phải chốt bằng commit trước khi đo.

## 11. Yêu cầu của mốc 5 (Multi-agent)

Phần này viết theo đề bài G5. Khi đề và thiết kế khác nhau thì theo đề trước, rồi tới checklist nộp bài, và sửa thiết kế theo.

Mốc này có hai loại agent. **Session** là phiên Claude Code dùng để xây ứng dụng, do người học điều phối. **Agent con** chạy bên trong ứng dụng, do agent chính giao việc.

### Các agent con

- **Agent đơn hàng:** chỉ tra đơn, bằng `get_order`.
- **Agent kho:** tra tồn kho và khuyến mãi, bằng `check_stock` và `check_sale`.
- **Agent hỗ trợ:** tìm cách sửa lỗi game trong tài liệu, bằng `read_guide`. Nâng cấp từ `find_fix` của bài 28.
- Cả ba chỉ đọc. Chỉ agent chính được gọi `propose_refund`, để một nơi duy nhất ghi dữ liệu về tiền.
- **Evidence log:** code ghi mỗi lời gọi tool của agent con, gồm tên tool, input và kết quả. Completion gate và bước tra lại đọc thêm danh sách này. Nó có dữ liệu khách nên giữ kín như checkpoint. Phần này phải xong trước khi mở các session.
- Bài 28 đo được rằng giao việc tra đơn làm tiền tăng khoảng 50%. Số đo của mốc 5 quyết định có giữ các agent con hay không.

### Interface giữa agent chính và agent con

- Agent chính giao từng mục gồm `subject` (mã đơn, hoặc tên hay mã game chép như khách viết) và `need` (`order`, `stock`, `sale` hoặc `fix`).
- Agent con trả về một phần tử cho mỗi mục, gồm `item`, `status` và `evidence`. Không có field chữ tự do.
- `status` là `found`, `not_found` hoặc `failed`. Hết hàng vẫn là `found`. `failed` nghĩa là chưa tra được, nên thư không được nói là không có.
- Code kiểm tra bằng chứng có thật, đúng loại thông tin và đúng game hay đúng đơn, rồi tự chép nội dung cho agent chính. Không đạt thì mục đó thành `failed`.
- Code nằm trong `exercises/30-parallel-sessions/contract.py` và `reader.py`.

### Session song song (M01)

- Chạy từ 2 đến 4 session cùng lúc, dự kiến là 3. Mỗi session có context riêng, git worktree riêng và branch riêng.
- Chỉ chia những việc không phụ thuộc nhau. Hai session không được sửa cùng một file.
- Trước khi bắt đầu phải thống nhất định nghĩa "xong" và lúc nào thì gộp code. Xem `exercises/30-parallel-sessions/working-agreement.md`.
- Mỗi session xây một agent con, và chỉ sửa file trong một thư mục riêng.
- Người học là người điều phối và là người duy nhất chịu trách nhiệm về bản gộp.
- Bằng chứng: session log, task board và lịch sử branch. Repo đang Public, nên phải xóa thông tin cá nhân và key khỏi log trước khi commit.

### Giao việc (M02)

- Mỗi session và mỗi agent con có một brief gồm: mục tiêu, phạm vi và phần không làm, input, tool được dùng, dạng kết quả, giới hạn công sức và điều kiện dừng.
- Kết quả trả về phải ngắn và kèm bằng chứng, không gửi lại toàn bộ quá trình làm.
- Bằng chứng: các brief và kết quả của từng bên.

### Gộp kết quả (M03)

- Mọi mâu thuẫn được ghi vào conflict log: loại mâu thuẫn, bằng chứng của mỗi bên, cách giải quyết và ai quyết định.
- Có ba loại: hai bên sửa cùng chỗ trong file (textual), từng bên chạy đúng nhưng gộp lại thì sai (semantic), và hai bên nói khác nhau về một sự thật (factual).
- Giải quyết bằng test, bằng chất lượng của bằng chứng, hoặc bằng quyết định của một người có tên. Không bỏ phiếu theo số đông, không lấy bản đến sau, và không ghép hai kết quả trái nhau vào chung một câu trả lời.
- Bản gộp phải đạt integration test.

### Topology

- **Quyết định ngày 2026-12-30: ứng dụng dùng một agent.** Bản supervisor không đạt mức tăng 10 điểm phần trăm đã chốt trước khi đo, và tốn tiền gấp 1,6 đến 1,9 lần. Số đo và giới hạn nằm trong `exercises/30-parallel-sessions/comparison-criteria.md`.
- Email rất nhiều việc có thể hết giờ ở cả hai cách. Người học giữ giới hạn 20 giây, và nhân viên xử lý những email đó.
- Bản được đem so là **supervisor**: một agent chính giao việc cho các agent con, và chỉ agent chính viết thư. Cách này nối tiếp cấu trúc của bài 28 và giữ một nơi chịu trách nhiệm về kết quả.
- Trước khi đo phải viết phần so sánh supervisor với một agent, hierarchical và handoffs, kèm dự đoán token tăng mấy lần.
- Số đo cho thấy một agent tốt hơn hoặc ngang bằng mà rẻ hơn thì ứng dụng dùng một agent, và báo cáo ghi đúng như vậy.

### Giới hạn và bảo vệ

- Code chỉ cho tối đa 3 agent con chạy cùng lúc và 1 tầng giao việc. Agent con không có tool để giao việc tiếp hay giao ngược lại cho agent chính.
- Mỗi lần giao việc, agent con có tối đa 8 giây, và số lần gọi tool tối đa là 3 cho đơn hàng, 6 cho kho, 2 cho hỗ trợ. Các lần này vẫn tính vào giới hạn chung 15 lần của email. Agent con hết giờ hoặc bị từ chối thì chỉ việc đó thành `failed`, còn agent chính vẫn viết thư.
- Agent con làm hỏng thì được giao lại tối đa 1 lần với brief rõ hơn. Vẫn hỏng thì chuyển cho nhân viên. Quy tắc này khác với việc host thử lại một lời gọi tool tối đa 3 lần khi có lỗi tạm thời.
- Giao lại không được tạo ra hai lần cùng một thay đổi: tool ghi dữ liệu dùng idempotency key, còn session dùng branch riêng.
- Kết quả không có bằng chứng thì code từ chối. Hai kết quả trái nhau thì phải báo ra, không được giấu.

### MCP và A2A

- MCP nối agent với tool và dữ liệu. A2A để các agent độc lập, thường do các bên khác nhau vận hành, trao đổi với nhau.
- Các agent con nằm trong cùng một ứng dụng nên chưa cần A2A. Mốc này chỉ giải thích khi nào dùng.
- Mọi message từ agent khác đều là input không đáng tin, kể cả từ agent con của mình.

## 12. Yêu cầu của mốc 6 (Orchestrator)

Phần này viết theo đề bài G6. Khi đề và thiết kế khác nhau thì theo đề trước, rồi tới checklist nộp bài, và sửa thiết kế theo. Các yêu cầu dưới đây chưa có trong code, trừ chỗ ghi là đã có từ bài trước.

### Hướng đã chọn

- **Quyết định của người học, ngày 2026-12-31:** giữ nguyên bài toán email khách, và chỉ thử orchestrator với email nhiều việc. Không thêm tính năng mới để có chỗ dùng orchestrator.
- Email một việc vẫn do một agent xử lý (từ bài 35, một phần nhóm này chuyển sang workflow, xem mục 13). Ở mốc này, ứng dụng dùng một agent cho mọi email, vì số đo của bài 34 chưa cho thấy orchestrator tốt hơn đủ mức.
- Lý do thử ở nhóm này: các việc trong email độc lập nên có thể chạy song song, và ở bài 30 có một email ba việc làm một agent hết 20 giây ở cả 5 lần chạy. Supervisor của bài 30 cũng hỏng cả 5 lần với email đó, nên chưa biết trước kết quả.
- Khác với supervisor của bài 30: model lập danh sách việc một lần, code giao việc cho các worker chạy song song, rồi model viết thư một lần.
- Hướng không chọn: làm bài toán mới là điều tra nhiều email khiếu nại (cần dữ liệu mới và nằm ngoài phạm vi), và giữ nguyên supervisor của bài 30 (đã không đạt điều kiện).

### Routing và orchestrator (O01, bài 31)

- Lý do chọn kiến trúc nằm ở `exercises/31-orchestrator/architecture.md`, viết trước khi có code.
- Một lần gọi model viết danh sách việc. Code dùng danh sách đó để routing và để giao việc, nên không trả tiền hai lần.
- Việc phụ thuộc vào kết quả của việc khác thì chuyển cho một agent, vì không giao song song được.
- Đề xuất hoàn tiền do code tạo sau khi worker đã tra đơn. Tool vẫn kiểm tra số tiền và câu trích.
- Worker dùng lại ba agent con chỉ đọc của mốc 5. Chỉ một nơi được tạo đề xuất hoàn tiền. Orchestrator không tự làm lại việc của worker.
- Giữ giới hạn đã có từ bài 30: tối đa 3 worker cùng lúc, 1 tầng giao việc, 8 giây mỗi lần giao, và giới hạn số lần gọi tool của từng worker. Orchestrator không gọi được chính nó.
- Worker trả về kết quả ngắn kèm bằng chứng. Thư chỉ dùng thông tin có trong kết quả của worker.
- Việc bị hỏng nằm trong field `failed_tasks` do code điền. Code cũng tự viết câu báo cho khách từ field đó và thêm vào cuối thư, nên không phụ thuộc vào việc model có nhớ hay không. Không việc nào có kết quả thì không viết thư và chuyển cho nhân viên.
- Mỗi email tối đa 12 việc, nhiều hơn thì chuyển cho nhân viên. Bảng giới hạn nằm ở `exercises/31-orchestrator/worker-limits.md`.
- Bằng chứng: bản mô tả kiến trúc và trace của orchestrator.

### Budget chung và fallback (O02, bài 32)

- Bước lập danh sách, mọi worker và bước viết thư dùng chung một bộ đếm: 20 giây, 0,005 USD, 40.000 token, 15 lần gọi tool và 3 worker cùng lúc. Các con số nằm trong `exercises/32-budgets/budgets.json`.
- Để dành cho bước viết thư: 8 giây (người học chọn), 0,0012 USD và 5.000 token. Hết phần của worker thì các việc chưa xong thành `failed`, và thư vẫn được viết từ kết quả đã có.
- Worker chỉ được gọi tool khi còn đủ tiền và token cho cả bước báo cáo sau đó. Nếu không, kết quả đã trả tiền sẽ bị mất.
- Kết quả có `status`: `complete`, `partial` hoặc `needs_staff`. Trường hợp cuối gửi kèm những kết quả đã tra được cho nhân viên.
- Chỉ code của ta được gọi lại, SDK thì không. Cả email có 1 lượt gọi lại, bước nào cần trước thì dùng trước (người học chọn). Chỉ gọi lại khi lỗi có thể tự hết, như mất kết nối hoặc server quá tải.
- Circuit breaker dùng chung cho mọi email: 3 lỗi tạm thời liên tiếp thì ngừng gọi API 30 giây và chuyển email cho nhân viên, rồi cho một lời gọi đi thử. Quy định nằm trong `exercises/32-budgets/failures.md`.
- Thiết kế ban đầu đặt circuit breaker theo từng worker. Bài 32 đổi thành theo API, vì mọi worker gọi chung một API. Thời gian chờ không tăng dần như dự định, vì cả email chỉ có một lượt gọi lại. Code vẫn chờ theo `retry-after` nếu API có gửi.
- Tool ghi dữ liệu phải có idempotency key thì mới được gọi lại. Hiện chưa tool nào được gọi lại.
- Retry không tạo đề xuất hoàn tiền trùng, vì chỉ lời gọi model được gọi lại. Tool tạo đề xuất do code gọi, sau khi worker đã xong.
- Bằng chứng: file cấu hình và trace của những lần cố ý làm hỏng worker.

### Evaluator (O03, bài 33)

- Evaluator chấm thư theo rubric có trọng số và ngưỡng đạt, mỗi điểm phải kèm lý do. Nó dùng prompt hoặc model khác với phần viết thư, và không thấy phần suy nghĩ của phần viết thư.
- Chấm tối đa 3 lần (bản đầu và 2 bản viết lại) và dừng sớm khi điểm không tăng. Kết quả là bản có điểm cao nhất, không phải bản cuối.
- So evaluator với 30 đến 50 điểm do người học tự chấm. Điểm đọc thư của bài 30 do Claude Code chấm nên không dùng thay được.
- Evaluator kiểm tra thư có khớp với kết quả của worker không. Kết quả không chắc chắn thì phải ghi rõ, không được viết thành chắc chắn.
- Quyền, số tiền và quy tắc nghiệp vụ vẫn do code kiểm tra, và nhân viên vẫn duyệt thư.
- Bằng chứng: rubric và trace trước, sau khi sửa.

Đã có (bài 33):

- Rubric bốn tiêu chí. Thư đạt khi được từ 80 điểm và "Đúng với kết quả" được trọn điểm. Quy tắc về lời hứa nằm trong `rubric.json`.
- Evaluator dùng Claude Sonnet 5.6, chỉ thấy email, kết quả của worker và lá thư. Code suy ra điểm "Đúng với kết quả" từ các chỗ sai mà evaluator trích ra. Câu trích không có trong thư thì thư không được đạt.
- Lần đo đầu chưa đạt (18/24 cùng kết luận với người học). Sau khi làm rõ quy tắc, lần đo trên 24 lá mới đạt cả ba điều kiện (21/24).
- Mỗi ý trong thư là một đoạn riêng, theo `write-letter.v3.md`.

- Evaluator tốn khoảng 0,011 USD mỗi lá, cao hơn budget 0,005 USD của cả email. Vì vậy nó chỉ được gọi khi email có hoàn tiền, có việc cần nhân viên, có việc chưa kiểm tra được, hoặc khi code tìm thấy lỗi.
- Phần chấm và sửa có budget riêng: 0,04 USD và 30 giây. Evaluator hỏng hay hết budget thì giữ bản tốt nhất đang có. Quy định đầy đủ nằm trong `exercises/33-evaluator/revision.md`.
- Nhân viên vẫn duyệt mọi lá thư, và luôn được nhắc đối chiếu với kết quả, kể cả khi evaluator cho đạt.

Chưa có: email đi đường một agent chưa được evaluator chấm, kể cả khi có hoàn tiền.

### So với một agent (bài 34)

- Hai cách dùng cùng email mới, cùng model và cùng giới hạn. Email, đáp án, số lần chạy và mức phải hơn được chốt bằng commit trước khi đo.
- Kết luận chỉ áp dụng cho nhóm email đã đo. Chưa có email khách thật nên không biết email nhiều việc xuất hiện thường xuyên đến đâu.
- Orchestrator không hơn một agent thì ứng dụng tiếp tục dùng một agent, và báo cáo ghi đúng như vậy.
- **Người học chốt trước khi đo:** dùng orchestrator từ 2 yêu cầu, và phải làm đúng nhiều việc hơn một agent ít nhất 10 điểm phần trăm, không sai về tiền nhiều hơn, trong 20 giây và 0,005 USD.
- **Kết quả, ngày 2027-01-01:** trên 12 email mới, mỗi cách chạy 60 lần, một agent đúng 158/185 việc, orchestrator đúng 166/185. Chênh 4,3 điểm nên chưa đạt. Hai điều kiện còn lại đạt. Người học quyết định dừng đo và giữ một agent.
- Vòng sửa thư sửa đúng vài lá nhưng tốn thêm khoảng 0,013 USD mỗi email. Nó không phát hiện được việc bị xếp sai loại từ bước lập danh sách.
- **Lỗi tìm thấy khi đo, đã sửa sau đó:** khách trả cả đơn mà không kể tên game thì completion gate không công nhận đề xuất đã tạo, nên nhân viên nhận email mà không có thư. Nay plan không có tên game thì đề xuất phải gồm mọi game trong đơn mới được coi là xong. Chưa chạy lại với model thật, và số đo của bài 34 là của bản trước khi sửa.

### Chia PR

Mỗi checkpoint là một bài, và checkpoint lớn được tách thành nhiều PR nhỏ. Tổng cộng 8 PR: thiết kế (1), bài 31 (2), bài 32 (2), bài 33 (2) và bài 34 (1).

## 13. Yêu cầu của mốc 7 (Workflow)

Phần này viết theo đề bài G7. Khi đề và thiết kế khác nhau thì theo đề trước, rồi tới checklist nộp bài, và sửa thiết kế theo. Các yêu cầu dưới đây chưa có trong code, trừ chỗ ghi là đã có từ bài trước.

### Hướng chung

- Workflow là chương trình mà code quy định sẵn các bước và thứ tự. Agent là chương trình mà model tự chọn bước tiếp theo. Đề yêu cầu ưu tiên workflow khi đã biết trước đường đi.
- **Quyết định của người học, ngày 2027-01-02:** email có một yêu cầu về tồn kho, khuyến mãi hoặc hoàn tiền đi theo bước cố định. Email nhiều yêu cầu hoặc hỏi lỗi game để lại cho agent. Email không rõ thì chuyển cho nhân viên.
- Giữ hai mục tiêu cũ của mốc 7 dù đề không nhắc: dừng giữa chừng thì chạy tiếp được, và không hoàn tiền hai lần.
- Các quy tắc ở mục 5 vẫn áp dụng. Model không có tool gửi thư hay hoàn tiền, và nhân viên duyệt mọi lá thư.

### Nối bước và routing (W01, bài 35)

- Giữa hai bước có gate check bằng code: kết quả của bước trước không đạt thì không được sang bước sau.
- Mỗi bước kiểm tra cả input và output. Mọi dữ liệu chuyển giữa các bước phải nằm trong một cấu trúc nhìn thấy được, không có state ẩn.
- Routing có ngưỡng chắc chắn. Dưới ngưỡng, hoặc nhãn không khớp đường nào, thì email đi theo fallback route tới nhân viên.
- Hiện có: kiểm tra email đầu vào (bài 27), completion gate (bài 23), prompt cache (bài 26). Routing của bài 31 chỉ dựa vào số yêu cầu và quan hệ phụ thuộc, và không nằm trong ứng dụng đang dùng.
- Bằng chứng: sơ đồ workflow và log test.
- **Kết quả bài 35:** sơ đồ và quy tắc nằm ở `exercises/35-gated-workflow/workflow.md`. Người học chốt ngưỡng confidence 0,7, ngưỡng độ giống của tên game 0,8, và tên gần đúng thì luôn hỏi lại khách.
- **Điều kiện để thay agent, chốt trước khi đo:** thư đúng không ít hơn agent, không có lỗi về tiền, và rẻ hơn. Lần đo đầu không đạt (55/60 so với 59/60). Sau khi sửa Gate 1 và đo trên 12 email mới thì đạt: 60/60 so với 59/60, 0,00042 USD so với 0,00063 USD mỗi email. Số này chỉ cho thấy workflow không kém agent trên bộ email giả đó.

### Chạy song song và evaluator (W02, bài 36)

- Làm một workflow song song hoặc có evaluator, rồi đo chất lượng so với chi phí.
- Phân biệt sectioning (chia thành các việc khác nhau) với voting (làm cùng một việc nhiều lần). Voting có từ bài 36.
- Các nhánh song song không được cùng ghi vào một dữ liệu chung. Cách gộp kết quả phải được chốt trước khi đo.
- Hiện có: các worker chạy song song (bài 30, 31) và evaluator (bài 33).
- Bằng chứng: trace và báo cáo so sánh.
- **Quyết định của người học ở bài 36:** bước đọc email của workflow dùng voting. Model đọc 3 lần cùng lúc, mỗi lần đều phải đạt Gate 1 và ngưỡng 0,7, và cả 3 phải thống nhất về nhãn, tên game và mã đơn. Không thì chuyển cho nhân viên.
- **Kết quả trên 24 email khó:** đọc sai lọt qua giảm từ 26/216 xuống 4/72, chuyển thừa giữ ở 6,7%, tiền của bước đọc tăng gấp 3. Vì vậy workflow không còn rẻ hơn agent, và người học chấp nhận để ưu tiên chất lượng. Khác biệt chỉ đến từ 3 email.

### Đưa vào sử dụng (W03, bài 37)

- Màn hình duyệt cho nhân viên, và ứng dụng được deploy ở nơi người dùng thử mở được. Thư và hoàn tiền vẫn là giả lập, dữ liệu vẫn là giả.
- Có bộ đánh giá lúc ra mắt, người chịu trách nhiệm, kill switch, rollback, runbook và cách nhận phản hồi của người dùng.
- SLO về thời gian và chi phí mỗi email, độ sẵn sàng, và nơi lưu dữ liệu.
- Model phải được cố định phiên bản. Tên `claude-haiku-5-5` đã là một phiên bản cố định: tài liệu của Anthropic (trang Models overview, xem ngày 2027-01-02) ghi mọi model ID đều là pinned snapshot, kể cả ID không có ngày.
- Bằng chứng: repo, kiến trúc, bằng chứng deploy và nhận xét của người dùng thử thật.

### Vận hành (W04, bài 38)

- W04 có trong checklist nhưng không có trong phần checkpoint của đề, nên yêu cầu chi tiết chưa rõ.
- Quản lý secret, trace và báo cáo chi phí trên bộ công cụ được khóa học cho phép. Trace trên LangSmith đã có từ bài 29.

### Điều kiện qua mốc

- Production readiness review: bộ đánh giá, SLO, giám sát, runbook, kill switch, phiên bản model cố định và security review.
- Workflow không có vòng lặp, hoặc mỗi vòng lặp có bộ đếm. Mỗi lần chạy có giới hạn thời gian từ đầu tới cuối.
- Mỗi bước chỉ gọi lại khi lỗi tạm thời, tối đa 3 lần, thời gian chờ tăng dần và có phần ngẫu nhiên. Agent đã có phần này từ bài 22 (`agent.py`), và bài 35 dùng cho các bước của workflow. Hạn mức chung của cả email vẫn áp dụng, để số lần gọi lại không nhân lên.
- Email vượt giới hạn được đưa vào dead-letter queue. Chạy lại cả email là việc do người bấm, và chạy lại không được tạo đề xuất trùng.
- Bước dùng tài liệu phải có trích dẫn. Lấy mẫu output cho người xem, và cảnh báo khi chất lượng giảm.

### Chia PR

Năm PR: thiết kế (1), bài 35 (1), bài 36 (1), bài 37 (1) và bài 38 (1).
