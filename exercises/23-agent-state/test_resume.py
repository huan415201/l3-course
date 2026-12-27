"""Test lưu và chạy tiếp bằng model giả và MCP server thật của bài 21. Không gọi API. Chạy: py -B -X utf8 test_resume.py"""
import json
import tempfile
import unittest
from pathlib import Path

from resume import handle_saved
from shop_server import database
from test_agent import DONE, FakeModel, reply

EMAIL = "MAIL-6"
BODY = "Nếu Doom Eternal đang giảm giá thì cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003 để mua game đó."


class PowerCut(BaseException):
    """Giả làm mất điện: không phải Exception, nên agent không tự xử lý được."""


def ask(*calls):
    return reply("tool_use", tool_calls=[{"name": n, "args": a, "id": f"{n}-{i}"} for i, (n, a) in enumerate(calls)])


LOOK = ask(("check_sale", {"product": "Doom Eternal"}), ("get_order", {"order_number": "ORD-10003"}))
REFUND = ask(("propose_refund", {"order_number": "ORD-10003", "products": ["Zelda: Breath of the Wild"], "pending_proposal_id": None,
                                 "customer_quote": "cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003"}))
KEEP = reply("end_turn", "Doom Eternal không còn giảm giá, đơn được giữ nguyên.")


class Resume(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db, self.saves = self.folder / "shop.db", self.folder / "saves.db"
        database.create(self.db)
        self.sql("INSERT INTO emails VALUES (?,?,?)", (EMAIL, "binh@example.com", BODY))

    def sql(self, text, values=()):
        with database.connect(self.db) as db, db:
            return db.execute(text, values).fetchall()

    def run_mail(self, *replies, cut_at=None):
        """cut_at: mất điện đúng lúc gọi model lần thứ mấy."""
        def before_reply(n):
            if n == cut_at:
                raise PowerCut
        model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before_reply)
        traces = self.folder / f"traces-{len(list(self.folder.glob('traces-*')))}"
        try:
            result = handle_saved(self.db, EMAIL, model, self.saves, trace_folder=traces)
        except* PowerCut:  # thư viện async gói lỗi vào một nhóm lỗi
            result = None
        [path] = traces.glob("*.jsonl")
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        found = next(e["found"] for e in events if e["type"] == "checkpoint")
        return result, model, found, [e["name"] for e in events if e["type"] == "tool"]

    def test_continues_without_repeating_the_first_steps(self):
        self.assertIsNone(self.run_mail(LOOK, REFUND, cut_at=2)[0])
        result, model, found, tools = self.run_mail(REFUND, DONE)
        self.assertEqual((found, tools, result["answer"]), ("same", ["propose_refund"], DONE.text))
        self.assertEqual(len(model.limits), 2)  # không hỏi lại model lượt đầu

    def test_changed_price_starts_over(self):
        self.run_mail(LOOK, REFUND, cut_at=2)
        self.sql("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")
        result, model, found, tools = self.run_mail(LOOK, KEEP)
        self.assertEqual((found, tools, result["answer"]), ("changed", ["check_sale", "get_order"], KEEP.text))
        self.assertNotIn("20.0", model.calls[1]["last_message"] + model.calls[0]["last_message"])
        self.assertEqual(self.sql("SELECT count(*) FROM proposals"), [(0,)])

    def test_finished_email_returns_the_same_letter(self):
        self.run_mail(LOOK, REFUND, DONE)
        result, model, found, tools = self.run_mail(KEEP)
        self.assertEqual((found, tools, result["answer"], model.limits), ("finished", [], DONE.text, []))

    def test_new_email_has_no_checkpoint(self):
        self.assertEqual(self.run_mail(DONE)[2], "none")

    def test_power_cut_before_the_first_reply(self):
        self.run_mail(DONE, cut_at=1)
        self.assertEqual(self.run_mail(DONE)[0]["answer"], DONE.text)

    def test_power_cut_right_after_the_proposal(self):
        """Đề xuất đã có trong database. Chạy lại không được sinh ra đề xuất thứ hai."""
        self.run_mail(LOOK, REFUND, DONE, cut_at=3)
        self.assertEqual(self.sql("SELECT count(*) FROM proposals"), [(1,)])
        _, _, found, _ = self.run_mail(LOOK, REFUND, DONE)
        print("\nmất điện ngay sau khi tạo đề xuất:", found)
        self.assertEqual(self.sql("SELECT proposal_id, amount_cents FROM proposals"), [("P-001", 3500)])


if __name__ == "__main__":
    unittest.main()
