"""Kiểm tra bộ email có đáp án hợp lệ. Không gọi API. Chạy: py -B -X utf8 test_cases.py"""
import json
import unittest
from collections import Counter
from pathlib import Path

from gate_reading import ROUTES, in_email

CASES = json.loads((Path(__file__).resolve().parent / "dev.json").read_text(encoding="utf-8"))


class Cases(unittest.TestCase):
    def test_moi_email_co_ma_va_noi_dung_rieng(self):
        for field in ("id", "email"):
            self.assertEqual(len({c[field] for c in CASES}), len(CASES))

    def test_nhan_hop_le_va_nhan_nao_cung_co_it_nhat_bon_email(self):
        self.assertTrue(all(c["labels"] and set(c["labels"]) <= set(ROUTES) for c in CASES))
        count = Counter(c["labels"][0] for c in CASES)
        self.assertTrue(all(count[label] + sum(label in c["labels"][1:] for c in CASES) >= 4 for label in ROUTES), count)

    def test_game_va_ma_don_trong_dap_an_co_that_trong_email(self):
        for c in CASES:
            for value in (c["game"], c["order"]):
                self.assertTrue(value is None or in_email(value, c["email"]), c["id"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
