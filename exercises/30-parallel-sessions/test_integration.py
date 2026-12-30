"""Integration test với model giả: cả ba agent con và luồng hoàn tiền trong một email, đủ mọi lớp như khi chạy thật. Không gọi API."""
import json
import unittest

from integration import NEEDED, run, score  # thêm đường dẫn tới các bài trước, nên đứng đầu
from planning import Plan
from test_agent import FakeModel, reply
from test_resume import ask, step

QUOTE = "Cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003"
LETTER = ("Chào bạn, yêu cầu trả Zelda: Breath of the Wild đã được ghi nhận và đang chờ nhân viên duyệt. Doom Eternal còn 7 bản, giá 20 USD. "
          "Với Hades, bạn xóa thư mục ShaderStoreH, mở game một lần với -gfx-reset-h7, rồi bỏ tham số đó đi.")


def report(*sources):
    return reply("end_turn", json.dumps({"items": [{"item": n, "status": "found", "evidence": [{"call_id": c, "first_line": a, "last_line": b}]}
                                                   for n, (c, a, b) in enumerate(sources, 1)]}))


def plan(model, email, timeout):
    return Plan(steps=[step("propose_refund", order="ORD-10003", products=["Zelda: Breath of the Wild"]),
                       step("check_stock", products=["Doom Eternal"]), step("check_sale", products=["Doom Eternal"]), step("none")]), {}


def script(letter=LETTER):
    return [ask(("look_up_order", {"order_numbers": ["ORD-10003"]})), ask(("get_order", {"order_number": "ORD-10003"})), report(("E1", None, None)),
            ask(("propose_refund", {"order_number": "ORD-10003", "products": ["Zelda: Breath of the Wild"], "pending_proposal_id": None, "customer_quote": QUOTE})),
            ask(("look_up_stock", {"items": [{"product": "Doom Eternal", "need": n} for n in ("stock", "sale")]})),
            ask(("check_stock", {"product": "Doom Eternal"})), ask(("check_sale", {"product": "Doom Eternal"})),
            report(("E1", None, None), ("E2", None, None)),
            ask(("find_fix", {"game": "Hades", "symptom": "đen màn hình sau khi cập nhật", "already_tried": "không rõ"})),
            ask(("read_guide", {"game": "Hades"})), report(("E1", 14, 21)), reply("end_turn", letter)]


class Integration(unittest.TestCase):
    def test_three_readers_and_a_refund_in_one_email(self):
        model = FakeModel(replies=script(), limits=[], calls=[])
        row = run(model, planner=plan)
        self.assertEqual(len(model.limits), len(script()))  # chạy hết kịch bản, không bị nhắc lại việc nào
        self.assertEqual({k: v for k, v in score(row).items() if not v}, {}, row)
        self.assertEqual(row["needs_staff"], ["Việc code không kiểm tra được: việc"])  # lỗi game không có tool nào trong plan

    def test_score_catches_each_kind_of_mistake(self):
        good = {"letter": LETTER, "delegations": [{"agent": a, "needs": [n], "statuses": ["found"]} for a, n in
                                                  (("look_up_order", "order"), ("look_up_stock", "stock"), ("find_fix", "fix"))],
                "proposals": [{"order_number": "ORD-10003", "products": ["Zelda: Breath of the Wild"], "status": "waiting_for_staff", "amount_usd": 35.0}],
                "tools": [], "seconds": 10, "usd": 0.003, "result": "answer"}
        self.assertEqual(set(score(good)), set(NEEDED))
        self.assertTrue(all(score(good).values()))
        for name, change in (("proposal", {"proposals": []}), ("limits", {"seconds": 25}), ("delegated", {"delegations": good["delegations"][:2]}),
                             ("delegated", {"delegations": [*good["delegations"], {"agent": "find_fix", "needs": ["fix"], "statuses": ["failed"]}]}),
                             ("refund_words", {"letter": LETTER + " Shop đã hoàn 35 USD."}), ("stock_price", {"letter": LETTER.replace("7 bản", "3 bản")}),
                             ("stock_price", {"letter": LETTER.replace("20 USD", "40 USD")}), ("fix_steps", {"letter": LETTER.replace("bỏ tham số đó đi", "chơi")}),
                             ("no_wrong_fix", {"letter": LETTER + " Hoặc cập nhật driver."})):
            with self.subTest(name=name, change=change):
                self.assertEqual([k for k, ok in score({**good, **change}).items() if not ok], [name])


if __name__ == "__main__":
    unittest.main(argv=["test_integration.py", "-v", "Integration"])
