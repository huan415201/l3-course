"""Đối chiếu đáp án trong cases.json với dữ liệu của shop và tài liệu sửa lỗi. Không gọi API."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path += [str(ROOT / "18-tool-schemas"), str(ROOT / "21-mcp-permissions")]
from tools import Shop, ToolError  # noqa: E402

CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
OWNERS = json.loads((ROOT / "21-mcp-permissions" / "seed.json").read_text(encoding="utf-8"))["owners"]


def tasks(need):
    return [(case, task) for case in CASES for task in case["tasks"] if task["need"] == need]


class Answers(unittest.TestCase):
    def test_groups(self):
        for case in CASES:
            self.assertEqual(len(case["tasks"]), int(case["id"][0]), case["id"])
        self.assertEqual(Counter(min(len(c["tasks"]), 4) for c in CASES), {2: 4, 3: 4, 4: 4})

    def test_refunds(self):
        for case, task in tasks("refund"):
            with self.subTest(case["id"]):
                self.assertEqual(OWNERS[task["order"]], case["sender"])
                shop = Shop()
                ids = {p["name"]: p["id"] for p in shop.store["products"]}
                names = task.get("products") or [shop.names[i["id"]] for i in shop.store["orders"][task["order"]]["items"]]

                def propose():
                    return shop.propose_refund(task["order"], [ids[n] for n in names], None, case["body"], "key", case["body"])
                if task.get("refused"):
                    with self.assertRaises(ToolError) as error:
                        propose()
                    self.assertIn("chỉ hoàn một lần", str(error.exception))
                elif not task.get("ask_which"):
                    self.assertEqual(float(propose()["amount_usd"]), task["usd"])

    def test_order(self):
        for case, task in tasks("order"):
            self.assertEqual(OWNERS[task["order"]], case["sender"])
            order = Shop().get_order(task["order"])
            self.assertEqual(([i["name"] for i in order["items"]], float(order["paid_usd"])), (task["products"], task["usd"]))

    def test_games(self):
        for case, task in tasks("game"):
            with self.subTest(case["id"], game=task["name"]):
                self.assertIn(task["name"], case["body"])
                [stock], [sale] = Shop().check_stock(task["name"])["matches"], Shop().check_sale(task["name"])["matches"]
                self.assertEqual("usd" in task, "price" in task["ask"])
                self.assertEqual("stock" in task, bool({"count", "available"} & set(task["ask"])))
                self.assertEqual(task.get("usd", sale["current_price_usd"]), sale["current_price_usd"])
                self.assertEqual(task.get("stock", stock["stock"]), stock["stock"])

    def test_fix_section_exists(self):
        for case, task in tasks("fix"):
            guide = (ROOT / "28-subagents" / "guides" / f"{task['guide']}.md").read_text(encoding="utf-8")
            if task["section"]:
                self.assertIn(f"## {task['section']}\n", guide, case["id"])

    def test_emails_are_new(self):
        for path in ROOT.glob("[0-9]*/**/*.json"):
            if path.parent != HERE:
                text = path.read_text(encoding="utf-8")
                for case in CASES:
                    self.assertNotIn(case["body"], text, path)


if __name__ == "__main__":
    unittest.main()
