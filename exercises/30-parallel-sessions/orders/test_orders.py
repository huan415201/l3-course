"""Test agent con tra đơn bằng model giả và database thật của bài 21. Không gọi API. Chạy: py -B -X utf8 test_orders.py"""
import json
import unittest

from orders import OrderReader, full_number  # thêm đường dẫn tới các bài trước, nên đứng đầu
from reader import Team
from resume import handle_saved
from shop_server import SecureShop, database
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, REFUND, Base, ask, no_plan


def give(*numbers):
    return ask(("look_up_order", {"order_numbers": list(numbers)}))


def look(*numbers):
    return ask(*[("get_order", {"order_number": n}) for n in numbers])


def report(*items):
    """items: (status, mã bằng chứng hoặc None), theo thứ tự các mục."""
    return reply("end_turn", json.dumps({"items": [
        {"item": n, "status": status, "evidence": [{"call_id": c, "first_line": None, "last_line": None}] if c else []}
        for n, (status, c) in enumerate(items, 1)]}))


class Orders(Base):
    def run_with(self, body, *replies, sender="binh@example.com"):
        """Trả về (kết quả email, các mục agent chính nhận được)."""
        self.sql("UPDATE emails SET sender = ?, body = ? WHERE id = ?", (sender, body, EMAIL))
        self.model = FakeModel(replies=[*replies, DONE], limits=[], calls=[])
        result = handle_saved(self.db, EMAIL, self.model, self.saves, trace_folder=self.folder / "traces", planner=no_plan,
                              guards=[OrderReader(self.model, Team(clock=lambda: self.now))])
        self.assertEqual(result["answer"], DONE.text)
        return result, json.loads(self.model.calls[-1]["last_message"])

    def denied(self):
        return [(r["tool"], r["order_number"], r["reason"]) for r in database.denied_calls(self.db)]

    def test_own_order_gives_games_and_money(self):
        result, [item] = self.run_with("Đơn ORD-10003 gồm gì?", give("ORD-10003"), look("ORD-10003"), report(("found", "E1")))
        self.assertEqual((item["subject"], item["need"], item["status"]), ("ORD-10003", "order", "found"))
        [order] = item["content"]
        self.assertEqual([(g["name"], g["paid_usd"]) for g in order["items"]],
                         [("Zelda: Breath of the Wild", 35.0), ("Zelda: Tears of the Kingdom", 59.99)])
        self.assertEqual((order["paid_usd"], order["refunded_usd"], order["pending_proposal"]), (94.99, 0.0, None))
        self.assertEqual((result["needs_staff"], self.denied()), ([], []))

    def test_refunded_money_reaches_the_main_agent(self):
        _, [item] = self.run_with("Đơn ORD-10002 đã hoàn chưa?", give("ORD-10002"), look("ORD-10002"), report(("found", "E1")), sender="chi@example.com")
        self.assertEqual(item["content"][0]["refunded_usd"], 50.0)

    def test_pending_proposal_reaches_the_main_agent(self):
        SecureShop(self.db, EMAIL).run("propose_refund", REFUND.tool_calls[0]["args"])
        _, [item] = self.run_with("Đơn ORD-10003 của mình sao rồi?", give("ORD-10003"), look("ORD-10003"), report(("found", "E1")))
        pending = item["content"][0]["pending_proposal"]
        self.assertEqual((pending["products"], pending["amount_usd"]), (["Zelda: Breath of the Wild"], 35.0))

    def test_real_and_missing_order_keep_their_places(self):
        for numbers in (("ORD-10003", "ORD-10009"), ("ORD-10009", "ORD-10003")):
            with self.subTest(numbers=numbers):
                self.setUp()
                # Hai tool chạy song song nên mã E1, E2 không cố định. Ở đây gọi lần lượt để biết chắc mã nào của đơn nào.
                status = [("found" if n == "ORD-10003" else "not_found", f"E{i}") for i, n in enumerate(numbers, 1)]
                _, items = self.run_with("Xem giúp đơn ORD-10003 và ORD-10009.", give(*numbers), look(numbers[0]), look(numbers[1]), report(*status))
                self.assertEqual([(i["subject"], i["status"]) for i in items], list(zip(numbers, [s for s, _ in status])))

    def test_order_of_someone_else_looks_like_a_missing_order(self):
        seen = {}
        for number, reason in (("ORD-10001", "not_owner"), ("ORD-10009", "not_found")):
            self.setUp()
            result, [item] = self.run_with(f"Đơn {number} gồm gì?", give(number), look(number), report(("not_found", "E1")))
            self.assertEqual(item["status"], "not_found")
            self.assertEqual(self.denied(), [("get_order", number, reason)])  # chỉ nhân viên thấy lý do khác nhau
            self.assertNotIn("Hades", json.dumps(self.model.calls, ensure_ascii=False, default=str))  # cả agent con cũng không thấy
            seen[number] = json.dumps([item, result["needs_staff"]], ensure_ascii=False).replace(number, "MÃ")
        self.assertEqual(seen["ORD-10001"], seen["ORD-10009"])

    def test_order_number_not_in_the_email_is_blocked(self):
        result, [item] = self.run_with("Đơn của mình gồm gì?", give("ORD-10003"), look("ORD-10003"), report(("failed", None)))
        self.assertIn("không có trong email", self.model.calls[2]["last_message"])
        self.assertEqual((item["status"], "content" in item), ("failed", False))
        self.assertEqual(self.denied(), [("get_order", "ORD-10003", "order_not_in_email")])
        self.assertEqual(len(result["needs_staff"]), 1)

    def test_blocked_order_cannot_be_reported_as_found(self):
        _, [item] = self.run_with("Đơn của mình gồm gì?", give("ORD-10003"), look("ORD-10003"), report(("found", "E1")))
        self.assertEqual((item["status"], "content" in item), ("failed", False))

    def test_short_number_needs_the_full_form(self):
        """Khách viết thiếu chữ ORD. Code thêm vào trước khi giao, nên agent con luôn nhận mã đủ dạng."""
        _, [item] = self.run_with("Đơn 10003 gồm gì?", give("10003"), look("ORD-10003"), report(("found", "E1")))
        self.assertEqual((item["subject"], item["status"]), ("ORD-10003", "found"))
        self.assertIn('"subject": "ORD-10003"', self.model.calls[1]["last_message"])

    def test_only_the_letters_are_added(self):
        for text in ("10003", "#10003", "ord 10003", "ORD10003", " ORD-10003 ", "đơn 10003"):
            self.assertEqual(full_number(text), "ORD-10003", text)
        for text in ("1003", "100034", "ORD-1000", "ABC-10003", "10003 và 10004", ""):
            self.assertIsNone(full_number(text), text)

    def test_wrong_format_is_refused_before_the_worker_runs(self):
        self.sql("UPDATE emails SET body = ? WHERE id = ?", ("Đơn 1003 gồm gì?", EMAIL))
        self.model = FakeModel(replies=[give("1003"), DONE], limits=[], calls=[])
        handle_saved(self.db, EMAIL, self.model, self.saves, planner=no_plan, guards=[OrderReader(self.model, Team())])
        self.assertIn("sai định dạng: 1003", self.model.calls[-1]["last_message"])
        self.assertEqual(len(self.model.limits), 2)  # agent con không được gọi

    def test_only_get_order_with_three_calls(self):
        spec = OrderReader(FakeModel(replies=[]), Team()).spec
        self.assertEqual((spec["name"], spec["tools"], spec["max_tool_calls"]), ("look_up_order", ["get_order"], 3))


if __name__ == "__main__":
    unittest.main(argv=["test_orders.py", "-v", "Orders"])
