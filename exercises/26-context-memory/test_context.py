"""Test phần dọn context bằng model giả và MCP server thật. Không gọi API."""
import json

import context
from context import KEEP, PLACEHOLDER, ClearOldResults, estimate
import resume
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from test_agent import DONE, FakeModel
from test_resume import EMAIL, REFUND, Base, ask, no_plan, step
from planning import Plan
import unittest

LOOK = ask(("check_sale", {"product": "Doom Eternal"}), ("check_stock", {"product": "Doom Eternal"}),
           ("check_sale", {"product": "Hades"}), ("get_order", {"order_number": "ORD-10003"}))


def used(message, tokens_in, tokens_out):
    return message.model_copy(update={"usage_metadata": {"input_tokens": tokens_in, "output_tokens": tokens_out,
                                                         "total_tokens": tokens_in + tokens_out}})


class SeeMessages(FakeModel):
    """Model giả, ghi lại nội dung các kết quả tool mà nó được đọc."""
    seen: list = []

    def _generate(self, messages, **kwargs):
        self.seen.append({m.name: m.text for m in messages if isinstance(m, ToolMessage)})
        return super()._generate(messages, **kwargs)


class ClearContext(Base):
    def run_clear(self, *replies, planner=no_plan, **options):
        model = SeeMessages(replies=list(replies), limits=[], calls=[], seen=[])
        result = resume.handle_saved(self.db, EMAIL, model, self.saves, trace_folder=self.folder / "traces", planner=planner,
                                     guards=[ClearOldResults(**options)])
        [path] = (self.folder / "traces").glob("*.jsonl")
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return result, model, [e for e in events if e["type"] == "context"]

    def test_short_context_is_left_alone(self):
        _, model, events = self.run_clear(used(LOOK, 4000, 500), DONE)
        self.assertEqual(events, [])
        self.assertNotIn(PLACEHOLDER, model.seen[-1].values())

    def test_long_context_loses_only_old_results(self):
        _, model, [event] = self.run_clear(used(LOOK, 5700, 200), DONE)
        self.assertEqual(event["cleared"], 4 - KEEP)
        self.assertLess(event["tokens_after"], event["tokens_before"])
        self.assertIn("ORD-10003", model.seen[-1]["get_order"])  # kết quả gần nhất còn nguyên

    def test_refund_result_is_never_cleared(self):
        _, model, events = self.run_clear(used(REFUND, 5900, 200), used(LOOK, 6200, 200), DONE, keep=0)
        self.assertIn("P-001", model.seen[-1]["propose_refund"])
        self.assertEqual(model.seen[-1]["get_order"], PLACEHOLDER)

    def test_saved_state_and_plan_check_keep_the_full_results(self):
        plan = Plan(steps=[step("get_order", "ORD-10003"), step("check_sale", products=["Doom Eternal"])])
        result, model, _ = self.run_clear(used(LOOK, 6500, 200), DONE, planner=lambda *_: (plan, {}), keep=0)
        self.assertEqual(model.seen[-1]["get_order"], PLACEHOLDER)
        self.assertEqual(result["answer"], DONE.text)  # cửa kiểm tra vẫn thấy việc đã xong
        with SqliteSaver.from_conn_string(str(self.saves)) as saver:
            saved = [m.text for m in resume.saved_messages(saver, EMAIL) if isinstance(m, ToolMessage)]
        self.assertEqual(len(saved), 4)
        self.assertNotIn(PLACEHOLDER, saved)

    def test_estimate_starts_from_the_real_number(self):
        messages = [HumanMessage("x" * 9000), used(LOOK, 4257, 504), ToolMessage("a" * 140, tool_call_id="1")]
        self.assertEqual(estimate(messages), 4257 + 504 + 100)
        self.assertEqual(estimate(messages[:1]), 0)


if __name__ == "__main__":
    unittest.main(argv=["test_context.py", "ClearContext"])
