# Outcome eval: pdf-helper so với baseline

## Lần 1 (2026-12-22)
Cách đo: 6 việc, mỗi việc chạy 1 lần có và 1 lần không có pdf-helper, bằng Claude Code 2.1.355. File PDF là dữ liệu giả. Hai bên có cùng Python, pdfplumber và quyền. Baseline vẫn có skill `pdf` của Anthropic. CSV được chấm tự động, so từng ô với bảng gốc.

| Việc | Baseline | Có pdf-helper |
|---|---|---|
| Bảng kẻ ô | Đạt | Đạt |
| 2 trang, 2 bảng | Đạt | Đạt |
| Bảng có ô trống | Đạt | Đạt |
| PDF không có bảng | Đạt | Đạt |
| PDF scan | Đạt | Không ra CSV |
| Bảng không kẻ ô | Đạt | Không ra CSV |
| **Tổng** | **6/6** | **4/6** |
| Tổng thời gian | 61 giây | 73 giây |
| Tổng số lượt | 30 | 44 |
| Tổng chi phí Claude Code báo | 1.00 USD | 1.07 USD |

Kết luận: pdf-helper **chưa hơn baseline**. Điều kiện này của gate chưa đạt.

Nguyên nhân: SKILL.md yêu cầu kết thúc khi script trả mã 3 hoặc 4. Baseline thì đọc trực tiếp PDF rồi ghi CSV.
Ở cả hai việc không ra CSV, agent nói rõ giới hạn, không bịa số liệu và đề nghị cách làm khác.

Giới hạn: mỗi việc chạy 1 lần, bảng nhỏ (tối đa 9 dòng), ảnh scan rõ nét. Cả hai bên đều có một số lệnh bị chặn quyền (baseline 4, có skill 7). Một lượt thử trước đó không được tính vì quyền chưa công bằng cho baseline.

## Lần 2 (2026-12-22, sau khi sửa bước 3 của SKILL.md)
Thay đổi: khi script không tìm thấy bảng hoặc gặp PDF scan, agent tự mở PDF ra xem thay vì kết thúc. Thêm việc thứ 7: bảng 200 dòng trên 8 trang (đúng toàn bộ mới đạt, chấp nhận một file gộp hoặc mỗi trang một file).

| Việc | Baseline | Có pdf-helper |
|---|---|---|
| Bảng kẻ ô | Đạt | Đạt |
| 2 trang, 2 bảng | Đạt | Đạt |
| Bảng có ô trống | Đạt | Đạt |
| PDF không có bảng | Đạt | Đạt |
| PDF scan | Đạt | Đạt (lần 1: không ra CSV) |
| Bảng không kẻ ô | Đạt | Đạt (lần 1: không ra CSV) |
| Bảng dài 200 dòng | Đạt (1 file gộp) | Đạt (8 file, mỗi trang một file) |
| **Tổng** | **7/7** | **7/7** |
| Tổng thời gian | 75 giây | 92 giây |
| Tổng số lượt | 44 | 63 |
| Tổng chi phí Claude Code báo | 1.28 USD | 1.52 USD |

Kết luận: pdf-helper đã hết hai lỗi của lần 1 nhưng chỉ **hòa** baseline, và tốn hơn một chút. Điều kiện "tốt hơn baseline" của gate **vẫn chưa đạt**.

Giới hạn: mỗi việc chạy 1 lần, dữ liệu giả, ảnh scan rõ nét. Bộ việc này không còn phân biệt được hai bên vì cả hai đều đạt tối đa.
