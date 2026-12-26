"""Test tool ask_staff bằng model giả, không gọi API. Cách chạy: py -B -X utf8 test_ask_staff.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "18-tool-schemas"))
from host import Host
from test_host import FakeModel, tool
from tools import Shop

V5 = json.loads((HERE / "tools.v6.json").read_text(encoding="utf-8"))


class AskStaffTest(unittest.TestCase):
    def setUp(self):
        self.shop = Shop(definitions=V5)

    def ask(self, order_number, reason="Khách hỏi vì sao chưa nhận được key.", key="h07:1"):
        return self.shop.run("ask_staff", {"order_number": order_number, "reason": reason}, key)

    def test_definitions(self):
        self.assertEqual({t["name"] for t in V5}, {"get_order", "check_stock", "check_sale", "propose_refund", "ask_staff"})
        for definition in V5:
            schema = definition["input_schema"]
            self.assertIs(definition["strict"], True)
            self.assertIs(schema["additionalProperties"], False)
            self.assertEqual(set(schema["required"]), set(schema["properties"]))

    def test_saves_a_task_with_or_without_an_order(self):
        for key, order in (("a", "ORD-10003"), ("b", None)):
            result = self.ask(order, key=key)
            self.assertEqual((result["is_error"], result["needs_staff"]), (False, True))
            self.assertEqual(self.shop.staff_tasks[key]["order_number"], order)

    def test_code_attaches_the_order_for_staff(self):
        result = self.ask("ORD-10003")
        self.ask(None, key="h16:1")
        self.assertEqual([i["id"] for i in self.shop.staff_tasks["h07:1"]["order"]["items"]], ["GAME-102", "GAME-103"])
        self.assertIsNone(self.shop.staff_tasks["h16:1"]["order"])
        self.assertNotIn("GAME-102", result["content"])

    def test_bad_input_saves_nothing(self):
        for result in (self.ask("ORD-99999"), self.ask("10003"), self.ask("ORD-10003", reason="  ")):
            self.assertEqual((result["is_error"], result["needs_staff"]), (True, False))
        self.assertEqual(self.shop.staff_tasks, {})

    def test_retry_with_the_same_key_saves_one_task(self):
        self.assertEqual(self.ask("ORD-10003"), self.ask("ORD-10003"))
        self.assertEqual(len(self.shop.staff_tasks), 1)

    def test_host_must_pass_a_key(self):
        with self.assertRaises(ValueError):
            self.ask("ORD-10003", key=None)

    def test_old_tool_list_does_not_have_it(self):
        self.shop = Shop()
        self.assertTrue(self.ask("ORD-10003")["is_error"])

    def test_host_reports_staff_and_log_hides_reason(self):
        model = FakeModel([tool("ask_staff", order_number="ORD-10003", reason="Chi tiết riêng của khách")], "Thư")
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "log.jsonl"
            result = Host(self.shop, model, log=log, definitions=V5).handle("h07", "xin chào")
            text = log.read_text(encoding="utf-8")
        self.assertIn("S-001", result["needs_staff"][0])
        self.assertNotIn("Chi tiết riêng", text)
        self.assertTrue(next(iter(self.shop.staff_tasks)).startswith("h07:"))


if __name__ == "__main__":
    unittest.main()
