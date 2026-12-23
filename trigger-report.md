# Kết quả đo trigger: pdf-helper

## Lần 1 (2026-12-22)
Cách đo: 20 prompt, mỗi prompt chạy 1 lần trong một phiên Claude Code 2.1.355 mới, ghi skill đầu tiên được gọi (tối đa 5 lượt).

Description: `Extracts tables from PDF files. Use when the user asks to extract tables from a PDF. Not for other PDF tasks.`

| Nhãn | pdf-helper | pdf | docx | xlsx | không gọi skill | Tổng |
|---|---|---|---|---|---|---|
| Nên gọi | **9** | 1 | 0 | 0 | 0 | 10 |
| Không nên gọi | **1** | 4 | 2 | 1 | 2 | 10 |

- Precision = 9 / (9 + 1) = 90%
- Recall = 9 / 10 = 90%

Hai câu sai:
- Bỏ sót: "lấy danh sách hàng giảm giá trong file sale.pdf" (agent chọn pdf)
- Gọi nhầm: "xem bảng trong report.pdf rồi cho biết tháng nào doanh thu cao nhất"

Giới hạn: mỗi câu mới chạy 1 lần nên kết quả có thể dao động. Ngưỡng của team chưa có.

## Lần 2 (2026-12-22, sau khi sửa description)
Cùng cách đo, cùng 20 prompt.

Description: `Extracts tables from PDF files into CSV. Use when the user asks to extract tables, lists or rows of data from a PDF. Not for answering questions about the data or other PDF tasks.`

| Nhãn | pdf-helper | pdf | docx | xlsx | không gọi skill | Tổng |
|---|---|---|---|---|---|---|
| Nên gọi | **10** | 0 | 0 | 0 | 0 | 10 |
| Không nên gọi | **0** | 4 | 1 | 1 | 4 | 10 |

- Precision = 10 / 10 = 100% (trước: 90%)
- Recall = 10 / 10 = 100% (trước: 90%)

Giới hạn: description được sửa dựa trên lỗi của chính 20 prompt này, và mỗi câu mới chạy 1 lần. Chưa thử với prompt mới.
