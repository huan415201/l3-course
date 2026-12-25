# Skill registry

| Mục | Giá trị |
|---|---|
| Tên | `refund-proposal` |
| Version | `1.0.0-rc.1` |
| Trạng thái | Ứng viên phát hành, chưa phát hành |
| Owner | `refund-team` (nhóm hoàn tiền, tên giả định) |
| Vị trí | `exercises/11-refund-skill/refund-proposal/` |
| Phạm vi | Đọc email khách, tạo bản đề xuất hoàn tiền. Không hoàn tiền, không gửi thư |
| Quyền cần có | Đọc file trong dự án, chạy `check_refund.py` và `validate_proposal.py`. Không cần mạng, không ghi file |
| Cấu hình quyền | `exercises/15-skill-permissions/settings.json` |
| Yêu cầu | Python 3, Claude Code có Bash. Đã đo với `claude-haiku-5-5` |
| Changelog | `CHANGELOG.md` trong thư mục skill |
| Khi nào đo lại | Đổi `SKILL.md`, script, quyền, model, hoặc quy tắc hoàn tiền của shop |
| Khi nào retire | Shop đổi quy trình hoàn tiền, hoặc skill không còn hơn baseline |
