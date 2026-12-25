# Biên bản review script

Skill: `refund-proposal`. Ngày: 2026-12-25.

| Script | SHA-256 (xuống dòng kiểu LF) |
|---|---|
| `check_refund.py` | `8f95ed0d03e504a095555f45fd6e78d5d55ba2c8b219288c74c08ae0a3b2c15a` |

| Câu hỏi | Kết quả | Bằng chứng |
|---|---|---|
| Có dùng thư viện ngoài không? | Không | Chỉ `argparse`, `json`, `re`, `decimal`, `pathlib`, đều có sẵn trong Python |
| Có gọi mạng không? | Không | Không có thư viện hay lệnh gọi mạng |
| Có ghi hoặc xóa file không? | Không | Chỉ có `read_text` để đọc `assets/orders.json` |
| Có chạy lệnh khác không? | Không | Không có `subprocess`, `os.system`, `eval`, `exec` |
| Có kiểm tra input không? | Có | `order_number` và `money` từ chối giá trị sai định dạng |

**Phạm vi quyền:** đọc một file `assets/orders.json`, in kết quả ra màn hình.

**Degree of freedom: thấp.** Agent phải chạy đúng script này với hai tham số cố định và chép nguyên output. Kiểm tra tiền chỉ có một kết quả đúng, nên agent không được tự chọn cách làm.

**Người review:** người học trả lời câu hỏi gọi mạng. Claude, cũng là người viết script, điền các câu còn lại.

**Chưa có peer review độc lập.** Cần một người khác đọc script và xác nhận trên PR.

Script bị sửa thì hash đổi và `test_review.py` báo lỗi. Khi đó phải review lại rồi mới cập nhật hash.
