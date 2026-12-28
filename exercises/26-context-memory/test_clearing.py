"""Test phần dọn context bằng model giả và MCP server thật. Không gọi API, nên việc xóa thật của API chỉ được thử ở measure_clearing.py."""
import json
import unittest

from clearing import BETA, KEEP, TRIGGER, ClearOldResults
import resume
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, Base, ask, no_plan

SALE, STOCK = ("check_sale", {"product": "Doom Eternal"}), ("check_stock", {"product": "Doom Eternal"})
ORDER, HADES = ("get_order", {"order_number": "ORD-10003"}), ("check_stock", {"product": "Hades"})


def cleared(uses, tokens):
    return reply("end_turn", DONE.text, context_management={"applied_edits": [
        {"type": "clear_tool_uses_20250919", "cleared_tool_uses": uses, "cleared_input_tokens": tokens}]})


class ClearContext(Base):
    def run_clear(self, *replies):
        model = FakeModel(replies=list(replies), limits=[], calls=[])
        result = resume.handle_saved(self.db, EMAIL, model, self.saves, trace_folder=self.folder / "traces", planner=no_plan,
                                     guards=[ClearOldResults()])
        [path] = (self.folder / "traces").glob("*.jsonl")
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return result, [c["context_management"]["edits"][0] for c in model.calls], model, [e for e in events if e["type"] == "context"]

    def test_every_call_carries_the_rules(self):
        _, rules, model, _ = self.run_clear(ask(SALE), DONE)
        self.assertEqual([r["trigger"]["value"] for r in rules], [TRIGGER, TRIGGER])
        self.assertEqual(rules[0]["exclude_tools"], ["propose_refund"])
        self.assertTrue(all(BETA in c["betas"] for c in model.calls))

    def test_results_the_model_has_not_read_are_kept(self):
        _, rules, _, _ = self.run_clear(ask(SALE, STOCK, ORDER, HADES), DONE)
        self.assertEqual([r["keep"]["value"] for r in rules], [KEEP, 4])

    def test_only_a_real_clearing_goes_to_the_trace(self):
        self.assertEqual(self.run_clear(ask(SALE), DONE)[3], [])

    def test_trace_records_what_the_api_cleared(self):
        result, _, _, [event] = self.run_clear(ask(SALE), cleared(4, 192))
        self.assertEqual((event["cleared"], event["tokens_cleared"], result["answer"]), (4, 192, DONE.text))


if __name__ == "__main__":
    unittest.main(argv=["test_clearing.py", "ClearContext"])
