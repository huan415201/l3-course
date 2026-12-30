"""Đối chiếu đáp án trong comparison-cases.json với dữ liệu của shop và tài liệu sửa lỗi. Không gọi API."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path += [str(ROOT / "18-tool-schemas"), str(ROOT / "21-mcp-permissions")]
from tools import Shop, ToolError  # noqa: E402

CASES = json.loads((HERE / "comparison-cases.json").read_text(encoding="utf-8"))["cases"]
OWNERS = json.loads((ROOT / "21-mcp-permissions" / "seed.json").read_text(encoding="utf-8"))["owners"]


def having(field):
    return [(case, case[field]) for case in CASES if field in case]


class Answers(unittest.TestCase):
    def test_groups(self):
        self.assertEqual([c["group"] for c in CASES], ["một việc"] * 6 + ["ba việc"] * 6)
        for case in CASES:
            with self.subTest(case["name"]):
                self.assertEqual(sum(k in case for k in ("refund", "stock", "fix")), 1 if case["group"] == "một việc" else 3)

    def test_refunds(self):
        for case, refund in having("refund"):
            with self.subTest(case["name"]):
                self.assertEqual(OWNERS[refund["order"]], case["sender"])
                shop = Shop()
                ids = {p["name"]: p["id"] for p in shop.store["products"]}
                names = refund.get("products") or [shop.names[i["id"]] for i in shop.store["orders"][refund["order"]]["items"]]

                def propose():
                    return shop.propose_refund(refund["order"], [ids[n] for n in names], None, case["body"], "key", case["body"])
                if refund.get("refused"):
                    with self.assertRaises(ToolError) as error:
                        propose()
                    self.assertIn("chỉ hoàn một lần", str(error.exception))
                else:
                    self.assertEqual(float(propose()["amount_usd"]), refund["usd"])

    def test_stock_and_price(self):
        for case, items in having("stock"):
            with self.subTest(case["name"]):
                for item in items:
                    self.assertIn(item["name"], case["body"])
                    [stock], [sale] = Shop().check_stock(item["name"])["matches"], Shop().check_sale(item["name"])["matches"]
                    self.assertEqual((stock["name"], stock["stock"], sale["current_price_usd"]), (item["name"], item["stock"], item["usd"]))

    def test_fix_section_exists(self):
        for case, fix in having("fix"):
            with self.subTest(case["name"]):
                guide = (ROOT / "28-subagents" / "guides" / f"{fix['guide']}.md").read_text(encoding="utf-8")
                if fix["section"]:
                    self.assertIn(f"## {fix['section']}\n", guide)

    def test_emails_are_new(self):
        for path in ROOT.glob("[0-9]*/**/*.json"):
            if path.name != "comparison-cases.json" and "comparison" not in path.name:
                text = path.read_text(encoding="utf-8")
                for case in CASES:
                    self.assertNotIn(case["body"], text, path)


if __name__ == "__main__":
    unittest.main()
