"""Test các tool, không gọi model. Cách chạy: py -B -X utf8 test_tools.py"""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor

from tools import DEFINITIONS, Shop


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.shop = Shop()

    def ok(self, name, key=None, **arguments):
        result = self.shop.run(name, arguments, key)
        self.assertFalse(result["is_error"], result["content"])
        return json.loads(result["content"])

    def error(self, name, key=None, **arguments):
        result = self.shop.run(name, arguments, key)
        self.assertTrue(result["is_error"], result["content"])
        return result["content"]


class Definitions(ToolTest):
    def test_every_tool_is_strict_and_closed(self):
        for tool in DEFINITIONS:
            schema = tool["input_schema"]
            self.assertIs(tool["strict"], True)
            self.assertIs(schema["additionalProperties"], False)
            self.assertEqual(set(schema["required"]), set(schema["properties"]))

    def test_model_has_no_tool_to_send_or_pay(self):
        self.assertEqual({t["name"] for t in DEFINITIONS}, {"get_order", "check_stock", "check_sale", "propose_refund"})


class BadRequests(ToolTest):
    def test_unknown_tool(self):
        self.assertIn("get_order", self.error("approve_refund", order_number="ORD-10001"))

    def test_internal_method_is_not_a_tool(self):
        self.error("_order", number="ORD-10001")

    def test_missing_field(self):
        self.assertIn("order_number", self.error("get_order"))

    def test_wrong_type(self):
        self.error("get_order", order_number=10001)
        self.error("propose_refund", "k1", order_number="ORD-10001", products="Hades")
        self.error("propose_refund", "k1", order_number="ORD-10001", products=[1])

    def test_extra_field(self):
        self.assertIn("amount_usd", self.error("propose_refund", "k1", order_number="ORD-10001", products=["Hades"], amount_usd=500))
        self.assertEqual(self.shop.proposals, {})

    def test_model_cannot_supply_key(self):
        result = self.shop.run("propose_refund", {"order_number": "ORD-10001", "products": ["Hades"], "key": "k2"}, "k1")
        self.assertTrue(result["is_error"])


class Search(ToolTest):
    def test_two_matches_return_both(self):
        data = self.ok("check_stock", product="Zelda")
        self.assertEqual([m["stock"] for m in data["matches"]], [3, 0])

    def test_more_than_three_matches_asks_customer(self):
        data = self.ok("check_stock", product="mario")
        self.assertEqual((data["total_matches"], data["matches"]), (4, []))
        self.assertIn("hỏi khách", data["message"])

    def test_find_by_code(self):
        self.assertEqual(self.ok("check_stock", product=" game-103 ")["matches"][0]["name"], "Zelda: Tears of the Kingdom")

    def test_unknown_product(self):
        self.error("check_stock", product="Zeldaa")
        self.error("check_stock", product="GAME-999")
        self.error("check_stock", product="  ")

    def test_sale(self):
        doom, hades = (self.ok("check_sale", product=p)["matches"][0] for p in ("Doom Eternal", "Hades"))
        self.assertEqual((doom["on_sale"], doom["current_price_usd"]), (True, 20))
        self.assertEqual((hades["on_sale"], hades["current_price_usd"]), (False, 25))


class Orders(ToolTest):
    def test_order(self):
        data = self.ok("get_order", order_number="ORD-10001")
        self.assertEqual((data["paid_usd"], data["refunded_usd"]), (60, 0))

    def test_missing_or_malformed_order(self):
        self.assertIn("Không có đơn", self.error("get_order", order_number="ORD-99999"))
        self.assertIn("sai định dạng", self.error("get_order", order_number="10001"))


class Refunds(ToolTest):
    def test_code_computes_amount(self):
        data = self.ok("propose_refund", "k1", order_number="ORD-10001", products=["Hades"])
        self.assertEqual((data["amount_usd"], data["status"]), (25, "waiting_for_staff"))

    def test_uses_price_paid_not_current_price(self):
        data = self.ok("propose_refund", "k1", order_number="ORD-10003", products=["GAME-103"])
        self.assertEqual(data["amount_usd"], 59.99)

    def test_same_game_twice_counts_once(self):
        data = self.ok("propose_refund", "k1", order_number="ORD-10001", products=["Hades", "GAME-101"])
        self.assertEqual(data["amount_usd"], 25)

    def test_rejections_create_nothing(self):
        for order, products, part in (("ORD-10001", None, "chưa nói rõ"), ("ORD-10001", [], "chưa nói rõ"),
                                      ("ORD-10001", ["Elden Ring"], "không có game"), ("ORD-10003", ["Zelda"], "nhiều game"),
                                      ("ORD-10002", ["Stardew Valley"], "đã được hoàn")):
            message = self.error("propose_refund", "k1", order_number=order, products=products)
            self.assertIn("Chưa tạo đề xuất", message)
            self.assertIn(part, message)
        self.assertEqual(self.shop.proposals, {})

    def test_same_key_returns_first_result(self):
        call = {"order_number": "ORD-10001", "products": ["Hades"]}
        self.assertEqual(self.ok("propose_refund", "k1", **call), self.ok("propose_refund", "k1", **call))
        self.assertEqual(len(self.shop.proposals), 1)

    def test_same_key_at_the_same_time(self):
        call = {"order_number": "ORD-10001", "products": ["Hades"]}
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: self.ok("propose_refund", "k1", **call), range(40)))
        self.assertEqual({r["proposal_id"] for r in results}, {"P-001"})

    def test_same_key_with_other_content(self):
        self.ok("propose_refund", "k1", order_number="ORD-10001", products=["Hades"])
        self.error("propose_refund", "k1", order_number="ORD-10003", products=["GAME-102"])

    def test_host_must_supply_key(self):
        with self.assertRaises(ValueError):
            self.shop.run("propose_refund", {"order_number": "ORD-10001", "products": ["Hades"]})


if __name__ == "__main__":
    unittest.main()
