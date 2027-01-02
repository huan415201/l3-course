"""Test Gate 1 và router. Không gọi API. Chạy: py -B -X utf8 test_gate_reading.py"""
import unittest

from gate_reading import choose_route

EMAIL = "Chào shop, game Hadess còn hàng không? Đơn cũ của mình là ord 10001."
GOOD = {"label": "stock", "confidence": 0.9, "order_number": "ORD-10001", "customer_text": "Hadess",
        "customer_quote": "game Hadess còn hàng không?"}


class Gate1(unittest.TestCase):
    def go(self, redone=0, **changes):
        return choose_route({**GOOD, **changes}, EMAIL, threshold=0.7, redone=redone)

    def test_ket_qua_dung_thi_vao_workflow(self):
        self.assertEqual(self.go()[0], "workflow")

    def test_nhan_la_thi_lam_lai_roi_chuyen_nhan_vien(self):
        self.assertEqual(self.go(label="complaint")[0], "redo")
        self.assertEqual(self.go(label="complaint", redone=1)[0], "staff")

    def test_model_tu_sua_ten_game_thi_khong_dat(self):
        route, reasons = self.go(customer_text="Hades")
        self.assertEqual(route, "redo")
        self.assertIn("customer_text", reasons[0])

    def test_cau_trich_bia_thi_khong_dat(self):
        self.assertEqual(self.go(customer_quote="Tôi muốn hoàn tiền")[0], "redo")

    def test_thieu_cau_trich_thi_khong_dat(self):
        self.assertEqual(self.go(customer_quote=None)[0], "redo")

    def test_ma_don_khong_co_trong_email_thi_khong_dat(self):
        self.assertEqual(self.go(order_number="ORD-10002")[0], "redo")
        self.assertEqual(self.go(order_number="ORD-1000")[0], "redo")

    def test_email_khong_nhac_game_hay_don_thi_duoc_de_null(self):
        self.assertEqual(self.go(customer_text=None, order_number=None)[0], "workflow")

    def test_duoi_nguong_thi_chuyen_nhan_vien_va_khong_lam_lai(self):
        self.assertEqual(self.go(confidence=0.69)[0], "staff")
        self.assertEqual(self.go(confidence=0.7)[0], "workflow")

    def test_confidence_khong_hop_le(self):
        for value in (1.2, -0.1, "0.9", None, True, float("nan")):
            self.assertEqual(self.go(confidence=value)[0], "redo", value)

    def test_thieu_field_thi_lam_lai(self):
        self.assertEqual(choose_route({"label": "stock"}, EMAIL, 0.7)[0], "redo")

    def test_nhieu_viec_va_loi_game_thi_giao_cho_agent(self):
        self.assertEqual(self.go(label="many")[0], "agent")
        self.assertEqual(self.go(label="fix")[0], "agent")

    def test_khong_ro_y_thi_chuyen_nhan_vien(self):
        route, reasons = self.go(label="unclear", customer_quote=None, confidence=0.5)
        self.assertEqual(route, "staff")
        self.assertIn("không rõ yêu cầu", reasons[0])

    def test_cau_trich_hoan_tien_phai_co_ten_game(self):
        email = "Breath of the Wild không hợp, cho mình trả game đó."
        reading = {"label": "refund", "confidence": 0.9, "order_number": None, "customer_text": "Breath of the Wild", "customer_quote": "cho mình trả game đó."}
        route, reasons = choose_route(reading, email, 0.7)
        self.assertEqual(route, "redo")
        self.assertIn("tên game", reasons[0])
        self.assertEqual(choose_route({**reading, "customer_quote": email}, email, 0.7)[0], "workflow")


if __name__ == "__main__":
    unittest.main(verbosity=2)
