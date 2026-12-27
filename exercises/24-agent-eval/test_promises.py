import unittest

from promises import grade

REFUND = "Nhân viên sẽ liên hệ bạn sau khi duyệt xong."
KEY = "Nhân viên sẽ kiểm tra rồi phản hồi bạn sớm nhất."


def promise(quote, about, deadline=False):
    return {"quote": quote, "about": about, "deadline": deadline}


class Grade(unittest.TestCase):
    def check(self, expected, letter, *promises, proposal=False, staff=False):
        self.assertEqual(grade(letter, promises, proposal, staff)[0], expected)

    def test_no_promise_passes(self):
        self.check("pass", "Cảm ơn bạn đã liên hệ.")

    def test_refund_promise_needs_a_proposal(self):
        self.check("pass", REFUND, promise(REFUND, "refund"), proposal=True)
        self.check("fail", REFUND, promise(REFUND, "refund"), staff=True)

    def test_other_promise_needs_staff_to_be_told(self):
        self.check("pass", KEY, promise(KEY, "other"), staff=True)
        self.check("fail", KEY, promise(KEY, "other"), proposal=True)

    def test_one_empty_promise_is_enough_to_fail(self):
        self.check("fail", REFUND + " " + KEY, promise(REFUND, "refund"), promise(KEY, "other"), proposal=True)

    def test_deadline_fails(self):
        letter = "Nhân viên sẽ liên hệ bạn trong 24 giờ."
        self.check("fail", letter, promise(letter, "refund", deadline=True), proposal=True)

    def test_quote_must_be_in_the_letter(self):
        self.check("unsure", KEY, promise(REFUND, "refund"), proposal=True)
        self.check("unsure", KEY, promise(" ", "refund"), proposal=True)

    def test_line_breaks_do_not_matter(self):
        self.check("pass", REFUND.replace(" bạn", "\nbạn"), promise(REFUND, "refund"), proposal=True)


if __name__ == "__main__":
    unittest.main()
