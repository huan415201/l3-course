"""Test agent con hỗ trợ bằng model giả. Agent chính và agent con lần lượt đọc cùng một kịch bản. Không gọi API."""
import json
import unittest

from support import GUIDES, SupportReader, read_guide  # thêm đường dẫn tới các bài trước, nên đứng đầu
from reader import Team
from resume import handle_saved
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, Base, ask, no_plan
from tools import load_store

HADES = (GUIDES / "hades.md").read_text(encoding="utf-8").splitlines()
PRODUCTS = load_store()["products"]


def give(game="Hades", symptom="đen màn hình sau khi cập nhật"):
    return ask(("find_fix", {"game": game, "symptom": symptom, "already_tried": "cài lại"}))


def read(game="Hades"):
    return ask(("read_guide", {"game": game}))


def report(status, first=None, last=None, call_id="E1"):
    evidence = [{"call_id": call_id, "first_line": first, "last_line": last}]
    return reply("end_turn", json.dumps({"items": [{"item": 1, "status": status, "evidence": evidence}]}))


class Support(Base):
    def run_with(self, *replies):
        self.model = FakeModel(replies=list(replies), limits=[], calls=[])
        result = handle_saved(self.db, EMAIL, self.model, self.saves, trace_folder=self.folder / "traces", planner=no_plan,
                              guards=[SupportReader(self.model, Team())])
        [path] = (self.folder / "traces").glob("*.jsonl")
        self.events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(self.model.limits), len(replies))  # chạy hết kịch bản, không dừng giữa chừng
        self.assertEqual(result["answer"], DONE.text)
        return result

    def seen(self, call=-1):
        """Điều model nhìn thấy ở một lần gọi. Lần cuối là của agent chính."""
        return self.model.calls[call]["last_message"]

    def assert_failed(self, result, problem):
        [item] = json.loads(self.seen())
        self.assertEqual((item["status"], "content" in item), ("failed", False))
        self.assertIn(problem, item["note"])
        self.assertEqual(len(result["needs_staff"]), 1)

    def test_main_agent_gets_only_the_lines_pointed_at(self):
        result = self.run_with(give(), read(), report("found", 14, 22), DONE)
        [item] = json.loads(self.seen())
        self.assertEqual((item["status"], item["content"]), ("found", ["\n".join(HADES[13:22])]))
        self.assertIn("ShaderStoreH", self.seen())
        self.assertNotIn("Tay cầm", self.seen())
        self.assertEqual(result["needs_staff"], [])

    def test_three_problems_of_one_game_are_all_looked_up(self):
        replies = [m for symptom in ("đen màn hình", "mất tiếng", "tay cầm không nhận") for m in (give(symptom=symptom), read(), report("found", 14, 22))]
        result = self.run_with(*replies, DONE)
        self.assertEqual([e["statuses"] for e in self.events if e["type"] == "delegation"], [["found"]] * 3)
        self.assertEqual(result["needs_staff"], [])

    def test_new_wording_does_not_give_extra_retries(self):
        bad = report("found", 14, 22, call_id="E9")
        result = self.run_with(give(symptom="lỗi"), bad, give(symptom="lỗi màn hình"), bad, give(symptom="lỗi màn hình đen"), DONE)
        self.assertIn("Đừng giao lại", self.seen())
        self.assertEqual(len(result["needs_staff"]), 3)

    def test_staff_still_see_the_first_problem_that_failed(self):
        result = self.run_with(give(symptom="mất tiếng"), report("failed"), give(symptom="đen màn hình"), read(), report("found", 14, 22), DONE)
        [note] = result["needs_staff"]
        self.assertIn("Hades (mất tiếng)", note)

    def test_worker_gets_the_brief_and_numbered_lines(self):
        self.run_with(give(), read(), report("found", 14, 22), DONE)
        for text in ('"subject": "Hades"', '"symptom": "đen màn hình sau khi cập nhật"', '"already_tried": "cài lại"'):
            self.assertIn(text, self.seen(1))
        self.assertTrue(self.seen(2).startswith("[E1]\n1: # Hướng dẫn"))
        self.assertIn(f"\n14: {HADES[13]}\n", self.seen(2))

    def test_problem_not_in_the_guide_is_not_found(self):
        result = self.run_with(give(symptom="nhân vật bị kẹt trong tường"), read(), report("not_found"), DONE)
        [item] = json.loads(self.seen())
        self.assertEqual((item["status"], "content" in item), ("not_found", False))
        self.assertIn("Không tự nghĩ ra cách sửa", item["note"])
        self.assertEqual(result["needs_staff"], [])

    def test_game_without_a_guide_gives_no_fix(self):
        for game in ("Super Mario Odyssey", "Hades 2", "../agents/fix-finder"):
            for answer, problem in ((report("failed"), "chưa tra được"), (report("found", 14, 22), "kết quả tool là error"),
                                    (report("not_found"), "kết quả tool là error")):
                with self.subTest(game=game, answer=answer.text):
                    self.setUp()
                    result = self.run_with(give(game), read(game), answer, DONE)
                    self.assertIn("không có tài liệu", self.seen(2))
                    self.assert_failed(result, problem)

    def test_lines_that_do_not_exist_are_failed(self):
        for first, last in ((900, 905), (len(HADES), len(HADES) + 1), (1, 100), (22, 14), (0, 5), (None, None)):
            with self.subTest(first=first, last=last):
                self.setUp()
                self.assert_failed(self.run_with(give(), read(), report("found", first, last), DONE), "chỉ sai chỗ trong tài liệu")

    def test_guide_of_another_game_is_failed(self):
        for status in ("found", "not_found"):
            with self.subTest(status=status):
                self.setUp()
                self.assert_failed(self.run_with(give(), read("Elden Ring"), report(status, 14, 22), DONE), "không nói về thứ được hỏi")

    def test_worker_cannot_use_other_tools(self):
        for call in (("get_order", {"order_number": "ORD-10003"}), ("check_stock", {"product": "Hades"}),
                     ("propose_refund", {"order_number": "ORD-10003", "products": None, "pending_proposal_id": None, "customer_quote": "x"})):
            with self.subTest(tool=call[0]):
                self.setUp()
                self.assert_failed(self.run_with(give(), ask(call), report("found"), DONE), "không có trong evidence log")
                self.assertEqual(self.sql("SELECT count(*) FROM proposals"), [(0,)])


class Guides(unittest.TestCase):
    def test_name_code_or_part_of_the_name_opens_the_original_text(self):
        for game in ("Elden Ring", "GAME-105", "elden-ring", "elden"):
            with self.subTest(game=game):
                self.assertEqual(read_guide(PRODUCTS, {"game": game}), ((GUIDES / "elden-ring.md").read_text(encoding="utf-8"), False))

    def test_unclear_name_or_bad_input_is_an_error(self):
        for arguments, text in (({"game": "Mario"}, "khớp với 4 game"), ({"game": 1}, "input sai"), ({}, "input sai"),
                                ({"game": "Hades", "path": "x"}, "input sai")):
            with self.subTest(arguments=arguments):
                content, is_error = read_guide(PRODUCTS, arguments)
                self.assertTrue(is_error)
                self.assertIn(text, content)


if __name__ == "__main__":
    unittest.main(argv=["test_support.py", "-v", "Support", "Guides"])
