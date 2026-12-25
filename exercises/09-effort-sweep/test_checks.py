"""Test phần tính tiền và phần kiểm tra, không gọi model. Chạy: py test_checks.py"""
import unittest
from decimal import Decimal

from order_check import clean_order_number
from refund import refund
from trace import audit

CASE = {"prices": [60, 30, 20], "back": [1], "code": 10, "opened": False}


def trace(full="110", paid="99", kept="80", valid="no", before="19", final="19", answer="19"):
    return (f"<thinking>\n1. Full price of all games: {full}\n2. Customer paid for the games after the code: {paid}\n"
            f"3. Full price of the games kept: {kept}\n4. Code still valid for the games kept: {valid}\n5. Refund before the opened-game deduction: {before}\n6. Final refund: {final}\n"
            f"</thinking>\n<answer>{answer}</answer>")


class ChecksTest(unittest.TestCase):
    def test_refund(self):
        self.assertEqual(refund(**CASE), Decimal("19.00"))
        self.assertEqual(refund([60, 40, 10], [2], 10, False), Decimal("9.00"))  # giữ đúng 100 USD: mã còn hiệu lực

    def test_good_trace(self):
        self.assertEqual(audit(trace(), CASE), [])

    def test_wrong_step_with_right_answer(self):
        self.assertEqual(len(audit(trace(kept="30"), CASE)), 1)

    def test_answer_differs_from_trace(self):
        self.assertEqual(audit(trace(answer="27"), CASE), ["answer: got 27, expected 19.00"])

    def test_opened_game(self):
        opened = {**CASE, "opened": True}
        self.assertEqual(audit(trace(final="15.20", answer="15.20"), opened), [])
        self.assertEqual(len(audit(trace(), opened)), 2)

    def test_missing_trace(self):
        self.assertEqual(audit("<answer>19</answer>", CASE), ["wrong format"])

    def test_order_number(self):
        self.assertEqual(clean_order_number("ORD-48213"), "ORD-48213")
        for bad in ("ORD-120934", "ORD-7731", None):
            self.assertIsNone(clean_order_number(bad))


if __name__ == "__main__":
    unittest.main(verbosity=2)
