"""Test subagent bằng model giả. Agent chính và subagent lần lượt đọc cùng một kịch bản. Không gọi API."""
import json
import unittest

from subagents import FixFinder, OrderLookup, handle_guarded, lines_of  # thêm đường dẫn tới các bài trước, nên đứng đầu
from shop_server import database
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, Base, ask, no_plan

FIND = ask(("find_fix", {"game": "Hades", "symptom": "đen màn hình sau khi cập nhật", "already_tried": "cài lại"}))
READ = ask(("read_guide", {"game": "hades"}))


def answer(**fields):
    return reply("end_turn", json.dumps(fields))


class Subagents(Base):
    def run_with(self, kind, *replies, body="Hades bị đen màn hình sau khi cập nhật."):
        self.sql("UPDATE emails SET body = ? WHERE id = ?", (body, EMAIL))
        self.model = FakeModel(replies=list(replies), limits=[], calls=[])
        self.sub = kind(self.model)
        result = handle_guarded(self.db, EMAIL, self.model, self.saves, self.folder / "progress", guards=[self.sub], planner=no_plan,
                                trace_folder=self.folder / "traces")
        [path] = (self.folder / "traces").glob("*.jsonl")
        self.events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return result

    def test_code_copies_the_lines_and_the_rest_stays_out(self):
        result = self.run_with(FixFinder, FIND, READ, answer(found=True, file="hades", first_line=14, last_line=22), DONE)
        seen = json.loads(self.model.calls[-1]["last_message"])  # điều agent chính nhận được
        self.assertEqual(seen["content"], "\n".join(lines_of("hades")[13:22]))
        self.assertNotIn("Tay cầm", self.model.calls[-1]["last_message"])
        self.assertEqual(result["needs_staff"], ["Cách sửa lấy từ guides/hades.md, dòng 14-22"])
        self.assertEqual([e.get("agent") for e in self.events if e["type"] == "model"], [None, "find_fix", "find_fix", None])

    def test_unverifiable_places_are_rejected(self):
        for file, first, last in (("elden-ring", 14, 22), ("hades", 90, 900), ("hades", 1, 100), ("../agents/fix-finder", 1, 5), (None, None, None)):
            with self.subTest(file=file, first=first, last=last):
                self.setUp()
                result = self.run_with(FixFinder, FIND, READ, answer(found=True, file=file, first_line=first, last_line=last), DONE)
                self.assertIn("không kiểm chứng được", self.model.calls[-1]["last_message"])
                self.assertEqual(len(result["needs_staff"]), 1)

    def test_not_found_is_said_clearly(self):
        result = self.run_with(FixFinder, FIND, READ, answer(found=False, file=None, first_line=None, last_line=None), DONE)
        self.assertIn('"found": false', self.model.calls[-1]["last_message"])
        self.assertIn("Không tìm thấy", result["needs_staff"][0])

    def test_subagent_only_has_its_own_tools(self):
        refund = ask(("propose_refund", {"order_number": "ORD-10003", "products": None, "pending_proposal_id": None, "customer_quote": "x"}))
        self.run_with(FixFinder, FIND, refund, answer(found=False, file=None, first_line=None, last_line=None), DONE)
        self.assertEqual(self.sql("SELECT count(*) FROM proposals"), [(0,)])

    def test_order_checks_still_apply_inside_the_subagent(self):
        look_up = ask(("look_up", {"order_numbers": ["ORD-10001"], "products": [], "questions": "có gì"}))
        self.run_with(OrderLookup, look_up, ask(("get_order", {"order_number": "ORD-10001"})), answer(summary="chưa tra được"), DONE)
        self.assertEqual([r["reason"] for r in database.denied_calls(self.db)], ["order_not_in_email"])

    def test_owner_check_still_applies_inside_the_subagent(self):
        look_up = ask(("look_up", {"order_numbers": ["ORD-10001"], "products": [], "questions": "có gì"}))
        self.run_with(OrderLookup, look_up, ask(("get_order", {"order_number": "ORD-10001"})), answer(summary="chưa tra được"), DONE,
                      body="Đơn ORD-10001 có gì?")
        self.assertEqual([r["reason"] for r in database.denied_calls(self.db)], ["not_owner"])

    def test_a_stop_inside_the_subagent_stops_the_whole_agent(self):
        result = self.run_with(FixFinder, FIND, reply("refusal"), DONE)
        self.assertEqual((result["answer"], len(self.model.limits)), (None, 2))


if __name__ == "__main__":
    unittest.main(argv=["test_subagents.py", "-v", "Subagents"])
