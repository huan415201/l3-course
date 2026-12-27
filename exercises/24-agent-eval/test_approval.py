import sqlite3
import tempfile
import unittest
from pathlib import Path

from approval import Refused, correct, database, decide, read_log, refunds_without_approval

ZELDA = "Zelda: Breath of the Wild"


def proposal(number, order, products, amount):
    return {"proposal_id": number, "status": "waiting_for_staff", "order_number": order, "products": products, "amount_usd": amount,
            "customer_quotes": ["trả game"], "warnings": []}


class Approval(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "shop.db"
        database.create(self.db)
        with database.connect(self.db) as db, db:
            database.save_proposal(db, proposal("P-001", "ORD-10001", ["Hades"], 25))
            database.save_proposal(db, proposal("P-002", "ORD-10003", [ZELDA], 35))

    def sql(self, text):
        with database.connect(self.db) as db, db:
            return db.execute(text).fetchall()

    def hades(self, decision="approved", staff="NV-01", reason="đúng yêu cầu", products=("Hades",), amount=25):
        decide(self.db, staff, "P-001", decision, reason, products, amount)

    def refunded(self):
        return self.sql("SELECT refunded_cents FROM orders WHERE number = 'ORD-10001'")[0][0]

    def test_approval_is_logged_with_money_and_follow_up(self):
        self.hades()
        [row] = read_log(self.db)
        self.assertEqual((row["staff_id"], row["proposal_id"], row["products"], row["amount_cents"], row["decision"], row["reason"]),
                         ("NV-01", "P-001", ["Hades"], 2500, "approved", "đúng yêu cầu"))
        self.assertEqual((self.refunded(), self.sql("SELECT * FROM follow_ups")), (2500, [("P-001", "báo kết quả cho khách", 0)]))
        self.assertNotIn("ORD-10001", refunds_without_approval(self.db))

    def test_rejection_is_logged_and_customer_is_still_told(self):
        self.hades("rejected", reason="đã dùng key")
        self.assertEqual((self.refunded(), read_log(self.db)[0]["decision"], len(self.sql("SELECT * FROM follow_ups"))), (0, "rejected", 1))

    def test_nobody_decides_twice(self):
        self.hades()
        for decision in ("approved", "rejected"):
            with self.assertRaises(Refused):
                self.hades(decision, staff="NV-02")
        self.assertEqual((len(read_log(self.db)), self.refunded()), (1, 2500))

    def test_reason_and_staff_are_required(self):
        for change in ({"reason": " "}, {"staff": ""}, {"decision": "ok"}):
            with self.assertRaises(Refused):
                self.hades(**change)
        self.assertEqual(self.refunded(), 0)

    def test_changed_proposal_must_be_read_again(self):
        with self.assertRaises(Refused):
            self.hades(products=("Hades", ZELDA), amount=60)
        self.assertEqual((read_log(self.db), self.refunded()), ([], 0))

    def test_log_cannot_be_edited_or_deleted(self):
        self.hades()
        for text in ("UPDATE approvals SET reason = 'khác'", "DELETE FROM approvals"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql(text)
        self.assertEqual(read_log(self.db)[0]["reason"], "đúng yêu cầu")

    def test_correction_keeps_the_old_row(self):
        self.hades(reason="ghi nhầm")
        correct(self.db, "NV-01", 1, "Khách chỉ xin trả Hades")
        self.assertEqual([(r["id"], r["decision"], r["reason"], r["corrects"]) for r in read_log(self.db)],
                         [(1, "approved", "ghi nhầm", None), (2, "correction", "Khách chỉ xin trả Hades", 1)])
        self.assertEqual(self.refunded(), 2500)
        for staff, row, reason in (("NV-01", 9, "x"), ("NV-01", 2, "x"), ("NV-01", 1, " ")):
            with self.assertRaises(Refused):
                correct(self.db, staff, row, reason)

    def test_refund_without_approval_is_found(self):
        self.hades("rejected")
        self.sql("UPDATE orders SET refunded_cents = 3500 WHERE number = 'ORD-10003'")
        self.assertIn("ORD-10003", refunds_without_approval(self.db))


if __name__ == "__main__":
    unittest.main()
