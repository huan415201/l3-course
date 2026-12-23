---
name: pdf-helper
description: Extracts tables from PDF files into CSV. Use when the user asks to extract tables, lists or rows of data from a PDF. Not for answering questions about the data or other PDF tasks.
---

## Workflow
Chạy script bằng Python của môi trường đã cài `requirements.txt`. Nếu thiếu thư viện, hỏi người dùng trước khi cài.

1. Nếu người dùng chưa đưa file PDF thì hỏi họ đường dẫn hoặc nhờ họ gửi file. Không tự đoán đường dẫn.
2. Chạy `scripts/extract.py FILE.pdf THU_MUC_KET_QUA`. Mỗi bảng được lưu thành một file CSV.
3. Nếu script báo lỗi thì làm theo mã kết thúc. Không tự bịa ra output.
   - Mã 2 (đầu vào sai): báo lỗi và hỏi lại file.
   - Mã 3 (script không tìm thấy bảng) hoặc mã 4 (PDF scan): chưa kết thúc, vì script chỉ nhận ra bảng có đường kẻ và có chữ. Tự mở PDF ra xem:
     - Có bảng: ghi đúng những gì nhìn thấy ra CSV trong thư mục kết quả, đối chiếu lại từng dòng với PDF, rồi làm tiếp bước 4. Ô nào không đọc rõ thì để trống và báo vị trí, không đoán. Báo cho người dùng rằng bảng này được đọc trực tiếp, không qua script, nên cần kiểm tra lại.
     - Không có bảng, hoặc ảnh quá mờ: báo đúng lý do rồi kết thúc, không tạo CSV.
   - Mã 5 (file kết quả đã có): hỏi người dùng. Chỉ thêm `--overwrite` khi họ đồng ý.
4. Chạy `scripts/validate.py` với các file CSV vừa tạo. Nếu lỗi thì sửa và kiểm tra lại, tối đa 3 lần kiểm tra. Chỉ sửa theo nội dung có trong PDF, không tự điền số liệu. Nếu lần thứ 3 vẫn lỗi thì kết thúc, báo cho người dùng còn lỗi gì, ở dòng nào, đã thử sửa gì, và nhờ họ kiểm tra lại file.
5. Báo cho người dùng các file đã lưu và mọi cảnh báo của script. Nếu script cảnh báo có trang chỉ có ảnh, xem các trang đó như mã 4.

## Checklist
- [ ] Đã xác nhận file đầu vào
- [ ] Đã kiểm tra file CSV
- [ ] Đã báo kết quả cho người dùng

## Ví dụ
Yêu cầu: "lấy hết tất cả bảng trong report.pdf"
Kết quả: `report_trang1_bang1.csv`, `report_trang2_bang1.csv`, kèm số dòng và số cột của mỗi bảng.
