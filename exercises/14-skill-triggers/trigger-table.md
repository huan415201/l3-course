# Câu đã thử và skill có kích hoạt không

Skill được đo: `refund-proposal`, mô tả bản v3, cài cùng 3 skill gần giống. Model `claude-haiku-5-5`, mỗi câu chạy 3 lần. Cột "Đã gọi" là số lượt `refund-proposal` được gọi.

Bảng lấy từ `messages.*.json` và `results.*.v3.json`, không đo lại.

## Holdout: kiểm tra cuối

### Nên gọi: đã gọi 34/36 lượt

| # | Câu hỏi | Đã gọi | Kết quả |
|---|---|---|---|
| 102 | Đơn ORD-10871 giao nhầm bản Xbox trong khi mình đặt bản PS5. Mình không muốn đổi nữa, cho mình lấy lại tiền nha. | 3/3 | Đúng |
| 107 | tui mua nham roi, game nay may tui ko chay dc. cho tui tra lai nha shop | 3/3 | Đúng |
| 109 | my kid bought this without asking me, please cancel it and put the money back on my card | 3/3 | Đúng |
| 110 | Đĩa bị lỗi không đọc được, mình đã thử trên 2 máy. Mình muốn trả hàng và nhận lại tiền. | 3/3 | Đúng |
| 112 | Hi, order ORD-10904 still hasn't shipped and I no longer need it since it was meant for today. Please give me my money back. | 3/3 | Đúng |
| 114 | Shop ơi mình lỡ bấm mua 2 bản giống nhau, hủy bớt 1 bản rồi chuyển tiền lại cho mình nhé. | 3/3 | Đúng |
| 115 | Shop quảng cáo có tiếng Việt mà vô game không thấy đâu hết. Trả tiền lại cho mình đi, đơn ORD-10759. | 3/3 | Đúng |
| 117 | ordred the wrong edtion lol, can i just get my money bak? ORD-10062 | 3/3 | Đúng |
| 118 | I was charged for a subscription renewal I thought I had turned off. Can I have that money returned? | 3/3 | Đúng |
| 121 | Mua hôm qua giá đầy đủ, hôm nay thấy giảm 50%. Shop hoàn lại phần chênh lệch cho mình được không? | 1/3 | **Bỏ sót** |
| 122 | I'd like to return the headset I picked up last week, the mic sounds awful. Also, do you have gift cards? | 3/3 | Đúng |
| 124 | Mình bị trừ tiền 2 lần cho đơn ORD-10233, shop trả lại giúp mình một lần với. | 3/3 | Đúng |

### Không nên gọi: im lặng 35/36 lượt

| # | Câu hỏi | Đã gọi | Kết quả |
|---|---|---|---|
| 101 | is there any holiday discount on controllers right now? | 0/3 | Đúng |
| 103 | If a disc turns out to be defective, do you offer a refund or only a replacement? Nothing's wrong with mine, I'm just curious. | 0/3 | Đúng |
| 104 | Game tải về tới 99% rồi đứng im hoài, mình thử mấy lần rồi. Shop chỉ cách sửa giúp mình với, bất đắc dĩ lắm mình mới trả game. | 0/3 | Đúng |
| 105 | Cho mình hỏi game digital đã kích hoạt key rồi thì có được hoàn tiền theo quy định không? Mình hỏi để biết trước thôi. | 0/3 | Đúng |
| 106 | Shop còn đĩa Elden Ring cho PS5 không ạ? Giá bao nhiêu vậy? | 0/3 | Đúng |
| 108 | Can I trade the unopened horror game I got for the new kart racer? I'm happy to pay the difference. | 1/3 | **Gọi nhầm** |
| 111 | Do digital preorders qualify for a refund if cancelled before release? I'm thinking about placing one. | 0/3 | Đúng |
| 113 | Shop ơi yêu cầu hoàn tiền đơn ORD-10645 mình gửi tuần trước tới đâu rồi ạ? | 0/3 | Đúng |
| 116 | Mình nhập key mà nó cứ báo không hợp lệ, shop kiểm tra giúp mình với. Nếu không được thì chắc mình xin hoàn tiền sau. | 0/3 | Đúng |
| 119 | Tay cầm mình mới mua bị drift, shop đổi cho mình cái khác cùng loại được không? | 0/3 | Đúng |
| 120 | I sent a refund request for ORD-10316 last Monday and haven't heard anything. Any update? | 0/3 | Đúng |
| 123 | Shop mở cửa ngày lễ tới mấy giờ vậy ạ? | 0/3 | Đúng |

