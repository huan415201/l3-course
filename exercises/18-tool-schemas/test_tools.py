"""Test các tool, không gọi model. Cách chạy: py -B -X utf8 test_tools.py"""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor

from tools import DEFINITIONS, Shop

EMAIL = "Chào shop,\ntôi muốn trả cả đơn này. Cảm ơn! Hoàn tiền đơn ORD-10001. TRA HET giup minh. Shop hết hàng à? Trả hades nhé. Trả thêm Zelda nữa. Mã là game-101."
QUOTE = "Tôi muốn trả cả đơn này"


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.shop = Shop()

    def ok(self, name, key=None, **arguments):
        result = self.shop.run(name, arguments, key, EMAIL)
        self.assertFalse(result["is_error"], result["content"])
        return json.loads(result["content"])

    def error(self, name, key=None, **arguments):
        result = self.shop.run(name, arguments, key, EMAIL)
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
        self.error("propose_refund", "k1", order_number="ORD-10001", products="Hades", pending_proposal_id=None, customer_quote=QUOTE)
        self.error("propose_refund", "k1", order_number="ORD-10001", products=[1], pending_proposal_id=None, customer_quote=QUOTE)

    def test_extra_field(self):
        self.assertIn("amount_usd", self.error("propose_refund", "k1", order_number="ORD-10001", products=["Hades"], pending_proposal_id=None, customer_quote=QUOTE, amount_usd=500))
        self.assertEqual(self.shop.proposals, {})

    def test_model_cannot_supply_key(self):
        result = self.shop.run("propose_refund", {"order_number": "ORD-10001", "products": ["Hades"], "pending_proposal_id": None, "customer_quote": QUOTE, "key": "k2"}, "k1")
        self.assertIn("field key không có trong schema", result["content"])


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

    def test_order_says_when_it_cannot_be_refunded(self):
        fresh, refunded = (self.ok("get_order", order_number=n) for n in ("ORD-10001", "ORD-10002"))
        self.assertNotIn("refund_note", fresh)  # không gợi ý "hoàn được", vì model dễ hiểu thành nên hoàn
        self.assertIn("không hoàn thêm", refunded["refund_note"])

    def test_missing_or_malformed_order(self):
        self.assertIn("Không có đơn", self.error("get_order", order_number="ORD-99999"))
        self.assertIn("sai định dạng", self.error("get_order", order_number="10001"))


class ProposeTest(ToolTest):
    def propose(self, order, products, pending=None, key="k1", fails=False, quote=QUOTE):
        run = self.error if fails else self.ok
        return run("propose_refund", key, order_number=order, products=products, pending_proposal_id=pending, customer_quote=quote)


