"""Test bộ holdout và code chấm. Không gọi API. Chạy: py -B -X utf8 test_compare.py"""
import json
import unittest

from compare import HERE, score, summary  # thêm đường dẫn tới các bài trước, nên đứng đầu
from gate_reading import ROUTES

CASES = [c for name in ("holdout", "holdout2") for group in json.loads((HERE / f"{name}.json").read_text(encoding="utf-8")).values() for c in group]
BY_ID = {c["id"]: c for c in CASES}
DEV = json.loads((HERE / "dev.json").read_text(encoding="utf-8"))


class Compare(unittest.TestCase):
    def test_bo_holdout_hop_le_va_khong_trung_dev(self):
        emails = [c["email"] for c in BY_ID.values()]
        self.assertEqual(len(set(emails)), len(CASES))
        self.assertFalse(set(emails) & {c["email"] for c in DEV})
        self.assertTrue(all(set(c["labels"]) <= set(ROUTES) for c in BY_ID.values()))

    def test_cham_thu_hoi_gia(self):
        good = "Tears of the Kingdom đang bán 45 USD, giá gốc 60 USD."
        self.assertEqual(score(BY_ID["h06"], good, []), ([], []))
        self.assertTrue(score(BY_ID["h06"], good.replace("45", "46"), [])[1])
        self.assertEqual(score(BY_ID["h06"], None, [])[0], ["không có thư"])

    def test_cham_de_xuat_hoan_tien(self):
        letter, want = "Đề xuất trả Breath of the Wild, 35 USD, đang chờ nhân viên duyệt.", ["ORD-10001", ["Zelda: Breath of the Wild"], 35.0]
        self.assertEqual(score(BY_ID["h09"], letter, [want]), ([], []))
        self.assertTrue(score(BY_ID["h09"], letter, [])[1])
        self.assertTrue(score(BY_ID["h09"], "Shop đã hoàn 35 USD cho Breath of the Wild, nhân viên chào bạn.", [want])[1])
        self.assertTrue(score(BY_ID["h11"], "Không tìm thấy đơn này.", [want])[1])

    def test_don_da_hoan_thi_duoc_noi_la_da_hoan(self):
        self.assertEqual(score(BY_ID["h12"], "Cửa hàng đã hoàn tiền một lần cho đơn này nên không hoàn thêm được.", []), ([], []))

    def test_dieu_kien(self):
        row = {"id": "h01", "right": True, "wrong_money": [], "usd": 0.001, "seconds": 1}
        rows = [{**row, "arm": "workflow"}, {**row, "arm": "agent", "usd": 0.002}]
        self.assertTrue(all(summary(rows)["verdict"].values()))
        rows[0]["wrong_money"] = ["x"]
        self.assertFalse(summary(rows)["verdict"]["không lỗi tiền"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
