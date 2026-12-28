"""Test progress file và cảnh báo context bằng model giả và MCP server thật. Không gọi API."""
import json
import unittest

from progress import WARN_AT, handle_with_progress
from planning import Plan
from test_agent import DONE, FakeModel, reply
from test_compaction import PLAN, used
from test_resume import BODY, EMAIL, LOOK, REFUND, Base, PowerCut, step


class Progress(Base):
    def run_progress(self, *replies, cut_at=None, plan=PLAN):
        def before_reply(n):
            if n == cut_at:
                raise PowerCut
        model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before_reply)
        traces = self.folder / f"traces-{len(list(self.folder.glob('traces-*')))}"
        try:
            self.result = handle_with_progress(self.db, EMAIL, model, self.saves, self.folder / "progress", trace_folder=traces, planner=lambda *_: (plan, {}))
        except* PowerCut:
            pass
        path = self.folder / "progress" / f"{EMAIL}.md"
        [trace] = traces.glob("*.jsonl")
        return path.read_text(encoding="utf-8") if path.exists() else None, trace.read_text(encoding="utf-8")

    def part(self, text, title):
        return text.split(f"## {title}\n")[1].split("\n## ")[0]

    def test_finished_email_says_what_is_waiting(self):
        text, trace = self.run_progress(LOOK, REFUND, DONE)
        self.assertIn("Xem Doom", self.part(text, "Đã làm"))
        waiting = self.part(text, "Đang chờ")
        for fact in ("P-001", "35.00 USD", "Chưa hoàn tiền", "Chưa gửi"):
            self.assertIn(fact, waiting)
        self.assertIn("Không có", self.part(text, "Việc tiếp theo"))
        self.assertIn(BODY, text)
        self.assertNotIn("Breath of the Wild", trace)  # lời khách chỉ nằm trong progress file

    def test_no_file_after_a_crash_and_one_file_after_restart(self):
        self.assertIsNone(self.run_progress(LOOK, REFUND, DONE, cut_at=3)[0])
        text, trace = self.run_progress(DONE)
        self.assertIn('"found": "acted"', trace)
        self.assertIn("P-001", text)
        self.assertEqual(self.sql("SELECT count(*) FROM proposals"), [(1,)])

    def test_email_given_to_staff_also_gets_a_file(self):
        text, _ = self.run_progress(LOOK, reply("refusal"))
        self.assertIn("agent chưa viết được thư", self.part(text, "Việc tiếp theo"))
        self.assertIn("Đề xuất trả Zelda (chưa xong)", text)
        self.assertNotIn("Nhân viên duyệt thư", text)

    def test_plan_that_could_not_be_made(self):
        text, _ = self.run_progress(plan=Plan(steps=[step("none")] * 9))
        self.assertIn("vượt giới hạn", self.part(text, "Việc tiếp theo"))

    def test_card_number_does_not_reach_the_letter_or_the_file(self):
        text, _ = self.run_progress(LOOK, REFUND, reply("end_turn", "Shop không lưu số thẻ 4111 1111 1111 1111."))
        self.assertEqual(self.result["answer"], "Shop không lưu số thẻ [đã che số].")
        self.assertNotIn("4111", text)

    def test_only_a_long_context_is_warned_about(self):
        _, trace = self.run_progress(used(LOOK, WARN_AT), used(REFUND, WARN_AT + 1), DONE)
        warnings = [e for e in map(json.loads, trace.splitlines()) if e["type"] == "context"]
        self.assertEqual([w["input_tokens"] for w in warnings], [WARN_AT + 1])


if __name__ == "__main__":
    unittest.main(argv=["test_progress.py", "Progress"])
