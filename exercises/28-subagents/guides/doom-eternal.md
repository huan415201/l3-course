# Hướng dẫn sửa lỗi: Doom Eternal

Tài liệu giả, viết cho bài tập. Các tham số và tên file trong đây không có thật.

## Màn hình đen ngay từ lần mở đầu tiên

Dấu hiệu: game chưa từng hiện hình lần nào trên máy này, nhưng vẫn nghe thấy nhạc.
Nguyên nhân thường gặp: máy đang dùng card đồ họa tích hợp thay vì card rời.
1. Mở cài đặt đồ họa của Windows và thêm Doom Eternal vào danh sách ứng dụng.
2. Chọn chế độ hiệu năng cao cho Doom Eternal, rồi khởi động lại máy.
3. Nếu vẫn đen, cập nhật driver của card đồ họa.
Không xóa file save trong trường hợp này, vì lỗi không liên quan tới save.

## Màn hình đen sau khi cập nhật game

Dấu hiệu: trước đó game chạy bình thường, sau bản cập nhật 6.66 thì chỉ thấy màn hình đen.
Nguyên nhân thường gặp: bộ nhớ đệm hình ảnh của bản cũ không còn hợp với bản mới.
1. Thoát hẳn game, rồi xóa thư mục VulkanPipeD trong thư mục cài đặt.
2. Mở game một lần với tham số -vkrebuild-d5 để tạo lại cấu hình hình ảnh.
3. Bỏ tham số đó đi và mở game như bình thường.
Cài lại game không sửa được lỗi này, vì thư mục VulkanPipeD không bị xóa khi gỡ cài đặt.

## Game giật hoặc tụt khung hình

Dấu hiệu: hình bị khựng khi có nhiều hiệu ứng, nhưng game không thoát.
Máy nên có ít nhất 8 GB bộ nhớ RAM trống trước khi mở Doom Eternal.
1. Tắt các chương trình quay màn hình và trình duyệt đang mở.
2. Mở file doom_local.cfg và đặt giới hạn khung hình là 120.
3. Giảm chất lượng bóng đổ xuống mức vừa.
Nếu chỉ giật trong vài phút đầu thì đó là lúc game tạo bộ nhớ đệm, và sẽ tự hết.

## Không có tiếng trên loa

Dấu hiệu: cả nhạc và hiệu ứng đều mất khi dùng loa có dây.
1. Kiểm tra thanh âm lượng riêng của Doom Eternal trong bộ trộn âm lượng của Windows.
2. Trong game, chọn lại thiết bị phát là thiết bị mặc định.
3. Khởi động lại game để thay đổi có hiệu lực.
Không cần đổi tần số lấy mẫu khi dùng loa có dây.

## Không có tiếng trên tai nghe Bluetooth

Dấu hiệu: loa vẫn có tiếng, nhưng tai nghe Bluetooth thì im lặng trong game.
Nguyên nhân thường gặp: tai nghe đang ở chế độ gọi thoại, hoặc sai tần số lấy mẫu.
1. Trong cài đặt âm thanh của Windows, tắt chế độ gọi thoại (Hands-Free) của tai nghe.
2. Đặt tần số lấy mẫu của tai nghe là 96000 Hz.
3. Ngắt rồi kết nối lại tai nghe trước khi mở Doom Eternal.
Cập nhật driver của card đồ họa không ảnh hưởng tới lỗi này.

## Tay cầm không nhận

Dấu hiệu: bàn phím vẫn điều khiển được, nhưng tay cầm không có phản ứng.
1. Rút các tay cầm khác ra, chỉ để lại một chiếc.
2. Bật hỗ trợ tay cầm trong phần cài đặt của trình khởi chạy.
3. Mở Doom Eternal sau khi đã cắm tay cầm, không cắm khi game đang chạy.
Tay cầm không chính hãng có thể cần thêm phần mềm của hãng.

## Game thoát ngay khi vừa mở

Dấu hiệu: cửa sổ hiện ra rồi biến mất trong vài giây, không có thông báo lỗi.
1. Dùng chức năng kiểm tra tính toàn vẹn của file trong trình khởi chạy.
2. Thêm thư mục của Doom Eternal vào danh sách cho phép của phần mềm diệt virus.
3. Đổi tên file doom_local.cfg để game tự tạo file mới.
Đổi tên file cấu hình sẽ đưa phần cài đặt hình ảnh về mặc định, nhưng không mất save.

## Mất file save

Dấu hiệu: vào game thì chỉ thấy nút bắt đầu mới.
File save nằm ở Saved Games\DoomEternal\base.
1. Kiểm tra thư mục trên có còn file không, trước khi làm bất cứ điều gì khác.
2. Nếu còn, sao chép cả thư mục sang nơi khác để giữ an toàn.
3. Tắt đồng bộ đám mây, mở game, rồi thoát và bật đồng bộ lại.
Không bấm bắt đầu mới, vì save cũ có thể bị ghi đè.

## Đồng bộ đám mây báo xung đột

Dấu hiệu: trình khởi chạy hỏi giữ bản trên máy hay bản trên đám mây.
1. So sánh ngày giờ của hai bản trước khi chọn.
2. Sao chép thư mục Saved Games\DoomEternal\base ra ngoài để dự phòng.
3. Chọn bản có ngày giờ mới hơn.
Chọn nhầm thì vẫn khôi phục được từ bản dự phòng vừa tạo.

## Không vào được chế độ chơi mạng

Dấu hiệu: game chạy bình thường, nhưng không thấy phòng hoặc không mời được bạn.
1. Kiểm tra hai máy đang dùng cùng phiên bản 6.66.
2. Mở cổng 27052 trên router nếu mạng chặn kết nối.
3. Tắt VPN rồi thử lại.
Lỗi này không liên quan tới key hay đơn hàng.

## Bản cập nhật bị kẹt

Dấu hiệu: tiến độ cập nhật đứng yên hơn 30 phút.
1. Kiểm tra ổ đĩa còn trống ít nhất gấp đôi dung lượng bản cập nhật.
2. Tạm dừng rồi tiếp tục cập nhật.
3. Xóa bộ nhớ đệm tải xuống của trình khởi chạy.
Không tắt máy khi game đang ghi file, vì có thể phải tải lại từ đầu.

## Game hiện sai ngôn ngữ

Dấu hiệu: chữ trong game không phải ngôn ngữ đã chọn.
1. Đổi ngôn ngữ trong phần thuộc tính của game ở trình khởi chạy.
2. Chờ trình khởi chạy tải thêm gói ngôn ngữ.
3. Nếu chưa đổi, sửa dòng language trong file doom_local.cfg.
Một số ngôn ngữ chỉ có chữ, không có lồng tiếng.
