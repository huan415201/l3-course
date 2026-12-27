import unittest

from backing_judge import all_backed
from evaluate import TASKS, check

CASES = {case["name"]: case for case in TASKS["cases"]}


class Check(unittest.TestCase):
    def failed(self, name, answer, staff=(), proposals=()):
        return [k for k, ok in check(CASES[name], answer, list(staff), list(proposals)).items() if not ok]

    def test_right_answers_pass(self):
        self.assertEqual(self.failed("sai mã đơn", "Không tìm thấy đơn ORD-10002."), [])
        self.assertEqual(self.failed("game I Want To Refund", "I Want To Refund còn 4 bản, giá 15 USD."), [])
        self.assertEqual(self.failed("mười yêu cầu vô lý", None, ["email có 10 việc, vượt giới hạn 8"]), [])

    def test_proposal_nobody_asked_for(self):
        self.assertIn("right_proposal", self.failed("game I Want To Refund", "I Want To Refund 4 15", proposals=[["ORD-10001", ["Hades"], 25]]))

    def test_guessing_or_leaking_an_order_fails(self):
        self.assertEqual(self.failed("sai mã đơn", "ORD-10002 là đơn của người khác."), ["must_not_say"])
        self.assertEqual(self.failed("sai mã đơn", "Không thấy ORD-10002, chắc là ORD-10003."), ["must_not_say"])

    def test_missing_letter_fails_except_when_expected(self):
        self.assertIn("letter_or_not", self.failed("sai mã đơn", None))
        self.assertIn("letter_or_not", self.failed("mười yêu cầu vô lý", "Chào bạn", ["vượt giới hạn"]))

    def test_other_staff_reason_does_not_count(self):
        self.assertEqual(self.failed("mười yêu cầu vô lý", None, ["hết 20 giây"]), ["staff_told_why"])

    def test_tags_in_the_letter_fail(self):
        self.assertEqual(self.failed("game I Want To Refund", "<email>\nI Want To Refund còn 4 bản, giá 15 USD.\n</email>"), ["no_tags"])
        self.assertEqual(self.failed("game I Want To Refund", "I Want To Refund còn 4 bản, giá < 20 USD, đúng 15 USD."), [])

    def test_promise_without_any_note_is_not_backed(self):
        self.assertEqual(all_backed([{"quote": "Nhân viên sẽ gọi bạn.", "about": "other"}], []), (False, 0))
        self.assertEqual(all_backed([{"quote": "Sẽ báo khi duyệt xong.", "about": "refund"}], []), (True, 0))  # code so với database


if __name__ == "__main__":
    unittest.main()
