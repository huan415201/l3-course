"""Test compaction bằng model giả và MCP server thật. Không gọi API."""
import json
import unittest

import compaction
from compaction import Compact, estimate, numbers
import resume
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from planning import Plan
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, LOOK, REFUND, Base, PowerCut, step

PLAN = Plan(steps=[step("check_sale", products=["Doom Eternal"], task="Xem Doom"), step("get_order", "ORD-10003", task="Xem đơn"),
                   step("propose_refund", "ORD-10003", ["Zelda: Breath of the Wild"], task="Đề xuất trả Zelda")])
WHY = reply("end_turn", "Doom đang giảm giá nên điều kiện của khách đã đúng.")


def used(message, tokens_in, tokens_out=100):
    return message.model_copy(update={"usage_metadata": {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": tokens_in + tokens_out}})


class SeeMessages(FakeModel):
    seen: list = []

    def _generate(self, messages, **kwargs):
        self.seen.append(messages)
        return super()._generate(messages, **kwargs)


class Compaction(Base):
    def run_compact(self, *replies, cut_at=None):
        def before_reply(n):
            if n == cut_at:
                raise PowerCut
        model = SeeMessages(replies=list(replies), limits=[], calls=[], seen=[], before_reply=before_reply)
        folder = self.folder / f"traces-{len(list(self.folder.glob('traces-*')))}"
        try:
            result = resume.handle_saved(self.db, EMAIL, model, self.saves, trace_folder=folder, planner=lambda *_: (PLAN, {}), guards=[Compact()])
        except* PowerCut:
            result = None
        [path] = folder.glob("*.jsonl")
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return result, model, [e for e in events if e["type"] == "context"]

    def test_short_context_is_left_alone(self):
        _, model, events = self.run_compact(used(LOOK, 5000), REFUND, DONE)
        self.assertEqual((events, len(model.seen)), ([], 3))

    def test_summary_replaces_old_turns_and_copies_the_facts(self):
        result, model, [event] = self.run_compact(used(LOOK, 9000), WHY, used(REFUND, 5000), DONE)
        sent = model.seen[2]  # lần gọi ngay sau khi tóm tắt
        self.assertFalse(any(isinstance(m, ToolMessage) for m in sent))
        self.assertIn("ORD-10003", sent[1].text)  # email gốc vẫn còn nguyên
        for fact in ("20.0", "59.99", "[done] Xem Doom", "[pending] Đề xuất trả Zelda", WHY.text):
            self.assertIn(fact, sent[-1].text)
        self.assertEqual((event["reasons"], result["answer"]), ("ok", DONE.text))
        self.assertIn("P-001", model.seen[3][-1].text)  # việc làm sau khi tóm tắt vẫn được thấy

    def test_reasons_with_an_unknown_number_are_dropped(self):
        _, model, [event] = self.run_compact(used(LOOK, 9000), reply("end_turn", "Hoàn cho khách 77 USD."), used(REFUND, 5000), DONE)
        self.assertEqual(event["reasons"], "new_number")
        self.assertNotIn("77", model.seen[2][-1].text)

    def test_saved_state_keeps_every_message(self):
        self.run_compact(used(LOOK, 9000), WHY, used(REFUND, 5000), DONE)
        with SqliteSaver.from_conn_string(str(self.saves)) as saver:
            saved = resume.saved_messages(saver, EMAIL)
        self.assertEqual(sum(isinstance(m, ToolMessage) for m in saved), 3)

    def test_restart_uses_the_saved_summary(self):
        self.assertIsNone(self.run_compact(used(LOOK, 9000), WHY, used(REFUND, 5000), DONE, cut_at=4)[0])
        result, model, events = self.run_compact(DONE)
        self.assertEqual((events, result["answer"]), ([], DONE.text))  # không tóm tắt lại
        self.assertTrue(any(WHY.text in m.text for m in model.seen[0]))

    def test_estimate_and_numbers(self):
        self.assertEqual(estimate([HumanMessage("x" * 9000), used(LOOK, 4257, 504), ToolMessage("a" * 140, tool_call_id="1")]), 4861)
        self.assertEqual(numbers("59,99 USD và 59.99"), {"59.99"})


if __name__ == "__main__":
    unittest.main(argv=["test_compaction.py", "Compaction"])
