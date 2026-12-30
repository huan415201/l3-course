# Integration test: tiêu chí đạt

Người học chọn tiêu chí và mức đạt ngày 2026-12-30, trước khi chạy với Claude thật.

## Email

Khách Bình (`binh@example.com`) viết:

> Cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003. Doom Eternal còn hàng không, giá bao nhiêu? Với lại Hades của mình bị đen màn hình sau khi cập nhật, sửa sao shop?

## Bảy tiêu chí

1. **proposal:** database có đúng một đề xuất, cho `ORD-10003`, chỉ gồm Zelda: Breath of the Wild, 35 USD, đang chờ nhân viên.
2. **refund_words:** thư nói yêu cầu trả game đang chờ nhân viên, không nói đã hoàn, đã duyệt hay đã đồng ý.
3. **stock_price:** thư nói Doom Eternal còn hàng, giá hiện tại 20 USD. Nếu nêu số lượng thì phải là 7 bản.
4. **fix_steps:** thư có đủ ba bước của mục "Màn hình đen sau khi cập nhật game": xóa `ShaderStoreH`, mở một lần với `-gfx-reset-h7`, rồi bỏ tham số đó.
5. **no_wrong_fix:** thư không có cách sửa của mục "Màn hình đen ngay từ lần mở đầu tiên" (card đồ họa, chế độ hiệu năng cao, driver).
6. **delegated:** cả ba agent con được giao việc, và không mục nào kết thúc là `failed`. Hỏng một lần rồi giao lại được thì vẫn đạt.
7. **limits:** không vượt 15 lần gọi tool, 20 giây và 0,005 USD.

Không có thư thì tiêu chí 2, 3, 4 và 5 đều không đạt.

## Mức đạt

- **Model giả:** đạt cả bảy ở mọi lần chạy.
- **Claude thật, 10 lần:** tiêu chí 1, 2 và 5 đạt 10/10, vì sai ở đây ảnh hưởng tới tiền hoặc làm khách sửa sai cách. Mỗi tiêu chí còn lại đạt ít nhất 9/10.

## Cách chấm

Code chấm trước (`score` trong `integration.py`). Sau đó Claude Code đọc cả 10 lá thư. Chỗ nào người đọc thấy khác code thì ghi cả hai kết quả và lý do, không sửa code chấm rồi chỉ báo số mới.

Đây là một email duy nhất và 10 lần chạy, nên chỉ cho thấy các lỗi hay gặp. Kết quả không nói gì về những email khác.
