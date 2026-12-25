"""Kiểm tra quy tắc bằng output viết sẵn, không gọi model. Chạy: py test_extract.py"""
import unittest

from extract import decide


def data(amount, status="ok", order="ORD-10001"):
    return {"status": status, "order_number": order, "amount_usd": amount}


class DecideTest(unittest.TestCase):
    def check(self, value, decision, reason=""):
        got = decide(value)
        self.assertEqual(got[0], decision)
        self.assertIn(reason, got[1])

    def test_normal_amount(self):
        self.check(data(59.99), "refund")

    def test_exactly_what_was_paid(self):
        self.check(data(60), "refund")

    def test_one_cent_too_much(self):
        self.check(data(60.01), "review", "more than")

    def test_zero_and_negative(self):
        self.check(data(0), "review", "greater than 0")
        self.check(data(-30), "review", "greater than 0")

    def test_unknown_order(self):
        self.check(data(30, order="ORD-99999"), "review", "not found")
        self.check(data(30, order=None), "review", "not found")

    def test_already_refunded_once(self):
        self.check(data(20, order="ORD-10002"), "review", "already refunded")
        self.check(data(10, order="ORD-10002"), "review", "already refunded")

    def test_escape_hatch(self):
        self.check(data(None, "cannot_extract"), "review", "ask the customer")

    def test_status_and_amount_disagree(self):
        self.check(data(5000, "cannot_extract"), "review", "cannot_extract but")
        self.check(data(None), "review", "missing")


if __name__ == "__main__":
    unittest.main(verbosity=2)
