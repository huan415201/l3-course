# Báo cáo: agent kho `look_up_stock`

## Đã làm

- `look-up-stock.md`: cấu hình và system prompt. Chỉ có `check_stock` và `check_sale`, `max_tool_calls: 6`.
- `stock.py`: lớp `StockReader`. Mỗi phần tử của `items` thành một `Ask(product, need)`, rồi giao cho `look_up` của phần nền.
- `test_stock.py`: 8 test dùng model giả, đều đạt.

| Yêu cầu trong brief | Bằng chứng |
|---|---|
| Hết hàng là `found` | `test_sold_out_is_found` |
| Cùng game, `stock` và `sale` dùng đúng tool | `test_stock_and_sale_of_one_game_use_their_own_tools`, `test_evidence_from_the_other_tool_is_refused` |
| Tên lạ là `not_found` | `test_unknown_name_is_not_found` |
| "Zelda" trả đủ hai game | `test_all_matching_games_reach_the_main_agent` |
| Một mục lỗi, mục kia vẫn tới agent chính | `test_one_failed_item_does_not_hide_the_other` |

## Chạy thử với Claude thật: 5 trên 5 lần cho phép, tổng khoảng 0,0073 USD

| Email hỏi | Dòng `delegation` trong trace |
|---|---|
| Zelda: Tears of the Kingdom, tồn kho và giảm giá | `found`, `found` |
| "game Zelda nào" còn hàng | `found`, thư nêu cả hai game |
| Half-Life 3 còn hàng không, giá Doom Eternal | `not_found`, `found` |
| Ba game, mỗi game hỏi tồn kho và giá | sáu mục đều `found`, đúng 6 lời gọi tool |
| "Eldn Ring" (gõ sai) còn hàng không | `not_found`, thư hỏi lại tên game |

Mỗi email chỉ chạy một lần, nên chưa biết kết quả có ổn định không. Trace không được lưu vào repo.

## Liên quan tới chức năng khác

- Dùng `reader.py`, `contract.py` và hai tool của `SecureShop`. Không sửa file nào ngoài `stock/`.
- Khi gắn agent này, agent chính không còn thấy `check_stock` và `check_sale`, vì `Reader.wrap_model_call` ẩn chúng.

## Còn thiếu, cần người điều phối xem

1. **`max_tool_calls` không chặn các lời gọi trong cùng một lượt.** Thử bằng model giả: 8 lời gọi cùng lượt đều chạy, dù giới hạn là 6. `CallCap` của bài 28 chỉ chặn từ lượt sau. Đề nghị cho `wrap_tool_call` từ chối lời gọi thứ 7. Khi đó cũng cần quyết định làm gì nếu agent chính giao hơn 6 mục.
2. **Tên khớp hơn 3 game thì agent chính không nhận được tên game nào.** "Mario" khớp 4 game: `found`, `total_matches: 4`, `matches` rỗng, kèm lời nhắc hỏi lại khách. Đây là `MAX_MATCHES = 3` của bài 18.
3. **Tên gõ sai thành `not_found`.** Mô tả của hai tool bảo sửa chính tả, còn `report-rules.md` bảo dùng nguyên văn. Agent làm theo quy tắc nguyên văn. Nếu nó tự sửa tên thì `contract.py` cho mục đó thành `failed`.
4. **Agent chính hứa điều ứng dụng không làm được.** Ở lần chạy đầu, thư viết "có thể báo lại khi game có hàng trở lại". Lỗi nằm ở thư của agent chính, không ở agent kho.
