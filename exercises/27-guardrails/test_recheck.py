"""Test bước tra lại khi duyệt thư, bằng model giả và MCP server thật. Không gọi API, không gửi thư thật."""
import unittest

from recheck import Changed, Refused, approve, find_changes, read_log  # thêm đường dẫn tới các bài trước, nên đứng đầu
from guardrails import handle_guarded
from send_reply import ask_to_send, outbox
from test_agent import DONE, FakeModel
from test_resume import EMAIL, LOOK, REFUND, Base, no_plan


class Recheck(Base):
    def setUp(self):
        super().setUp()
        model = FakeModel(replies=[LOOK, REFUND, DONE], limits=[], calls=[])
        result = handle_guarded(self.db, EMAIL, model, self.saves, self.folder / "progress", planner=no_plan)
        ask_to_send(self.db, self.saves, EMAIL, result)

    def approve(self, **options):
        approve(self.db, self.saves, EMAIL, "NV-01", **options)

    def sale_ends(self):
        self.sql("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")

    def test_nothing_changed_so_the_letter_is_sent(self):
        self.approve()  # đề xuất do chính agent tạo không bị tính là thay đổi
        self.assertEqual(outbox(self.db), [(EMAIL, DONE.text)])

    def test_changed_price_is_not_sent(self):
        self.sale_ends()
        with self.assertRaises(Changed) as caught:
            self.approve()
        self.assertEqual(caught.exception.changes, ["Doom Eternal, đang giảm giá: có → không", "Doom Eternal, giá bán: 20.0 → 40.0"])
        self.assertEqual(outbox(self.db), [])

    def test_unrelated_change_does_not_stop_the_letter(self):
        self.sql("UPDATE products SET stock = 0 WHERE id = 'GAME-101'")  # agent không tra Hades
        self.approve()
        self.assertEqual(len(outbox(self.db)), 1)

    def test_staff_can_still_send_after_seeing_the_changes(self):
        self.sale_ends()
        changes = find_changes(self.db, self.saves, EMAIL)
        with self.assertRaises(Refused):
            self.approve(seen_changes=changes)  # thiếu lý do
        self.approve(seen_changes=changes, reason="Đã gọi cho khách")
        [row] = read_log(self.db)
        self.assertIn("giá bán: 20.0 → 40.0", row["reason"])

    def test_a_new_change_must_be_seen_too(self):
        self.sale_ends()
        changes = find_changes(self.db, self.saves, EMAIL)
        self.sql("UPDATE products SET price_cents = 4500 WHERE id = 'GAME-104'")
        with self.assertRaises(Changed):
            self.approve(seen_changes=changes, reason="Đã gọi cho khách")

    def test_decided_proposal_is_a_change(self):
        self.sql("UPDATE proposals SET status = 'rejected'")
        self.assertEqual(find_changes(self.db, self.saves, EMAIL), ["Đề xuất P-001, trạng thái: waiting_for_staff → rejected"])

    def test_without_the_saved_results_nothing_is_sent(self):
        with self.assertRaises(Refused):
            approve(self.db, self.saves, "MAIL-3", "NV-01")


if __name__ == "__main__":
    unittest.main(argv=["test_recheck.py", "-v", "Recheck"])
