"""Test validator. Chạy: py -B -X utf8 test_validate.py"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "11-refund-skill" / "refund-proposal"
GOOD = {"status": "ok", "order_number": "ORD-10001", "amount_usd": 25, "decision": "propose",
        "reason": "amount is within what the customer paid", "question_for_customer": None}
NO_AMOUNT = {"status": "cannot_extract", "order_number": "ORD-10001", "amount_usd": None, "decision": "review",
             "reason": "amount not stated, ask the customer", "question_for_customer": "Bạn muốn hoàn bao nhiêu USD?"}


def run(text, skill=SKILL):
    return subprocess.run([sys.executable, "-B", str(skill / "scripts" / "validate_proposal.py")],
                          input=text, capture_output=True, text=True, encoding="utf-8")


class Validate(unittest.TestCase):
    def fails(self, data, *parts):
        done = run(json.dumps(data, ensure_ascii=False))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        for part in parts:
            self.assertIn(part, done.stdout)

    def test_good(self):
        for data in (GOOD, NO_AMOUNT):
            done = run(json.dumps(data, ensure_ascii=False))
            self.assertEqual((done.returncode, done.stdout.strip()), (0, "PASSED"), done.stderr)

    def test_lesson_example(self):
        self.fails({"status": "error", "order_number": "ORD-10001", "amount_usd": None, "decision": "propose", "question_for_customer": None},
                   'status: must be "cannot_extract", got "error"', "reason: field is missing",
                   'decision: must be "review"', "must ask the customer for the refund amount")

    def test_too_much_cannot_be_proposed(self):
        self.fails({**GOOD, "amount_usd": 500}, 'decision: must be "review"')

    def test_bad_values(self):
        self.fails({**GOOD, "amount_usd": "25"}, "without quotes")
        self.fails({**GOOD, "order_number": "10001"}, "order must look like")
        self.fails({**GOOD, "extra": 1}, "extra: unknown field")
        self.fails({**GOOD, "question_for_customer": "Bạn ơi?"}, "must be null")
        self.fails([GOOD], "one JSON object")

    def test_not_json(self):
        self.assertIn("not valid JSON", run("xin chào").stdout)

    def test_broken_order_data_stops(self):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / "skill"
            shutil.copytree(SKILL, copy)
            (copy / "assets" / "orders.json").write_text("{broken", encoding="utf-8")
            done = run(json.dumps(GOOD), copy)
        self.assertEqual(done.returncode, 3)
        self.assertIn("retrying will not help", done.stdout)


if __name__ == "__main__":
    unittest.main()
