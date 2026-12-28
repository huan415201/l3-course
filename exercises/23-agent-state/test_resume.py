"""Test lưu và chạy tiếp bằng model giả và MCP server thật của bài 21. Không gọi API. Chạy: py -B -X utf8 test_resume.py"""
import json
import tempfile
import unittest
from pathlib import Path

from planning import DoneWhen, Plan, Step
from resume import MAX_STARTS, handle_saved
from shop_server import SecureShop, database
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


def no_plan(model, email, timeout):
    return Plan(steps=[]), {}


def step(tool, order=None, products=(), task="việc"):
    return Step(task=task, done_when=DoneWhen(tool=tool, order_number=order, products=list(products)))


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db, self.saves = self.folder / "shop.db", self.folder / "saves.db"
        self.now = 0  # đồng hồ giả
        database.create(self.db)
        self.sql("INSERT INTO emails VALUES (?,?,?)", (EMAIL, "binh@example.com", BODY))

    def sql(self, text, values=()):
        with database.connect(self.db) as db, db:
            return db.execute(text, values).fetchall()

    def run_mail(self, *replies, cut_at=None, planner=no_plan, tick=0, **limit_options):
        """cut_at: mất điện đúng lúc gọi model lần thứ mấy."""
        def before_reply(n):
            self.now += tick
            if n == cut_at:
                raise PowerCut
        model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before_reply)
        traces = self.folder / f"traces-{len(list(self.folder.glob('traces-*')))}"
        try:
            result = handle_saved(self.db, EMAIL, model, self.saves, trace_folder=traces, planner=planner,
                                  limit_options={"clock": lambda: self.now, **limit_options})
        except* PowerCut:  # thư viện async gói lỗi vào một nhóm lỗi
            result = None
        [path] = traces.glob("*.jsonl")
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        found = next(e["found"] for e in events if e["type"] == "checkpoint")
        return result, model, found, [e["name"] for e in events if e["type"] == "tool"]


class Resume(Base):
    def test_continues_without_repeating_the_first_steps(self):
        self.assertIsNone(self.run_mail(LOOK, REFUND, cut_at=2)[0])
        result, model, found, tools = self.run_mail(REFUND, DONE)
        self.assertEqual((found, tools, result["answer"]), ("same", ["propose_refund"], DONE.text))
        self.assertEqual(len(model.limits), 2)  # không hỏi lại model lượt đầu

    def test_changed_price_starts_over(self):
        self.run_mail(LOOK, REFUND, cut_at=2)
        self.sql("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")
        result, model, found, tools = self.run_mail(LOOK, KEEP)
        self.assertEqual((found, sorted(tools), result["answer"]), ("changed", ["check_sale", "get_order"], KEEP.text))  # hai tool chạy song song, cái nào xong trước cũng được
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

    def test_after_the_proposal_it_only_writes_the_letter(self):
        """Đề xuất đã có, chỉ thiếu thư. Giá đổi trong lúc máy tắt cũng không làm lại từ đầu."""
        self.run_mail(LOOK, REFUND, DONE, cut_at=3)
        self.sql("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")
        result, model, found, tools = self.run_mail(DONE)
        self.assertEqual((found, tools, result["answer"], len(model.limits)), ("acted", [], DONE.text, 1))
        self.assertEqual(len(result["needs_staff"]), 1)
        self.assertIn("check_sale", result["needs_staff"][0])
        self.assertNotIn("get_order", result["needs_staff"][0])  # đơn chỉ khác vì có đề xuất do chính agent tạo
        self.assertEqual(self.run_mail()[0], result)  # chạy lại lần nữa vẫn còn thư cũ và cảnh báo

    def test_no_warning_when_nothing_changed(self):
        self.run_mail(LOOK, REFUND, DONE, cut_at=3)
        self.assertEqual(self.run_mail(DONE)[0], {"answer": DONE.text, "needs_staff": []})

    def test_failed_proposal_does_not_count_as_done(self):
        bad = ask(("propose_refund", {"order_number": "ORD-10003", "products": ["Hades"], "pending_proposal_id": None, "customer_quote": "x"}))
        self.run_mail(LOOK, bad, DONE, cut_at=3)
        self.assertEqual(self.run_mail(DONE)[2], "same")

    def test_power_cut_between_the_proposal_and_its_checkpoint(self):
        """Khe hở của việc ghi sau: đề xuất đã có nhưng checkpoint chưa biết. Làm lại từ đầu, vẫn chỉ có một đề xuất."""
        self.run_mail(LOOK, REFUND, cut_at=2)
        SecureShop(self.db, EMAIL).run("propose_refund", REFUND.tool_calls[0]["args"])
        self.assertEqual(self.run_mail(LOOK, REFUND, DONE)[2], "changed")
        self.assertEqual(self.sql("SELECT proposal_id, amount_cents FROM proposals"), [("P-001", 3500)])


    def test_crash_loop_ends_with_staff(self):
        for _ in range(MAX_STARTS):
            self.assertIsNone(self.run_mail(DONE, cut_at=1)[0])
        result, model, *_ = self.run_mail(DONE)
        self.assertIsNone(result["answer"])
        self.assertIn("bật lại quá", result["needs_staff"][0])
        self.assertEqual(model.limits, [])  # không gọi model nữa
        self.assertIn("ORD-10003", result["staff_note"])

    def test_finished_email_can_be_opened_many_times(self):
        self.run_mail(DONE)
        for _ in range(MAX_STARTS + 1):
            self.assertEqual(self.run_mail()[0]["answer"], DONE.text)

    def test_money_is_counted_across_runs(self):
        look = LOOK.model_copy(update={"usage_metadata": {"input_tokens": 60_000, "output_tokens": 0, "total_tokens": 60_000}})  # 0,006 USD
        self.run_mail(look, REFUND, cut_at=2, usd=0.01)
        result, model, *_ = self.run_mail(REFUND, DONE, usd=0.005)
        self.assertEqual((result["answer"], model.limits), (None, []))
        self.assertIn("ngân sách", result["needs_staff"][0])

    def test_only_running_time_counts(self):
        self.run_mail(LOOK, REFUND, cut_at=2, tick=4)  # đã lưu 4 giây ở lượt đầu
        self.now += 2 * 24 * 3600  # máy tắt hai ngày
        self.assertEqual(self.run_mail(REFUND, DONE, tick=4)[0]["answer"], DONE.text)

    def test_running_time_adds_up(self):
        self.run_mail(LOOK, REFUND, cut_at=2, tick=11)
        result, *_ = self.run_mail(REFUND, DONE, tick=11)
        self.assertIn("20 giây", result["needs_staff"][0])

    def test_tool_calls_add_up(self):
        two = ask(*[("get_order", {"order_number": "ORD-10003"})] * 2)
        self.run_mail(two, DONE, cut_at=2)
        _, model, *_ = self.run_mail(two, DONE)
        self.assertIn("Chưa chạy", model.calls[-1]["last_message"])


if __name__ == "__main__":
    unittest.main()
