# Bài 17: Phát hành và vòng đời của skill (S07)

**Checkpoint:** S07 Skill distribution and lifecycle. Artifact: registry entry, release evaluation report, changelog.

**Tình huống:** skill `refund-proposal` đã chạy được. Bài này chuẩn bị để người khác dùng: ai phụ trách, đang ở bản nào, đã đổi gì, và có đủ điều kiện phát hành không.

**Kết quả chính:** bản `1.0.0-rc.1` đạt 4/5 điều kiện phát hành. Thiếu peer review nên **chưa phát hành**.

## Từng bước

### 1. Semantic versioning
- **Mình phân loại đúng** ba thay đổi: sửa chính tả là PATCH, đổi tên field output là MAJOR, thêm validator mà giữ nguyên output là MINOR.
- Khi viết changelog, Claude thấy bản có validator còn đổi thêm một điều: không hoàn thành được thì trả báo cáo bằng lời, không trả JSON. Với app đang đọc JSON, đó là breaking change. Skill còn ở `0.x` nên chưa phải tăng MAJOR, nhưng changelog có cảnh báo.

### 2. Registry và changelog
- Version và owner nằm trong `SKILL.md`. Registry ghi phạm vi, quyền, khi nào đo lại, khi nào retire.

### 3. Release evaluation
- 19 email cũ đã được dùng để sửa skill, nên cần 12 email mới. Label do Claude đề xuất theo quy tắc của shop, **mình duyệt** trước khi đo.

## Kết quả

| Điều kiện | Có skill | Baseline |
|---|---|---|
| Trigger: precision | 33/33 | |
| Trigger: recall | 33/36 | |
| Đúng cả 4 field | 35/36 | 22/36 |
| Đúng `decision` | 36/36 | 29/36 |
| `propose` khi phải `review` | 0 | 7 |

Báo cáo đầy đủ, gồm lỗi còn lại và giới hạn, nằm ở `release-report.md`.

## Ý cần nhớ

1. Skill cần owner, version, changelog và báo cáo đo, giống như code.
2. MAJOR là làm hỏng cách dùng cũ, MINOR là thêm khả năng, PATCH là sửa lỗi nhỏ.
3. Phải đo đúng phiên bản sắp phát hành, bằng dữ liệu chưa dùng để sửa nó.
4. Chốt điều kiện phát hành trước khi đo. Thiếu một điều kiện thì chưa phát hành, dù các số khác đẹp.
5. Skill cũng có lúc phải retire, ví dụ khi không còn hơn baseline.

## File trong bài

- `registry.md`, `release-report.md`, `criteria.md`: hồ sơ phát hành.
- `../11-refund-skill/refund-proposal/CHANGELOG.md`: changelog.
- `email-prompt.md`, `cases.release.json`: 12 email và label.
- `run_release.py`, `results.trigger.json`, `results.outcome.json`: script đánh giá và kết quả.
