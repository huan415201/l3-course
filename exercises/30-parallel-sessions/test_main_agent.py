"""Test phần chữ của agent chính trong bản nhiều agent. Model giả, không gọi API. Chạy: py -B -X utf8 test_main_agent.py"""
import json
import re
import unittest

from main_agent import REFUND as NEW_REFUND, SYSTEM, main_guards, rename  # thêm đường dẫn tới các bài trước, nên đứng đầu
from planning import Plan
from reader import Team
from resume import handle_saved
from secure_shop import DEFINITIONS
from agent import SYSTEM as OLD_SYSTEM
from test_agent import DONE, FakeModel
from test_resume import EMAIL, REFUND, Base, ask, no_plan, step

OLD = re.compile(r"\b(get_order|check_stock|check_sale)\b")


class Recorder(FakeModel):
    """Ghi lại mọi thứ được gửi cho model: các message và danh sách tool."""
    sent: list = []

    def bind_tools(self, tools, **kwargs):
        return self.bind(tools_sent=[{"name": t.name, "description": t.description, "schema": t.args_schema if isinstance(t.args_schema, dict) else {}}
                                     for t in tools], **kwargs)

    def _generate(self, messages, tools_sent=(), **kwargs):
        self.sent.append(([m.text for m in messages], list(tools_sent)))
        return super()._generate(messages, **kwargs)


class MainAgent(Base):
    def run_with(self, *replies, planner=no_plan):
        self.model = Recorder(replies=list(replies), limits=[], calls=[], sent=[])
        return handle_saved(self.db, EMAIL, self.model, self.saves, trace_folder=self.folder / "traces", planner=planner,
                            guards=main_guards(self.model, Team(clock=lambda: self.now)))

    def assert_no_old_names(self):
        for messages, tools in self.model.sent:
            self.assertIsNone(OLD.search("\n".join(messages) + json.dumps(tools, ensure_ascii=False)))

    def test_new_texts_differ_only_in_the_tool_name(self):
        self.assertEqual(SYSTEM, rename(OLD_SYSTEM))
        old = next(t for t in DEFINITIONS if t["name"] == "propose_refund")
        self.assertEqual(NEW_REFUND, json.loads(rename(json.dumps(old, ensure_ascii=False))))

    def test_main_agent_sees_the_three_readers_and_no_old_tool(self):
        self.run_with(DONE)
        [(messages, tools)] = self.model.sent
        self.assertEqual(messages[0], SYSTEM)
        self.assertEqual({t["name"] for t in tools}, {"propose_refund", "look_up_order", "look_up_stock", "find_fix", "skip_step"})
        self.assert_no_old_names()

    def test_refund_error_points_to_the_new_tool(self):
        call = REFUND.tool_calls[0]
        self.run_with(ask(("propose_refund", {**call["args"], "pending_proposal_id": "P-999"})), DONE)
        self.assertIn("Hãy xem lại đơn bằng look_up_order", self.model.sent[-1][0][-1])
        self.assert_no_old_names()

    def test_reminder_about_unfinished_work_points_to_the_new_tool(self):
        plan = Plan(steps=[step("get_order", order="ORD-10003"), step("check_sale", products=["Doom Eternal"])])
        skip = ask(*[("skip_step", {"step_id": n, "reason": "thử"}) for n in (1, 2)])
        self.run_with(DONE, skip, DONE, planner=lambda *_: (plan, {}))
        reminder = next(text for text in self.model.sent[1][0] if "còn việc chưa có kết quả" in text)
        self.assertIn("(cần look_up_order)", reminder)
        self.assertIn("(cần look_up_stock)", reminder)
        self.assert_no_old_names()

    def test_customer_words_are_not_changed(self):
        self.sql("UPDATE emails SET body = 'get_order là gì?' WHERE id = ?", (EMAIL,))
        self.run_with(DONE)
        self.assertIn("get_order là gì?", self.model.sent[0][0][1])


if __name__ == "__main__":
    unittest.main(argv=["test_main_agent.py", "-v", "MainAgent"])
