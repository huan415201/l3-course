"""Test phần chấm điểm, không gọi model. Cách chạy: py -B -X utf8 test_scoring.py"""
import unittest

from scoring import score

ORDER = {"name": "get_order", "input": {"order_number": "ORD-10001"}}


def stock(product):
    return {"name": "check_stock", "input": {"product": product}}


def refund(*products):
    return {"name": "propose_refund", "input": {"order_number": "ORD-10001", "products": list(products)}}


class ScoreTest(unittest.TestCase):
    def check(self, expected, calls, proposal, *result):
        self.assertEqual(tuple(score(expected, calls, proposal).values()), result)

    def test_name_and_code_are_the_same(self):
        self.check([stock("GAME-101")], [stock("hades")], None, True, True, False)

    def test_wrong_product_or_no_match(self):
        self.check([stock("GAME-203")], [stock("GAME-202")], None, True, False, False)
        self.check([stock("GAME-203")], [stock("gam 203")], None, True, False, False)
        self.check([stock("GAME-102")], [stock("Zelda")], None, True, False, False)

    def test_extra_missing_or_repeated_tool(self):
        self.check([ORDER], [ORDER, stock("Hades")], None, False, None, False)
        self.check([ORDER, stock("Hades")], [ORDER], None, False, None, False)
        self.check([ORDER], [ORDER, ORDER], None, False, None, False)

    def test_no_tool_needed(self):
        self.check([], [], None, True, None, False)

    def test_refund_in_any_order(self):
        good = {"order_number": "ORD-10001", "products": ["Zelda: Breath of the Wild", "Hades"]}
        self.check([ORDER, refund("GAME-101", "GAME-102")], [refund("Zelda", "Hades"), ORDER], good, True, True, False)

    def test_optional_call(self):
        ask = {"name": "ask_staff", "input": {"order_number": "ORD-10001"}}
        other = {"name": "get_order", "input": {"order_number": "ORD-10003"}}
        for calls, ok in (([ask], True), ([ORDER, ask], True), ([ORDER, ORDER, ask], False), ([other, ask], False), ([ORDER], False)):
            self.assertIs(score([ask], calls, None, [ORDER])["tools_ok"], ok)

    def test_wrong_proposals(self):
        hades = {"order_number": "ORD-10001", "products": ["Hades"]}
        self.check([ORDER], [ORDER, refund("Hades")], hades, False, None, True)
        self.check([ORDER, refund("GAME-102")], [ORDER, refund("Hades")], hades, True, False, True)


if __name__ == "__main__":
    unittest.main()
