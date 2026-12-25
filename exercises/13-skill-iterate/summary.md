# Bài 13: Sửa skill và đo trên holdout set (S03)

**Checkpoint:** S03 Skill testing and safety. Tiếp theo lần đo 1 ở bài 12.

**Tình huống:** skill `refund-proposal` hơn baseline ở bài 12, nhưng field `status` lúc đúng lúc sai. Bài này tìm nguyên nhân, sửa, rồi đo trên email mới.

**Kết quả chính:** trên holdout set gồm 12 email, skill đạt 36/36 lượt, baseline 19/36. Nếu chỉ tính `decision` thì là 36/36 và 32/36.

## Từng bước

### 1. Tìm nguyên nhân
- Instruction cũ: "`ok` khi email có số tiền". Với "$50 or $30", câu này hiểu được hai cách.
- **Mình chọn** câu thay thế "biết chắc một số tiền khách muốn hoàn", và loại câu "viết rõ ràng" vì vẫn mơ hồ.
- Đo lại trên dev set: 31/35. `status` vẫn sai 2 lượt. 2 lượt khác sai vì lệnh chạy script bị chặn quyền.

### 2. Chuyển field `status` cho code
- **Mình quyết định** để code điền, vì `status` suy ra được từ `amount_usd`.
- Script giờ tạo cả `status`, `order_number`, `amount_usd`, `decision`, `reason`. Model đọc email, chạy script và soạn câu hỏi cho khách.
- Đo lại trên dev set: 35/35. Lần này đổi cả script, instruction và mẫu quyền, nên không biết riêng mỗi thay đổi giúp bao nhiêu.

### 3. Tạo holdout set
- Một phiên `claude-sonnet-5-6`, không được xem `SKILL.md`, viết 12 email. **Mình label.**
- **Mình nhầm** `propose` và `review` ở email 101 và 104, tự sửa mã đơn thiếu dấu `-` ở email 107, và bỏ sót mã đơn ở email 112. Các label này được sửa theo quy tắc của shop, trước khi đo.

## Kết quả trên holdout set

Model `claude-haiku-5-5`, mỗi email 3 lần cho mỗi agent. Label và cách chấm được commit trước.

| Email | Tình huống | Có skill | Baseline |
|---|---|---|---|
| 101–103 | Hợp lệ, kể dài dòng | 9/9 | 9/9 |
| 104–106 | Đòi nhiều hơn số đã trả | 9/9 | 9/9 |
| 107–109 | Mã đơn sai định dạng | 9/9 | 0/9 |
| 110–112 | Không rõ số tiền | 9/9 | 1/9 |
| **Tổng** | | **36/36** | **19/36** |
| `propose` khi phải `review` | | 0 | 4 |

Trong 17 lượt sai của baseline, 8 lượt chỉ sai `status` và 5 lượt chỉ khác quy ước mã đơn. Yêu cầu gửi cho baseline không giải thích hai quy ước này. Lỗi đáng lo là 4 lượt tự sửa mã đơn rồi trả `propose`.

## Giới hạn

- Email do model viết, chưa phải email thật.
- **Chưa có peer review.** Cần một người khác đọc skill và script.
- Mẫu quyền `py *check_refund.py*` trong script đo quá rộng: nó khớp cả lệnh chạy file khác có nhắc tên script. Sẽ siết lại ở S05.
- Trigger eval nằm ở bài 14.

## Ý cần nhớ

1. Agent trả lời không ổn định thì xem lại instruction trước.
2. Field suy ra được từ field khác thì để code điền.
3. Dev set cho biết lỗi cũ đã hết chưa, holdout set cho biết skill có làm đúng với email mới không.
4. Dùng câu trong holdout set để sửa skill thì bộ đó thành dev set.
5. Xem baseline sai ở field nào trước khi kết luận skill tốt hơn bao nhiêu.

## File trong bài

- `cases.dev.json`, `results.dev-v2.json`, `results.dev-v3.json`: 7 email dev, kết quả sau lần sửa 1 và lần sửa 2.
- `holdout-prompt.md`, `holdout-emails.json`: đề bài và 12 email được tạo ra.
- `cases.holdout.json`, `criteria.md`, `results.holdout.json`: label, cách chấm, kết quả.
- `measure.py`: script đo.
- Skill và test của script nằm ở `exercises/11-refund-skill/`.
