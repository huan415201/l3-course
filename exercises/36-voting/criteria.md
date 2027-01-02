# Điều kiện để dùng voting ở bước đọc email

Người học chốt ngày 2027-01-02, trước khi đo.

## Hai cách được so

- **Hiện tại:** đọc 1 lần, rồi qua Gate 1 và ngưỡng confidence 0,7 của bài 35.
- **Voting:** đọc 3 lần cùng lúc. Mỗi lần đều phải qua Gate 1 và ngưỡng, và cả 3 lần phải **đồng thuận** về nhãn, tên game và mã đơn. Không thì chuyển cho nhân viên. Câu trích và confidence không được đem ra so, vì hai lần đọc đúng vẫn có thể khác nhau ở đó.

Mỗi email của `holdout.json` được đọc 9 lần. Cách hiện tại tính trên 9 lần đọc riêng. Voting tính trên 3 nhóm, mỗi nhóm 3 lần đọc liên tiếp. Hai cách dùng chung kết quả đọc.

## Các con số

- **Đọc sai lọt qua:** email đi tiếp vào workflow hoặc agent trong khi nhãn sai, hoặc đi vào workflow mà tên game hay mã đơn khác đáp án.
- **Chuyển thừa:** đáp án không phải `unclear` nhưng email bị chuyển cho nhân viên. Tỷ lệ tính trên các email có đáp án khác `unclear`.
- **Chi phí và thời gian** mỗi email. Thời gian của voting là thời gian của lần đọc chậm nhất trong nhóm.

## Điều kiện

Chỉ dùng voting khi đạt cả hai:

1. Tỷ lệ đọc sai lọt qua giảm ít nhất một nửa so với cách hiện tại.
2. Tỷ lệ chuyển thừa tăng không quá 10 điểm phần trăm.

Người học ưu tiên chất lượng, nên chấp nhận workflow đắt hơn agent. Chi phí vẫn được báo cáo.

Cách hiện tại không để lọt lỗi nào thì kết luận là chưa có lý do để dùng voting.
