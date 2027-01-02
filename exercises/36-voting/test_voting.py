"""Test cách gộp phiếu và cách chấm. Không gọi API. Chạy: py -B -X utf8 test_voting.py"""
import json
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import voting
from measure import invalid, slipped, summarize
from voting import join_votes, vote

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

        def fake(model, email, limits, threshold):
            meet.wait()
            limits.spent += 0.01
            return {k: v for k, v in read().items() if k not in ("usd", "seconds")}
        with patch.object(voting, "read_email", fake):
            result = vote(None, "Hades còn không?", 0.7)
        self.assertEqual((result["route"], len(result["reads"]), result["usd"]), ("workflow", 3, 0.03))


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
