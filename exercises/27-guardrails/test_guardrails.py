"""Test hook bị lỗi bằng model giả và MCP server thật. Không gọi API."""
import json
import unittest

from langchain.agents.middleware import AgentMiddleware

from guardrails import handle_guarded  # thêm đường dẫn tới các bài trước, nên đứng đầu
from agent import NeedsStaff
from test_agent import DONE, FakeModel
from test_resume import EMAIL, LOOK, REFUND, Base, no_plan


class Broken(AgentMiddleware):
    """Hook hỏng ở một tool, trước hoặc sau khi tool chạy."""

    def __init__(self, tool, when="before", error=RuntimeError("binh@example.com")):
        super().__init__()
        self.tool, self.when, self.error = tool, when, error

    def wrap_tool_call(self, request, handler):
        broken = request.tool_call["name"] == self.tool
        if broken and self.when == "before":
            raise self.error
        result = handler(request)
        if broken:
            raise self.error
        return result

    def staff_notes(self, state):
        return []


class HookFails(Base):
    def run_broken(self, hook, *replies):
        model = FakeModel(replies=list(replies), limits=[], calls=[])
        result = handle_guarded(self.db, EMAIL, model, self.saves, self.folder / "progress", guards=[hook], planner=no_plan,
                                trace_folder=self.folder / "traces")
        [path] = (self.folder / "traces").glob("*.jsonl")
        return result, len(model.limits), path.read_text(encoding="utf-8")

    def proposals(self):
        return self.sql("SELECT count(*) FROM proposals")[0][0]

    def test_broken_hook_before_the_tool_stops_it_and_tells_staff(self):
        result, calls, trace = self.run_broken(Broken("propose_refund"), LOOK, REFUND, DONE)
        self.assertEqual((result["answer"], calls, self.proposals()), (None, 2, 0))  # tool chưa chạy, model không được gọi tiếp
        self.assertTrue(any("hệ thống lỗi" in note for note in result["needs_staff"]))
        self.assertIn("staff_note", result)
        self.assertEqual(json.loads(trace.splitlines()[-1])["result"], "needs_staff")  # trước đây là crash
        self.assertNotIn("binh@", trace)

    def test_broken_hook_after_the_tool_warns_staff_to_check(self):
        result, calls, _ = self.run_broken(Broken("propose_refund", "after"), LOOK, REFUND, DONE)
        self.assertEqual((result["answer"], calls, self.proposals()), (None, 2, 1))  # tool đã chạy rồi, không ngăn được nữa
        self.assertTrue(any("đề xuất nào đang chờ" in note for note in result["needs_staff"]))

    def test_normal_stop_reason_is_kept(self):
        result, _, _ = self.run_broken(Broken("get_order", error=NeedsStaff("hết giờ")), LOOK)
        self.assertEqual(result["needs_staff"], ["hết giờ"])

    def test_working_hooks_change_nothing(self):
        result, _, _ = self.run_broken(Broken("không tool nào"), LOOK, REFUND, DONE)
        self.assertEqual((result["answer"], self.proposals()), (DONE.text, 1))


if __name__ == "__main__":
    unittest.main(argv=["test_guardrails.py", "-v", "HookFails"])
