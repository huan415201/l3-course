# Cách chấm trigger, chốt trước khi đo

- Mỗi tin nhắn chạy 3 lần, mỗi lần một phiên mới, có đủ 4 skill. Ghi skill đầu tiên được gọi.
- Precision và recall tính cho `refund-proposal`, theo lượt chạy.
- Ngưỡng tạm: precision và recall đều từ 90% trên holdout set. Khóa học chưa cho biết "team threshold", nên số này là tự đặt.
- Sửa description dựa trên dev set. Holdout set chỉ đo sau khi sửa xong, so bản cũ với bản mới.
- Label `refund-proposal` hay không do người học quyết định. Label của ba sibling skills suy ra từ `boundary.md` và ý định của câu.
