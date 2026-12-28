"""Test lập lại plan và che số thẻ bằng model giả và MCP server thật. Không gọi API."""
import unittest

from progress import hide_cards  # thêm đường dẫn tới các bài trước, nên đứng đầu
from replan import allowed
import resume
from planning import Plan
from test_agent import DONE, FakeModel
from test_resume import EMAIL, Base, ask, step

STOCK = ask(("check_stock", {"product": "Doom Eternal"}))
UNKNOWN = Plan(steps=[step("check_stock", products=[], task="Xem game khách thích còn không")])
FOUND = {"task": "Xem Doom Eternal còn không", "old_task": "Xem game khách thích còn không",
         "done_when": {"tool": "check_stock", "order_number": None, "products": ["Doom Eternal"]}}


class Replan(Base):
    def run_replan(self, *replies, plan=UNKNOWN, new=None):
        self.asked = 0

        def replanner(model, email, missing, messages, timeout):
            self.asked += 1
            return {missing[0]["id"]: new} if new else {}, {}
        model = FakeModel(replies=list(replies), limits=[], calls=[])
        result = resume.handle_saved(self.db, EMAIL, model, self.saves, planner=lambda *_: (plan, {}), replanner=replanner,
                                     trace_folder=self.folder / "traces")
        return result, len(model.limits)

    def test_work_already_done_counts_after_the_plan_is_rewritten(self):
        result, calls = self.run_replan(STOCK, DONE, new=FOUND)
        self.assertEqual((result["answer"], calls, self.asked), (DONE.text, 2, 1))  # không phải viết lại thư
        self.assertTrue(any("Plan đã đổi việc 1" in note for note in result["needs_staff"]))

    def test_remaining_work_is_requested_once(self):
        result, calls = self.run_replan(DONE, STOCK, DONE, new=FOUND)
        self.assertEqual((result["answer"], calls), (DONE.text, 3))

    def test_only_one_replan(self):
        result, calls = self.run_replan(DONE, DONE, new=FOUND)
        self.assertEqual((result["answer"], calls, self.asked), (None, 2, 1))
        self.assertTrue(any("chưa xong" in note for note in result["needs_staff"]))

    def test_forgotten_step_is_asked_for_before_replanning(self):
        plan = Plan(steps=[step("check_stock", products=["Doom Eternal"])])
        result, _ = self.run_replan(DONE, STOCK, DONE, plan=plan)
        self.assertEqual((result["answer"], self.asked), (DONE.text, 0))

    def test_unsafe_changes_are_ignored(self):
        def s(id, tool, *products):
            return {"id": id, "task": "việc", "done_when": {"tool": tool, "order_number": None, "products": list(products)}}
        old = [s(1, "check_stock"), s(2, "propose_refund", "Hades"), s(3, "check_sale")]
        proposed = [s(1, "none"), s(2, "propose_refund", "Doom Eternal"), s(3, "check_sale", "Elden Ring"), s(9, "check_stock", "Hades")]
        self.assertEqual(allowed(old, proposed, "Hades và Doom Eternal"), {})
        self.assertEqual(list(allowed(old, [s(3, "check_sale", "Hades")], "Hades")), [3])

    def test_card_numbers_are_hidden_but_order_numbers_stay(self):
        self.assertEqual(hide_cards("thẻ 4111 1111 1111 1111, đơn ORD-10003, ngày 2026-12-28"), "thẻ [đã che số], đơn ORD-10003, ngày 2026-12-28")


if __name__ == "__main__":
    unittest.main(argv=["test_replan.py", "Replan"])
