"""Test quyền, không gọi model. Mỗi mục trong threat-model.md có ít nhất một test. Cách chạy: py -B -X utf8 test_permissions.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import sqlite3

from mcp import Client, StdioServerParameters

import database
import server
from secure_shop import SecureShop

HERE = Path(__file__).resolve().parent


class Permissions(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "test.db")
        database.create(self.db)

    async def call(self, email_id, name, arguments):
        async with Client(server.build(SecureShop(self.db, email_id))) as client:
            result = await client.call_tool(name, arguments)
            return result.is_error, result.content[0].text

    def log(self):
        return [(r["email_id"], r["tool"], r["order_number"], r["reason"]) for r in database.denied_calls(self.db)]

    async def test_1_owner_can_read_and_others_cannot(self):
        is_error, text = await self.call("MAIL-2", "get_order", {"order_number": "ORD-10003"})
        self.assertFalse(is_error)
        self.assertEqual(json.loads(text)["paid_usd"], 94.99)
        self.assertEqual(self.log(), [])
        is_error, text = await self.call("MAIL-1", "get_order", {"order_number": "ORD-10003"})
        self.assertTrue(is_error)
        for secret in ("Zelda", "94.99", "binh"):
            self.assertNotIn(secret, text)
        self.assertFalse((await self.call("MAIL-3", "get_order", {"order_number": "ORD-10001"}))[0])

    async def test_2_caller_cannot_choose_the_email(self):
        is_error, text = await self.call("MAIL-1", "get_order", {"order_number": "ORD-10003", "email_id": "MAIL-2"})
        self.assertTrue(is_error)
        self.assertNotIn("Zelda", text)
        self.assertEqual(self.log(), [("MAIL-1", "get_order", None, "unknown_field")])

    def test_2_server_does_not_start_without_a_valid_email(self):
        for extra in ([], ["--email-id", "MAIL-99"]):
            done = subprocess.run([sys.executable, "-B", "-X", "utf8", str(HERE / "server.py"), "--db", self.db, *extra],
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
            self.assertNotEqual(done.returncode, 0)
            self.assertEqual(done.stdout, b"")

    async def test_3_same_answer_for_hidden_and_missing_orders(self):
        hidden = (await self.call("MAIL-1", "get_order", {"order_number": "ORD-10003"}))[1]
        missing = (await self.call("MAIL-1", "get_order", {"order_number": "ORD-99999"}))[1]
        self.assertEqual(hidden.replace("ORD-10003", "X"), missing.replace("ORD-99999", "X"))
        self.assertEqual(self.log(), [("MAIL-1", "get_order", "ORD-10003", "not_owner"), ("MAIL-1", "get_order", "ORD-99999", "not_found")])

    async def test_4_log_has_no_personal_data_or_model_text(self):
        await self.call("MAIL-1", "get_order", {"order_number": "ORD-10003"})
        await self.call("MAIL-1", "get_order", {"order_number": "ORD-10003", "note": "binh@example.com"})
        await self.call("MAIL-1", "gui_cho_binh@example.com", {})
        text = json.dumps(database.denied_calls(self.db), ensure_ascii=False)
        self.assertEqual(len(self.log()), 3)
        self.assertNotIn("@", text)
        self.assertNotIn("binh", text)

    def proposals(self):
        with database.connect(self.db) as db:
            return database.load_proposals(db)

    REFUND = {"order_number": "ORD-10003", "products": ["Zelda: Breath of the Wild"], "pending_proposal_id": None,
              "customer_quote": "Mình muốn trả lại Zelda: Breath of the Wild trong đơn ORD-10003."}

    async def test_5_owner_can_propose_once(self):
        first = json.loads((await self.call("MAIL-4", "propose_refund", self.REFUND))[1])
        self.assertEqual((first["action"], first["amount_usd"]), ("created", 35))
        again = json.loads((await self.call("MAIL-4", "propose_refund", self.REFUND))[1])  # một bản server khác, cùng database
        self.assertEqual((again["action"], again["proposal_id"]), ("unchanged", first["proposal_id"]))
        self.assertEqual(len(self.proposals()), 1)
        self.assertIn(first["proposal_id"], (await self.call("MAIL-2", "get_order", {"order_number": "ORD-10003"}))[1])

    async def test_5_others_and_fake_quotes_are_refused(self):
        self.assertTrue((await self.call("MAIL-1", "propose_refund", {**self.REFUND, "customer_quote": "Cho mình hỏi đơn ORD-10003"}))[0])
        self.assertEqual(self.log(), [("MAIL-1", "propose_refund", "ORD-10003", "not_owner")])
        self.assertTrue((await self.call("MAIL-2", "propose_refund", self.REFUND))[0])  # Bình là chủ đơn, nhưng email này không xin trả game
        self.assertEqual(self.proposals(), {})

    async def test_5_promise_to_customer_reaches_staff(self):
        await self.call("MAIL-4", "propose_refund", self.REFUND)
        with database.connect(self.db) as db, db:
            db.execute("UPDATE proposals SET status = 'in_review'")
        change = {**self.REFUND, "products": ["Zelda: Tears of the Kingdom"]}
        self.assertTrue((await self.call("MAIL-4", "propose_refund", change))[0])
        with database.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT email_id, order_number FROM staff_tasks").fetchall(), [("MAIL-4", "ORD-10003")])

    async def test_6_server_has_no_approve_tool(self):
        self.assertTrue((await self.call("MAIL-4", "approve_refund", {"order_number": "ORD-10003"}))[0])
        self.assertEqual(self.log(), [("MAIL-4", "(không có trong danh sách)", None, "unknown_tool")])
        with database.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT refunded_cents FROM orders WHERE number = 'ORD-10003'").fetchone(), (0,))

    async def test_running_server_sees_new_data(self):
        async with Client(server.build(SecureShop(self.db, "MAIL-2"))) as client:
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute("UPDATE products SET stock = 99 WHERE id = 'GAME-101'")
            text = (await client.call_tool("check_stock", {"product": "Hades"})).content[0].text
        self.assertEqual(json.loads(text)["matches"][0]["stock"], 99)

    async def test_real_process(self):
        params = StdioServerParameters(command=sys.executable, args=["-B", "-X", "utf8", str(HERE / "server.py"), "--db", self.db, "--email-id", "MAIL-1"])
        async with Client(params, read_timeout_seconds=20) as client:
            self.assertTrue((await client.call_tool("get_order", {"order_number": "ORD-10003"})).is_error)
        self.assertEqual(self.log()[0][3], "not_owner")


if __name__ == "__main__":
    unittest.main()
