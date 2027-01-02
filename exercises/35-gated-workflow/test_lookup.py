"""Test bước tra cứu và Gate 2 với database thật trong thư mục tạm. Không gọi API. Chạy: py -B -X utf8 test_lookup.py"""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lookup
from lookup import database, gate_lookup, look_up


class Lookup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db, self.waits = Path(folder.name) / "shop.db", []
        database.create(self.db)

    def go(self, label, body, text=None, order=None, sender="an@example.com"):
        with database.connect(self.db) as db, db:
            db.execute("INSERT OR REPLACE INTO emails VALUES ('M', ?, ?)", (sender, body))
        reading = {"label": label, "confidence": 0.9, "order_number": order, "customer_text": text, "customer_quote": body}
        return look_up(reading, self.db, "M", 0.8, sleep=self.waits.append)

    def proposals(self):
        with database.connect(self.db) as db:
            return database.load_proposals(db)

    def test_hoi_ton_kho_thi_co_ca_gia(self):
        result = self.go("stock", "Doom Eternal còn không?", "Doom Eternal")
        self.assertEqual(result["content"], [{"name": "Doom Eternal", "stock": 7, "regular_price_usd": 40.0, "sale_price_usd": 20.0}])

    def test_ten_gan_dung_thi_hoi_lai_va_khong_co_gia(self):
        result = self.go("stock", "Hadess còn không?", "Hadess")
        self.assertEqual((result["status"], result["match"], result["suggestions"]), ("ask_customer", "guess", ["Hades"]))
        self.assertNotIn("content", result)

    def test_khong_co_game_thi_la_not_found(self):
        self.assertEqual(self.go("stock", "Sky Garden còn không?", "Sky Garden")["status"], "not_found")

    def test_qua_nhieu_game_khop_thi_hoi_lai(self):
        self.assertEqual(self.go("stock", "Mario còn không?", "Mario")["status"], "ask_customer")

    def test_khach_khong_ghi_ten_game(self):
        self.assertEqual(self.go("stock", "Game đó còn không?")["status"], "ask_customer")

    def test_hoan_mot_game_thi_co_de_xuat(self):
        result = self.go("refund", "Mình muốn trả Hades", "Hades", "ord 10001")
        self.assertEqual(result["content"], [{"order_number": "ORD-10001", "products": ["Hades"], "amount_usd": 25.0}])

    def test_hoan_ca_don(self):
        result = self.go("refund", "Mình muốn hoàn tiền cả đơn", None, "ORD-10001")
        self.assertEqual(result["content"][0]["amount_usd"], 60.0)

    def test_hoan_tien_voi_ten_gan_dung_thi_khong_tao_de_xuat(self):
        result = self.go("refund", "Mình muốn trả Hadess", "Hadess", "ORD-10001")
        self.assertEqual((result["status"], self.proposals()), ("ask_customer", {}))

    def test_hoan_tien_thieu_thong_tin_thi_hoi_lai(self):
        self.assertEqual(self.go("refund", "Mình muốn trả Hades", "Hades")["status"], "ask_customer")
        self.assertEqual(self.go("refund", "Mình muốn hoàn tiền", None, "ORD-10001")["status"], "ask_customer")
        self.assertEqual(self.go("refund", "Mình muốn trả Elden Ring", "Elden Ring", "ORD-10001")["status"], "ask_customer")

    def test_tra_nhieu_game_ma_khong_noi_ca_don_thi_giao_cho_agent(self):
        self.assertEqual(self.go("refund", "Mình muốn trả Hades với Zelda", None, "ORD-10001")["status"], "agent")
        self.assertEqual(self.proposals(), {})

    def test_vua_noi_ca_don_vua_neu_mot_game_thi_khong_tu_chon(self):
        self.assertEqual(self.go("refund", "Trả cả đơn giúp mình, Hades chán quá", "Hades", "ORD-10001")["status"], "agent")
        self.assertEqual(self.proposals(), {})

    def test_don_cua_nguoi_khac_va_don_khong_ton_tai_tra_loi_giong_nhau(self):
        other = self.go("refund", "Trả Hades", "Hades", "ORD-10002")
        missing = self.go("refund", "Trả Hades", "Hades", "ORD-99999")
        self.assertEqual(other["note"].replace("10002", ""), missing["note"].replace("99999", ""))

    def test_don_da_hoan_thi_tu_choi(self):
        self.assertEqual(self.go("refund", "Trả Elden Ring", "Elden Ring", "ORD-10002", "chi@example.com")["status"], "refused")

    def test_chay_lai_thi_khong_tao_de_xuat_trung(self):
        first, second = (self.go("refund", "Mình muốn trả Hades", "Hades", "ORD-10001") for _ in range(2))
        self.assertEqual((first, len(self.proposals())), (second, 1))

    def test_database_ban_thi_goi_lai_roi_chuyen_nhan_vien(self):
        busy = sqlite3.OperationalError("database is locked")
        busy.sqlite_errorcode = sqlite3.SQLITE_BUSY
        with patch.dict(lookup.STEPS, stock=unittest.mock.Mock(side_effect=busy)):
            result = self.go("stock", "Hades còn không?", "Hades")
        self.assertEqual((result["status"], len(self.waits)), ("staff", 3))
        self.assertTrue(self.waits[0] < self.waits[1] < self.waits[2])

    def test_database_hong_han_thi_khong_goi_lai_va_khong_bao_la_khong_co(self):
        with patch.dict(lookup.STEPS, stock=unittest.mock.Mock(side_effect=sqlite3.DatabaseError("hỏng"))):
            result = self.go("stock", "Hades còn không?", "Hades")
        self.assertEqual((result["status"], self.waits), ("staff", []))

    def test_gate_chan_ket_qua_doan_ma_van_kem_gia(self):
        self.assertTrue(gate_lookup({"status": "found", "match": "guess", "content": [{"name": "Hades"}]}))
        self.assertTrue(gate_lookup({"status": "ask_customer", "match": "guess", "note": "x", "content": [{"stock": 1}]}))
        self.assertTrue(gate_lookup({"status": "found", "match": "exact", "content": []}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
