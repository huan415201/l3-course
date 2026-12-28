# Báo cáo: có nên dùng subagent đọc tài liệu không

**Quyết định của người học:** giữ `find_fix` (đọc tài liệu sửa lỗi), không giữ `look_up` (tra đơn).

**Trạng thái:** giữ dù chưa có lợi về chi phí. Xem lại theo các điều kiện ở cuối báo cáo.

## Vì sao vẫn giữ

1. **Có đủ luồng để học tiếp.** Các bài sau cần một agent chính và ít nhất một agent con, ví dụ phần trace, phân loại lỗi và multi-agent. Đây là lý do chính.
2. Context cuối của agent chính ngắn hơn 35%.
3. Code tự chép cách sửa từ tài liệu và ghi file, số dòng cho nhân viên. Bản agent chính tự đọc hiện chưa có phần này, nhưng có thể làm được mà không cần subagent.

## Nhược điểm

| Nhược điểm | Bằng chứng |
|---|---|
| Tốn token hơn | 14.998 so với 12.040, tăng 25% |
| Đắt hơn | 0,00182 so với 0,00154 USD mỗi email, tăng 18% |
| Chậm hơn | 8,9 so với 7,7 giây |
| Chưa cần thiết | Agent chính tự đọc thì context cuối là 7.142 token, vẫn dưới mức cảnh báo 9.000 |
| Kết quả không tốt hơn | Tự đọc đạt 9/9. Subagent đạt 8/9, sau khi sửa lỗi tên file thì đạt 18/18 ở tình huống từng sai |
| Thêm chỗ để hỏng | Lần sai duy nhất do cách hai bên trao đổi tên file (`Hades` và `hades`), không phải do đọc sai |
| Agent chính chỉ thấy một phần | Subagent chọn nhầm mục thì agent chính khó nhận ra. Code chỉ kiểm tra chỗ được chỉ có thật, không biết nó có đúng lỗi của khách hay không |
| Khó tìm lỗi hơn | Lúc đo, trace không cho biết subagent trả về gì. Phải chạy lại 18 lần mới thấy nguyên nhân |

Nhược điểm không riêng của subagent: khi tài liệu không có lỗi đó, thư đôi khi vẫn thêm gợi ý chung không có nguồn. Cả hai cách đều bị.

## So sánh token

Trung bình mỗi email, Claude Haiku 5.5, plan được tắt ở cả hai cách. Số liệu gốc ở `results.json`.

| Việc | Cách | Đạt | Context cuối | Tổng token | USD | Giây |
|---|---|---|---|---|---|---|
| Đọc tài liệu | Tự làm | 9/9 | 7.142 | 12.040 | 0,00154 | 7,7 |
| Đọc tài liệu | Giao đi | 8/9 | 4.623 | 14.998 | 0,00182 | 8,9 |
| Tra đơn | Tự làm | 6/6 | 4.532 | 8.904 | 0,00109 | 4,8 |
| Tra đơn | Giao đi | 4/6 | 3.484 | 12.083 | 0,00164 | 11,2 |

Hai lần không đạt ở "tra đơn, giao đi" là do đáp án đòi số tồn kho mà khách không hỏi. Điểm được giữ nguyên vì đáp án đã chốt trước khi đo.

Trong luồng đầy đủ, có plan, memory và giới hạn thật, `find_fix` đạt 9/9, mất 9,4 đến 10,8 giây trong giới hạn 20 giây, và tốn khoảng 0,0022 USD trong giới hạn 0,005 USD (`full-results.json`).

## Vì sao không giao việc tra đơn

- Tiền tăng khoảng 50%, thời gian hơn gấp đôi.
- Completion gate và bước tra lại khi duyệt thư chỉ nhìn lời gọi tool của agent chính, nên sẽ không thấy việc tra cứu của subagent. Điều này suy ra từ code, chưa chạy thử.

## Một lần giao việc mẫu

Brief do agent chính viết:

```json
{"game": "Hades", "symptom": "Sau khi cập nhật game xong, mở lên chỉ thấy màn hình đen", "already_tried": "Đã gỡ game và cài lại nhưng vẫn bị màn hình đen"}
```

Subagent trả về:

```json
{"found": true, "file": "hades", "first_line": 14, "last_line": 21}
```

Code chép dòng 14 đến 21 của `guides/hades.md` rồi đưa cho agent chính. Nhân viên thấy ghi chú "Cách sửa lấy từ guides/hades.md, dòng 14-21". Phần còn lại của tài liệu không vào context của agent chính.

## Khi nào xem lại quyết định này

- **Nên giữ** nếu agent chính phải làm thêm nhiều lượt sau khi đọc. Ước tính từ khoảng 2 lượt thêm thì subagent tốn ít token hơn, chưa tính prompt caching.
- **Nên giữ** nếu tài liệu dài tới mức agent chính vượt 9.000 token.
- **Nên bỏ** nếu tới cuối khóa hai điều trên vẫn chưa xảy ra. Khi đó cho agent chính tự gọi `read_guide`.
- **Đo lại** khi có phần tìm kiếm tài liệu (RAG), vì lúc đó không cần đọc cả file nữa.

## Giới hạn của số đo

- Tài liệu là giả, mỗi file khoảng 100 dòng. Mỗi tình huống chạy 3 lần cho mỗi cách.
- Subagent và agent chính dùng cùng một model.
