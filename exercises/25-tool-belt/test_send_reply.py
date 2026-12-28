"""Test bước duyệt thư. Không gọi API, không gửi thư thật."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import send_reply
from send_reply import Refused, answer_prompt, ask_to_send, database, outbox

LETTER = {"answer": "Chào bạn, đơn có Hades.", "needs_staff": ["Agent nhắn: kiểm tra key."]}


class SendReply(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db, self.saves = self.folder / "shop.db", self.folder / "saves.db"
        database.create(self.db)

    def ask(self, result=LETTER, email="MAIL-3"):
        return ask_to_send(self.db, self.saves, email, result, self.folder / "traces")

    def answer(self, decision="approved", staff="NV-01", reason="", email="MAIL-3"):
        answer_prompt(self.db, self.saves, email, staff, decision, reason, self.folder / "traces")

    def decisions(self):
        with database.connect(self.db) as db:
            return db.execute("SELECT staff_id, decision, reason FROM reply_decisions").fetchall()

    def test_nothing_is_sent_before_staff_answers(self):
        self.assertEqual(self.ask(), {"letter": LETTER["answer"], "notes": LETTER["needs_staff"]})
        self.assertEqual(outbox(self.db), [])

    def test_approved_letter_is_the_one_staff_saw(self):
        self.ask()
        self.ask({"answer": "Thư khác", "needs_staff": []})  # hỏi lại không đổi được thư đang chờ
        self.answer()
        self.assertEqual((outbox(self.db), self.decisions()), ([("MAIL-3", LETTER["answer"])], [("NV-01", "approved", "")]))

    def test_rejected_letter_is_not_sent(self):
        self.ask()
        self.answer("rejected", reason="sai giá")
        self.assertEqual((outbox(self.db), self.decisions()), ([], [("NV-01", "rejected", "sai giá")]))

    def test_only_one_decision(self):
        self.ask()
        self.answer()
        with self.assertRaises(Refused):
            self.answer("rejected", staff="NV-02", reason="muộn")
        with self.assertRaises(Refused):
            self.ask()
        self.assertEqual((len(outbox(self.db)), len(self.decisions())), (1, 1))

    def test_bad_answers_change_nothing(self):
        with self.assertRaises(Refused):  # chưa có thư nào chờ
            self.answer()
        self.ask()
        for bad in ({"decision": "ok"}, {"staff": " "}, {"decision": "rejected"}):
            with self.assertRaises(Refused):
                self.answer(**bad)
        self.assertEqual(outbox(self.db), [])
        self.answer()  # vẫn trả lời được sau đó

    def test_crash_while_sending_does_not_send_twice_or_change_the_decision(self):
        self.ask()
        real = send_reply.database.now

        def crash():
            raise KeyboardInterrupt
        send_reply.database.now = crash
        try:
            with self.assertRaises(KeyboardInterrupt):
                self.answer()
        finally:
            send_reply.database.now = real
        self.assertEqual(outbox(self.db), [])
        with self.assertRaises(Refused):  # quyết định đầu đã được lưu, nên được làm nốt
            self.answer("rejected", staff="NV-02", reason="khác")
        self.assertEqual((len(outbox(self.db)), self.decisions()), (1, [("NV-01", "approved", "")]))

    def test_no_letter_means_no_prompt(self):
        self.assertIsNone(self.ask({"answer": None, "needs_staff": ["hết giờ"]}))

    def test_log_cannot_be_changed_and_trace_has_no_letter(self):
        self.ask()
        self.answer()
        for text in ("UPDATE reply_decisions SET staff_id = 'x'", "DELETE FROM reply_decisions"):
            with database.connect(self.db) as db, self.assertRaises(sqlite3.IntegrityError):
                db.execute(text)
        text = "".join(p.read_text(encoding="utf-8") for p in sorted((self.folder / "traces").glob("*.jsonl")))
        types = [json.loads(line)["type"] for line in text.splitlines()]
        self.assertEqual(sorted(types), sorted(["start", "approval_prompt", "end", "start", "approval_decision", "end"]))
        self.assertNotIn("Hades", text)


if __name__ == "__main__":
    unittest.main()
