"""Test agent với MCP server thật của bài 21 và model giả. Không gọi API. Chạy: py -B -X utf8 test_shop_server.py"""
import tempfile
import unittest
from pathlib import Path

from shop_server import database, handle_mail, server_tools
from test_agent import DONE, FakeModel, reply


def call(name, **args):
    return reply("tool_use", tool_calls=[{"name": name, "args": args, "id": "t1"}])


class Ownership(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "test.db")
        database.create(self.db)

    def run_mail(self, email_id, *replies):
        model = FakeModel(replies=[*replies, DONE], limits=[], calls=[])
        return handle_mail(self.db, email_id, model), model.calls[-1]["last_message"]

    def test_server_offers_four_tools_and_no_approval(self):
        with server_tools(self.db, "MAIL-1") as tools:
            self.assertEqual({t.name for t in tools}, {"get_order", "check_stock", "check_sale", "propose_refund"})

    def test_owner_sees_the_order(self):
        result, seen = self.run_mail("MAIL-2", call("get_order", order_number="ORD-10003"))
        self.assertIn("Zelda", seen)
        self.assertEqual(result["answer"], DONE.text)

    def test_other_customer_does_not(self):
        """MAIL-1 là An hỏi đơn ORD-10003 của Bình. Mã có thật trong email, nên chỉ server mới chặn được."""
        _, seen = self.run_mail("MAIL-1", call("get_order", order_number="ORD-10003"))
        self.assertIn("Không tìm thấy đơn", seen)
        self.assertNotIn("Zelda", seen)
        self.assertEqual([(r["email_id"], r["reason"]) for r in database.denied_calls(self.db)], [("MAIL-1", "not_owner")])

    def test_guess_is_stopped_before_the_server(self):
        _, seen = self.run_mail("MAIL-1", call("get_order", order_number="ORD-10001"))  # đơn của An, nhưng email không nhắc tới
        self.assertIn("không có trong email", seen)
        self.assertEqual(database.denied_calls(self.db), [])

    def test_missing_field_is_reported_to_the_model(self):
        _, seen = self.run_mail("MAIL-1", call("check_stock"))
        self.assertIn("thiếu field product", seen)

    def test_staff_note_marks_orders_of_other_people(self):
        model = FakeModel(replies=[reply("refusal")], limits=[], calls=[])
        note = handle_mail(self.db, "MAIL-1", model)["staff_note"]
        self.assertIn("ORD-10003: khách này không có đơn này", note)


if __name__ == "__main__":
    unittest.main()
