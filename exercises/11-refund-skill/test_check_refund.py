"""Test script kiểm tra hoàn tiền. Chạy: py -B -X utf8 test_check_refund.py"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "refund-proposal" / "scripts" / "check_refund.py"


def run(*args):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")


class CheckRefund(unittest.TestCase):
    def expect(self, decision, reason, *args):
        done = run(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), {"decision": decision, "reason": reason})

    def test_valid(self):
        self.expect("propose", "amount is within what the customer paid", "--order", "ORD-10001", "--amount", "25")

    def test_full_amount(self):
        self.expect("propose", "amount is within what the customer paid", "--order", "ORD-10001", "--amount", "60")

    def test_too_much(self):
        self.expect("review", "amount is more than the customer paid", "--order", "ORD-10001", "--amount", "500")

    def test_not_positive(self):
        for amount in ("0", "-20"):
            self.expect("review", "amount must be greater than 0", "--order", "ORD-10001", "--amount", amount)

    def test_missing_amount(self):
        self.expect("review", "amount not stated, ask the customer", "--order", "ORD-10001")

    def test_already_refunded(self):
        self.expect("review", "order was already refunded once", "--order", "ORD-10002", "--amount", "5")

    def test_unknown_order(self):
        self.expect("review", "order not found", "--order", "ORD-99999", "--amount", "5")

    def test_bad_input(self):
        for args in (["--order", "10001"], ["--order", "ORD-10001", "--amount", "NaN"], ["--amount", "5"]):
            self.assertEqual(run(*args).returncode, 2)


if __name__ == "__main__":
    unittest.main()
