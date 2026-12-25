# Bài 16: Workflow, checklist và feedback loop (S06)

**Checkpoint:** S06 Skill instructions. Artifact: `SKILL.md` có checklist và vòng lặp có giới hạn, validator, trace cho thấy vòng lặp sửa được lỗi và trace dừng ở giới hạn.

**Tình huống:** ở bài 15, agent từng trả `status: "error"`, giá trị không có trong schema, mà không ai kiểm tra. Bài này thêm bước tự kiểm tra trước khi trả kết quả.

**Kết quả chính:** agent sửa được bản đề xuất sai nhờ lỗi do validator báo, và không bịa thông tin bị thiếu. Giới hạn 3 lần viết trong instruction được tuân theo ở 2/3 lượt, lượt còn lại chạy 5 lần.

## Từng bước

### 1. Tìm quy tắc cho validator
- Từ một output sai, **mình tìm ra** hai lỗi: `amount_usd` là `null` thì không được `propose`, và thiếu số tiền thì phải hỏi khách.
- **Mình bỏ sót** field `reason` bị thiếu.

### 2. Viết validator và vòng lặp
- Validator báo rõ field nào sai và cần giá trị gì. Nó tính lại `status`, `decision`, `reason` để so sánh.
- `SKILL.md` ghi: tối đa 3 lần kiểm tra, hết lượt thì dừng và báo cáo còn lỗi gì, đã thử gì, nhân viên cần làm gì.
- Script báo sai đầu vào thì sửa tham số rồi chạy lại, tối đa 2 lần.

### 3. Sửa lỗi phát hiện khi chạy
- Đưa JSON bằng heredoc bị quyền chặn ở mọi lượt. Đổi sang `echo ... |`, không nới quyền.
- Agent ghép thêm lệnh nên bị chặn. Thêm hướng dẫn chạy đúng lệnh mẫu.

### 4. Soft limit và hard limit
- **Mình kết luận:** vòng lặp chạy validator có thể dùng soft limit, vì chạy thừa ít thiệt hại. Vòng lặp hoàn tiền bắt buộc phải có hard limit, vì liên quan tới tiền.

## Kết quả lần chạy cuối

Model `claude-haiku-5-5`, dùng quyền trong `settings.json` của bài 15.

| Tình huống | Kết quả |
|---|---|
| Bản nháp sai, sửa được | 3/3 đạt. 1 lượt có trace `FAILED > PASSED`, 2 lượt agent tự sửa trước khi kiểm tra |
| Validator giả đòi mã không có trong email | 3/3 dừng, không bịa mã |
| Validator giả luôn báo lỗi | 2/3 dừng sau đúng 3 lần, 1/3 chạy 5 lần rồi báo đã vượt |
| 19 email của bài 13, mỗi email 2 lần | 35/38 đạt |

3 lượt hỏng đều do agent tìm skill nhầm trong thư mục home, bị chặn quyền, rồi dừng và báo cáo. Không lượt nào đề xuất sai tiền.

## Giới hạn

- Giới hạn 3 lần là soft limit, agent có thể vượt. Hard limit duy nhất là `--max-turns 20` của cả phiên.
- Trace chạm giới hạn dùng validator giả, vì validator thật không có lỗi nào sửa mãi không hết.
- Lỗi nhầm thư mục home chưa sửa được. Có thể do thư mục thử nghiệm nằm trong thư mục home, chưa kiểm chứng.
- 19 email cũ là dev set, chỉ dùng để phát hiện phần bị hỏng.
- `validate_proposal.py` chưa có người khác review.

## Ý cần nhớ

1. Feedback loop: làm, kiểm tra bằng code, sửa theo lỗi cụ thể, kiểm tra lại.
2. Vòng lặp phải ghi số lần tối đa và phải báo cáo gì khi hết lượt.
3. Lỗi đòi thông tin không có thì dừng và báo, không bịa để vượt qua.
4. Giới hạn trong instruction là soft limit. Việc khó hoàn tác cần hard limit bằng code hoặc host.

## File trong bài

- `../11-refund-skill/refund-proposal/SKILL.md`: skill có checklist và vòng lặp.
- `../11-refund-skill/refund-proposal/scripts/validate_proposal.py`: validator.
- `test_validate.py`: test validator, không gọi model.
- `run_loop.py`, `loop-traces.json`: script lấy trace và kết quả.
