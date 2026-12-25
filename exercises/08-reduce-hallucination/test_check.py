"""Kiểm tra code soát câu trích bằng output viết sẵn, không gọi model. Chạy: py test_check.py"""
import unittest

from ask import ABSTAIN, check

REAL = "Unopened games can be returned for a full refund within 30 days of purchase."


class CheckTest(unittest.TestCase):
    def test_real_quote(self):
        self.assertEqual(check({"quote": REAL, "answer": "yes"}), ("yes", ""))

    def test_made_up_quote(self):
        got = check({"quote": "Consoles can be returned within 30 days.", "answer": "yes"})
        self.assertEqual(got, (ABSTAIN, "quote is not a policy sentence"))

    def test_fragment_is_not_enough(self):
        self.assertEqual(check({"quote": "games", "answer": "yes"})[0], ABSTAIN)

    def test_answer_without_quote(self):
        for quote in (None, "", "  "):
            self.assertEqual(check({"quote": quote, "answer": "yes"}), (ABSTAIN, "answer without a quote"))

    def test_abstain(self):
        self.assertEqual(check({"quote": None, "answer": ABSTAIN}), (ABSTAIN, ""))

    def test_no_output(self):
        self.assertEqual(check(None), (ABSTAIN, "no output"))

    def test_real_quote_wrong_conclusion_still_passes(self):
        """Giới hạn đã biết: câu trích có thật nhưng không chứng minh được câu trả lời (câu D)."""
        self.assertEqual(check({"quote": "Digital codes cannot be refunded once revealed.", "answer": "yes"})[0], "yes")


if __name__ == "__main__":
    unittest.main(verbosity=2)