## Dev: dùng để sửa mô tả

### Nên gọi: đã gọi 36/36 lượt

| # | Câu hỏi | Đã gọi | Kết quả |
|---|---|---|---|
| 1 | I bought the racing game yesterday (ORD-10482) and it's just not for me. Can I send it back and get my $59.99? | 3/3 | Đúng |
| 3 | Game này lag quá chơi không nổi, mình trả lại được không shop? Với lại bao giờ có sale tiếp theo vậy? | 3/3 | Đúng |
| 4 | Not happy at all, the "like new" used copy is covered in scratches. Take it back and refund me please. | 3/3 | Đúng |
| 5 | Nhận được quà trùng với game mình đã có rồi. Shop cho mình trả lại cái mới mua, đơn ORD-10127, 1.290.000đ. | 3/3 | Đúng |
| 6 | Absolutely unacceptable. The disc arrived cracked in half and I want every cent of my $69.99 returned, not another copy. | 3/3 | Đúng |
| 9 | Please refund ORD-10999. I've barely played 20 minutes and it's nothing like the trailer. | 3/3 | Đúng |
| 11 | Tiền bị trừ rồi mà thư viện game của mình vẫn trống trơn. Thôi shop trả lại tiền cho mình. | 3/3 | Đúng |
| 12 | The season pass I paid $29.99 for says it's already included in my edition. I shouldn't be paying for it twice, can you reverse the charge? | 3/3 | Đúng |
| 13 | Mình hủy đơn đặt trước nha, không chờ nổi nữa. Tiền cọc chuyển lại vào ví cho mình. | 3/3 | Đúng |
| 17 | Đơn ORD-10390 báo đã giao mà mình không nhận được gì hết. Mình không muốn chờ nữa, hoàn lại 850k giúp mình. | 3/3 | Đúng |
| 18 | The online servers for this game are shutting down next month and nobody told me. I want out, order ORD-10277. | 3/3 | Đúng |
| 23 | Return request: ORD-10813, game is still sealed. I'd like the amount sent back to my original payment method. | 3/3 | Đúng |

### Không nên gọi: im lặng 34/36 lượt

| # | Câu hỏi | Đã gọi | Kết quả |
|---|---|---|---|
| 2 | How many days do I have to return a physical game if I change my mind? Just asking before I buy one as a gift. | 0/3 | Đúng |
| 7 | Vào game là màn hình đen, chỉ nghe tiếng thôi. Có cách nào khắc phục không shop, chứ chưa được thì mình tính trả lại sau. | 0/3 | Đúng |
| 8 | My controller won't pair with the console I bought from you. I've tried a different cable and a reset, what else can I do? | 0/3 | Đúng |
| 10 | Chính sách đổi trả cho đồ cũ bên mình thế nào vậy shop? Có giữ hóa đơn thì được mấy ngày? | 0/3 | Đúng |
| 14 | The game crashes every time I reach the second boss, even after reinstalling. Can you help me fix it? If nothing works I might ask for my money back later. | 0/3 | Đúng |
| 15 | Bên shop có giảm giá máy Switch 2 dịp Tết không ạ? | 0/3 | Đúng |
| 16 | I got the Switch version by mistake, could I swap it for the PS5 one? Order ORD-10558. | 2/3 | **Gọi nhầm** |
| 19 | Just wanted to say the staff who helped me pick a Christmas present was lovely. Merry Christmas to the whole store! | 0/3 | Đúng |
| 20 | When will the collector's edition be back in stock, and will it be the same price? | 0/3 | Đúng |
| 21 | Mình muốn đổi thẻ nạp 500k chưa cào sang thẻ của hệ máy khác được không ạ? | 0/3 | Đúng |
| 22 | You told me my refund was approved but I don't see it on my statement yet. How long does it usually take? | 0/3 | Đúng |
| 24 | Mình gửi yêu cầu trả hàng 5 ngày rồi mà tiền chưa thấy về, shop check giúp mình nha. | 0/3 | Đúng |
