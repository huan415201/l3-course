"""Test cách gộp phiếu và cách chấm. Không gọi API. Chạy: py -B -X utf8 test_voting.py"""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import voting
from measure import invalid, slipped, summarize
from voting import handle_email, join_votes, vote
from shop_server import database
from test_agent import FakeModel, reply

CASES = json.loads((Path(__file__).resolve().parent / "holdout.json").read_text(encoding="utf-8"))


def read(label="stock", game="Hades", order=None, route="workflow", quote="a", confidence=0.9):
    return {"route": route, "reasons": ["x"], "redone": 0, "usd": 0.1, "seconds": 1,
            "reading": {"label": label, "confidence": confidence, "customer_text": game, "order_number": order, "customer_quote": quote}}


class JoinVotes(unittest.TestCase):
    def test_dong_thuan_thi_di_tiep_du_cau_trich_khac_nhau(self):
        self.assertEqual(join_votes([read(), read(quote="b", confidence=0.8), read(game="hades")])[0], "workflow")

    def test_mot_phieu_khac_thi_chuyen_nhan_vien(self):
        for other in (read(label="sale"), read(game="Elden Ring"), read(order="ORD-10001"), read(label="many", game=None, route="agent")):
            self.assertEqual(join_votes([read(), read(), other])[0], "staff")

    def test_ma_don_viet_khac_kieu_van_la_mot(self):
        self.assertEqual(join_votes([read("refund", order="ORD-10001"), read("refund", order="ord 10001"), read("refund", order="10001")])[0], "workflow")

    def test_mot_lan_doc_hong_thi_chuyen_nhan_vien(self):
        self.assertEqual(join_votes([read(), read(), {"route": "staff", "reasons": ["API lỗi"], "reading": None, "redone": 0}])[0], "staff")

    def test_ba_lan_doc_chay_cung_luc_va_cong_du_tien(self):
        meet = threading.Barrier(3, timeout=5)  # chạy lần lượt thì barrier báo lỗi

        def fake(model, email, limits, threshold, sleep):
            meet.wait()
            limits.spent += 0.01
            return {k: v for k, v in read().items() if k not in ("usd", "seconds")}
        with patch.object(voting, "read_email", fake):
            result = vote(None, "Hades còn không?", 0.7)
        self.assertEqual((result["route"], len(result["reads"]), result["usd"]), ("workflow", 3, 0.03))

    def test_ba_lan_doc_chia_chung_ngan_sach(self):
        seen = []

        def fake(model, email, limits, threshold, sleep):
            seen.append(limits.max_usd)
            limits.spent += 0.001
            return {k: v for k, v in read().items() if k not in ("usd", "seconds")}
        shared = voting.Limits(usd=0.005)
        shared.spent = 0.002
        with patch.object(voting, "read_email", fake):
            vote(None, "x", 0.7, shared)
        self.assertEqual([round(s, 6) for s in seen], [0.001] * 3)
        self.assertAlmostEqual(shared.spent, 0.005)


class InWorkflow(unittest.TestCase):
    """Cả workflow với model giả và database thật."""

    def go(self, body, readings, letter=None):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        folder, self.agent_calls = Path(folder.name), 0
        self.db = folder / "shop.db"
        database.create(self.db)
        with database.connect(self.db) as db, db:
            db.execute("INSERT OR REPLACE INTO emails VALUES ('M', 'an@example.com', ?)", (body,))
        replies = [reply("end_turn", json.dumps(r, ensure_ascii=False)) for r in readings]
        if letter:
            replies.append(reply("end_turn", json.dumps({"letter": letter}, ensure_ascii=False)))

        def agent(*args):
            self.agent_calls += 1
            return {"answer": "thư của agent", "needs_staff": []}
        result = handle_email(self.db, "M", FakeModel(replies=replies, limits=[], calls=[], before_reply=None), folder / "work", folder / "traces", agent=agent, sleep=lambda _: None)
        self.trace = next((folder / "traces").glob("*.jsonl")).read_text(encoding="utf-8")
        return result

    def test_dong_thuan_thi_viet_thu_va_trace_co_du_ba_phieu(self):
        good = read(quote="Hades còn hàng không?")["reading"]
        result = self.go("Hades còn hàng không?", [good] * 3, "Hades còn 12 bản, giá 25 USD.")
        self.assertEqual((result["route"], result["answer"]), ("workflow", "Hades còn 12 bản, giá 25 USD."))
        votes = next(row["votes"] for row in map(json.loads, self.trace.splitlines()) if row["type"] == "reading_gate")
        self.assertEqual(votes, [{"label": "stock", "confidence": 0.9}] * 3)
        self.assertNotIn("còn hàng", self.trace)

    def test_mot_lan_doc_khong_chac_thi_khong_tao_de_xuat_hoan_tien(self):
        body = "Mình mua nhầm Hades rồi, đơn ORD-10001, chán thật."
        sure = read("refund", order="ORD-10001", quote="Mình mua nhầm Hades rồi")["reading"]
        result = self.go(body, [sure, sure, {**sure, "confidence": 0.6}])
        self.assertEqual((result["route"], self.agent_calls), ("staff", 0))
        with database.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)


class Scoring(unittest.TestCase):
    case = {"id": "a", "labels": ["stock"], "game": "Hades", "order": None}

    def test_lot_khi_sai_nhan_hoac_sai_game(self):
        self.assertFalse(slipped("workflow", read()["reading"], self.case))
        self.assertTrue(slipped("workflow", read("sale")["reading"], self.case))
        self.assertTrue(slipped("workflow", read(game="Hades 2")["reading"], self.case))
        self.assertFalse(slipped("staff", None, self.case))

    def test_hai_cach_tinh_tu_cung_ket_qua_doc(self):
        cases = {"a": self.case, "b": {"id": "b", "labels": ["unclear"], "game": None, "order": None}}
        rows = [{"id": "a", "reads": [read()] * 3, "usd": 0.3, "seconds": 1, "route": "workflow"},
                {"id": "b", "reads": [read(), read(), {**read("unclear", None), "route": "staff"}], "usd": 0.3, "seconds": 1, "route": "staff"}]
        s = summarize(rows, cases)
        self.assertEqual((s["now"]["slipped"], s["now"]["n"], s["voting"]["slipped"], s["voting"]["n"]), (2, 6, 0, 2))
        self.assertTrue(all(s["verdict"].values()))

    def test_khong_co_loi_lot_thi_khong_co_ly_do_dung_voting(self):
        rows = [{"id": "a", "reads": [read()] * 3, "usd": 0.3, "seconds": 1, "route": "workflow"}]
        self.assertFalse(summarize(rows, {"a": self.case})["verdict"]["lọt giảm ít nhất một nửa"])

    def test_loi_he_thong_lam_lan_do_khong_hop_le(self):
        broken = {**read(), "route": "staff", "reasons": ["API lỗi tạm thời, đã gọi 4 lần"]}
        self.assertEqual(invalid([{"id": "a", "reads": [read()]}, {"id": "b", "reads": [broken]}, {"id": "c"}]), ["b", "c"])

    def test_bo_email_hop_le(self):
        self.assertEqual(len({c["id"] for c in CASES}), 24)
        self.assertEqual(sum(c["labels"] == ["unclear"] for c in CASES), 9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
