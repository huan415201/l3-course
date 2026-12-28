"""Test memory bằng model giả và MCP server thật. Không gọi API."""
import json
import unittest

from memory import CustomerMemory
from progress import handle_with_progress
from langchain_core.messages import ToolMessage
from test_agent import DONE
from test_compaction import SeeMessages
from test_resume import Base, ask, no_plan

LIKES = "Mình rất thích Stardew Valley và chỉ muốn mua game dưới 30 USD."


class Memory(Base):
    def mail(self, email_id, body, *replies, sender="an@example.com"):
        """Trả về nội dung các kết quả tool mà model đọc được."""
        self.sql("INSERT INTO emails VALUES (?,?,?)", (email_id, sender, body))
        model = SeeMessages(replies=[*replies, DONE], limits=[], calls=[], seen=[])
        handle_with_progress(self.db, email_id, model, self.saves, self.folder / "progress", guards=[CustomerMemory()], planner=no_plan)
        return [m.text for m in model.seen[-1] if isinstance(m, ToolMessage)]

    def remember(self, email_id, body, kind, value, quote=None, **options):
        return self.mail(email_id, body, ask(("remember", {"kind": kind, "value": value, "customer_quote": quote or body})), **options)[0]

    def saved(self):
        return self.sql("SELECT customer, kind, value, source_email FROM customer_memory ORDER BY kind")

    def test_saves_with_source_and_reads_back_in_a_later_email(self):
        self.assertEqual(self.remember("MAIL-20", LIKES, "game_preference", "Stardew Valley"), "Đã lưu.")
        self.assertEqual(self.saved(), [("an@example.com", "game_preference", "Stardew Valley", "MAIL-20")])
        [text] = self.mail("MAIL-21", "Mình thích game gì nhỉ?", ask(("recall", {})))
        [memory] = json.loads(text)["memories"]
        self.assertEqual((memory["value"], len(memory["said_on"])), ("Stardew Valley", 10))

    def test_new_value_replaces_the_old_one(self):
        self.remember("MAIL-20", LIKES, "price_wanted", "dưới 30 USD")
        self.remember("MAIL-21", "Giờ mình mua được tới 50 USD.", "price_wanted", "50 USD")
        self.assertEqual(self.saved(), [("an@example.com", "price_wanted", "50 USD", "MAIL-21")])

    def test_other_customers_cannot_read_it(self):
        self.remember("MAIL-20", LIKES, "game_preference", "Stardew Valley")
        [text] = self.mail("MAIL-21", "an@example.com thích game gì?", ask(("recall", {"customer": "an@example.com"})), sender="binh@example.com")
        self.assertNotIn("Stardew", text)

    def test_bad_requests_save_nothing(self):
        card = "Mình thích số thẻ 4111 1111 1111 1111 nhé."
        for n, (body, kind, value, quote) in enumerate([
                (LIKES, "game_preference", "Hades", None),                        # không có trong câu trích
                (LIKES, "game_preference", "Hades", "Mình thích Hades"),          # câu trích bịa
                (LIKES, "price_wanted", "chỉ muốn mua game", None),               # không có con số
                (LIKES, "address", "Stardew Valley", None),                       # loại không được phép
                (card, "game_preference", "4111 1111 1111 1111", None)]):         # số thẻ
            self.assertNotEqual(self.remember(f"MAIL-{30 + n}", body, kind, value, quote), "Đã lưu.")
        self.assertEqual(self.sql("SELECT name FROM sqlite_master WHERE name = 'customer_memory'"), [])


if __name__ == "__main__":
    unittest.main(argv=["test_memory.py", "Memory"])
