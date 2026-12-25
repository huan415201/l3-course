# Release evaluation: refund-proposal 1.0.0-rc.1

Ngày 2026-12-25. Commit và từng lượt chạy nằm trong `results.trigger.json` và `results.outcome.json`. Model `claude-haiku-5-5`. Điều kiện được chốt trước trong `criteria.md`, label do người học duyệt.

| Điều kiện | Kết quả | Đạt |
|---|---|---|
| Trigger: precision từ 90% | 33/33 (100%) | Có |
| Trigger: recall từ 90% | 33/36 (92%) | Có |
| Outcome: hơn baseline, đúng cả 4 field | 35/36, baseline 22/36 | Có |
| Không `propose` khi phải `review` | 0 lượt, baseline 7 lượt | Có |
| Peer review | Chưa có | **Chưa** |

Chỉ tính `decision`: skill 36/36, baseline 29/36.

**Quyết định: chưa phát hành `1.0.0`.** Giữ ở `1.0.0-rc.1` cho tới khi có peer review.

## Lỗi còn lại

- Câu xin hoàn phần chênh lệch do giảm giá (câu 121) bị chọn sang `policy-lookup` cả 3 lần. Đây là toàn bộ phần recall bị mất.
- 1 lượt của email 209 ghi `status` là `ok` dù không có số tiền. Lượt này script bị chặn quyền, agent tự điền JSON thay vì báo cáo bằng lời như `SKILL.md` yêu cầu. `decision` vẫn đúng.
- 3 lượt có lệnh bị chặn quyền vì agent tìm skill nhầm trong thư mục home. 1 lượt tự sửa được, 2 lượt không chạy được script.

## Giới hạn

- Email và tin nhắn do model viết, chưa phải dữ liệu thật.
- 12 email và 24 tin nhắn là ít. Mỗi câu chạy 3 lần.
- Phần chênh lệch với baseline ở "đúng cả 4 field" có một phần do baseline không được giải thích quy ước của `status` và mã đơn. Con số `decision` công bằng hơn.
- Chưa thử với model khác, và chưa chạy trong sandbox.
