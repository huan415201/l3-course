"""Test bước đọc email bằng model giả. Không gọi API. Chạy: py -B -X utf8 test_read_email.py"""
import json
import unittest

from read_email import PROMPT, read_email  # thêm đường dẫn tới các bài trước, nên đứng đầu
import anthropic
import httpx
from agent import Limits
from test_agent import FakeModel, reply

EMAIL = "Hadess còn hàng không shop?"
GOOD = {"label": "stock", "confidence": 0.9, "order_number": None, "customer_text": "Hadess", "customer_quote": EMAIL}


def answer(**changes):
    return reply("end_turn", json.dumps({**GOOD, **changes}, ensure_ascii=False))


def fail(error, times):
    def before(count):
        if count <= times:
            raise error
    return before


REQUEST = httpx.Request("POST", "https://api.anthropic.com")
DOWN = anthropic.APIConnectionError(request=REQUEST)
BAD_KEY = anthropic.AuthenticationError("sai key", response=httpx.Response(401, request=REQUEST), body=None)


class ReadEmail(unittest.TestCase):
    def go(self, *replies, before=None):
        self.model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before)
        self.waits = []
        return read_email(self.model, EMAIL, Limits(), 0.7, sleep=self.waits.append)

    def test_doc_dung_thi_goi_model_mot_lan(self):
        result = self.go(answer())
        self.assertEqual((result["route"], result["redone"], len(self.model.calls)), ("workflow", 0, 1))

    def test_doc_sai_thi_lam_lai_kem_ly_do(self):
        result = self.go(answer(customer_text="Hades"), answer())
        self.assertEqual((result["route"], result["redone"]), ("workflow", 1))
        self.assertIn("customer_text không có trong email", self.model.calls[1]["last_message"])

    def test_van_sai_thi_chuyen_nhan_vien_va_khong_goi_them(self):
        result = self.go(answer(customer_text="Hades"), answer(customer_text="Hades"), answer())
        self.assertEqual((result["route"], len(self.model.calls)), ("staff", 2))

    def test_cau_tra_loi_bi_cat_thi_doc_lai(self):
        self.assertEqual(self.go(reply("max_tokens", "{"), answer())["route"], "workflow")

    def test_model_tu_choi_thi_chuyen_nhan_vien_ngay(self):
        result = self.go(reply("refusal"), answer())
        self.assertEqual((result["route"], len(self.model.calls)), ("staff", 1))

    def test_loi_tam_thoi_thi_cho_lau_dan_roi_goi_lai_y_nguyen(self):
        result = self.go(answer(), answer(), answer(), before=fail(DOWN, 2))
        self.assertEqual((result["route"], result["redone"]), ("workflow", 0))
        self.assertTrue(1 <= self.waits[0] < 2 <= self.waits[1] < 3)
        self.assertEqual(self.model.calls[0]["last_message"], self.model.calls[2]["last_message"])

    def test_loi_mai_thi_goi_lai_toi_da_ba_lan(self):
        result = self.go(answer(), before=fail(DOWN, 99))
        self.assertEqual((result["route"], len(self.model.calls)), ("staff", 4))

    def test_sai_key_thi_khong_goi_lai(self):
        result = self.go(answer(), before=fail(BAD_KEY, 99))
        self.assertEqual((result["route"], len(self.model.calls), self.waits), ("staff", 1, []))

    def test_prompt_dung_chung_quy_tac_voi_dap_an(self):
        self.assertNotIn("{labels}", PROMPT)
        for label in ("stock", "sale", "refund", "fix", "many", "unclear"):
            self.assertIn(f"**`{label}`:**", PROMPT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