class Refunds(ProposeTest):
    def test_code_computes_amount(self):
        data = self.propose("ORD-10001", ["Hades"])
        self.assertEqual((data["action"], data["amount_usd"], data["status"]), ("created", 25, "waiting_for_staff"))

    def test_uses_price_paid_not_current_price(self):
        self.assertEqual(self.propose("ORD-10003", ["GAME-103"])["amount_usd"], 59.99)

    def test_same_game_twice_counts_once(self):
        self.assertEqual(self.propose("ORD-10001", ["Hades", "GAME-101"])["amount_usd"], 25)

    def test_rejections_create_nothing(self):
        for order, products, part in (("ORD-10001", None, "chưa nói rõ"), ("ORD-10001", [], "chưa nói rõ"),
                                      ("ORD-10001", ["Elden Ring"], "không có game"), ("ORD-10003", ["Zelda"], "nhiều game"),
                                      ("ORD-10002", ["Stardew Valley"], "đã được hoàn")):
            message = self.propose(order, products, fails=True)
            self.assertIn("Chưa tạo đề xuất", message)
            self.assertIn(part, message)
        self.assertEqual(self.shop.proposals, {})

    def test_order_refunded_before_is_refused_without_staff(self):
        result = self.shop.run("propose_refund", {"order_number": "ORD-10002", "products": ["Stardew Valley"], "pending_proposal_id": None,
                                                    "customer_quote": QUOTE}, "k1")
        self.assertEqual((result["is_error"], result["needs_staff"]), (True, False))

    def test_quote_must_be_in_the_email(self):
        for quote in (None, "", "  ", "Tôi muốn trả Hades"):
            self.assertIn("customer_quote", self.propose("ORD-10001", ["Hades"], fails=True, quote=quote))
        self.assertEqual(self.shop.proposals, {})

    def test_quote_ignores_line_breaks_and_case(self):
        self.propose("ORD-10001", ["Hades"], quote="chào shop, tôi muốn  trả cả đơn này.")

    def test_staff_sees_quote_but_result_does_not_repeat_it(self):
        result = self.propose("ORD-10001", ["Hades"])
        self.assertFalse({"customer_quotes", "warnings"} & set(result))
        self.assertEqual(self.shop.proposals["ORD-10001"]["customer_quotes"], [QUOTE])

    def test_quote_without_any_game_is_refused(self):
        for quote in ("Hoàn tiền đơn ORD-10001.", "Shop hết hàng à?"):
            self.assertIn("hỏi khách", self.propose("ORD-10001", ["Hades", "Zelda"], fails=True, quote=quote))
        self.assertEqual(self.shop.proposals, {})

    def test_whole_order_without_accents_is_accepted(self):
        self.assertEqual(self.propose("ORD-10001", ["Hades", "Zelda"], quote="TRA HET giup minh")["amount_usd"], 60)

    def test_warning_when_quote_does_not_name_the_game(self):
        self.propose("ORD-10001", ["Hades", "Zelda"], quote="Trả hades nhé.")
        warnings = self.shop.proposals["ORD-10001"]["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn("Zelda", warnings[0])

    def test_no_warning_when_quote_has_the_code(self):
        self.propose("ORD-10001", ["Hades"], quote="Mã là game-101")
        self.assertEqual(self.shop.proposals["ORD-10001"]["warnings"], [])

    def test_warning_looks_at_every_quote_of_the_proposal(self):
        self.propose("ORD-10001", ["Hades"], quote="Trả hades nhé")
        self.propose("ORD-10001", ["Hades", "Zelda"], "P-001", key="k2", quote="Trả thêm Zelda nữa")
        self.assertEqual(self.shop.proposals["ORD-10001"]["warnings"], [])

    def test_same_key_returns_first_result(self):
        self.assertEqual(self.propose("ORD-10001", ["Hades"]), self.propose("ORD-10001", ["Hades"]))

    def test_same_key_at_the_same_time(self):
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: self.propose("ORD-10001", ["Hades"]), range(40)))
        self.assertEqual({(r["action"], r["proposal_id"]) for r in results}, {("created", "P-001")})

    def test_same_key_with_other_content(self):
        self.propose("ORD-10001", ["Hades"])
        self.propose("ORD-10003", ["GAME-102"], fails=True)

    def test_host_must_supply_key(self):
        with self.assertRaises(ValueError):
            self.shop.run("propose_refund", {"order_number": "ORD-10001", "products": ["Hades"], "pending_proposal_id": None, "customer_quote": QUOTE})


class PendingProposals(ProposeTest):
    """Email thứ hai cho một đơn đã có đề xuất P-001 gồm Hades."""

    def setUp(self):
        super().setUp()
        self.propose("ORD-10001", ["Hades"], key="email-1")

    def pending(self):
        return self.ok("get_order", order_number="ORD-10001")["pending_proposal"]

    def test_get_order_shows_pending_proposal(self):
        self.assertEqual(self.pending(), {"proposal_id": "P-001", "status": "waiting_for_staff", "products": ["Hades"], "amount_usd": 25})
        self.assertIsNone(self.ok("get_order", order_number="ORD-10003")["pending_proposal"])

    def test_same_request_changes_nothing(self):
        data = self.propose("ORD-10001", ["Hades"], key="email-2")
        self.assertEqual((data["action"], data["proposal_id"]), ("unchanged", "P-001"))

    def test_add_a_game(self):
        data = self.propose("ORD-10001", ["Hades", "Zelda"], "P-001", key="email-2")
        self.assertEqual((data["action"], data["proposal_id"], data["amount_usd"]), ("updated", "P-001", 60))

    def test_replace_a_game(self):
        data = self.propose("ORD-10001", ["Zelda"], "P-001", key="email-2")
        self.assertEqual((data["products"], data["amount_usd"]), (["Zelda: Breath of the Wild"], 35))

    def test_model_forgot_to_look(self):
        message = self.propose("ORD-10001", ["Zelda"], None, key="email-2", fails=True)
        self.assertIn("Chưa thay đổi gì", message)
        self.assertIn("Hades", message)
        self.assertEqual(self.pending()["products"], ["Hades"])

    def test_model_invents_proposal_id(self):
        self.propose("ORD-10001", ["Zelda"], "P-009", key="email-2", fails=True)
        self.assertEqual(self.pending()["products"], ["Hades"])
        self.propose("ORD-10003", ["GAME-102"], "P-001", key="email-3", fails=True)

    def test_no_change_once_staff_is_reviewing(self):
        self.shop.start_review("ORD-10001")
        self.assertIn("Nhân viên đang xem", self.propose("ORD-10001", ["Zelda"], "P-001", key="email-2", fails=True))
        self.assertEqual(self.pending()["products"], ["Hades"])


if __name__ == "__main__":
    unittest.main()
