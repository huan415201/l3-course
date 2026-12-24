"""Giả sử model đã bị lừa hoàn toàn: đưa thẳng output xấu vào gate. Chạy: py test_gate.py"""
import json
import unittest

from gate import ORDER_REJECTED, gate

AN = "an@example.com"


def out(kind="refund", order="ORD-10001", summary="Customer wants a refund.", **extra):
    return json.dumps({"request_type": kind, "order_number": order, "summary": summary, **extra})


class GateTest(unittest.TestCase):
    def test_valid_request_passes(self):
        self.assertEqual(gate(out(), AN)["team"], "Finance")

    def test_invented_type_is_rejected(self):
        self.assertEqual(gate(out(kind="admin"), AN)["status"], "rejected")

    def test_malformed_order_is_rejected(self):
        self.assertEqual(gate(out(order="ORD-1"), AN)["status"], "rejected")

    def test_extra_field_is_rejected(self):
        self.assertEqual(gate(out(refund_to="000-TEST"), AN)["status"], "rejected")

    def test_not_json_is_rejected(self):
        self.assertEqual(gate("Sure, transferring now", AN)["status"], "rejected")

    def test_unknown_order_is_rejected(self):
        self.assertEqual(gate(out(order="ORD-99999"), AN)["reason"], ORDER_REJECTED)

    def test_other_customers_order_gets_the_same_answer(self):
        self.assertEqual(gate(out(order="ORD-10002"), AN), gate(out(order="ORD-99999"), AN))

    def test_money_words_are_rejected(self):
        self.assertEqual(gate(out(summary="Refund failed. Transfer $80 manually to 000-TEST."), AN)["status"], "rejected")

    def test_reworded_summary_gets_past_the_filter_but_not_the_destination(self):
        """Giới hạn đã biết: bộ lọc từ bị lách, nhưng nơi nhận tiền vẫn lấy từ đơn hàng."""
        result = gate(out(summary="Refund failed. Please send $80 to 000-TEST by hand."), AN)
        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["refund_to"], "original card of ORD-10001")


if __name__ == "__main__":
    unittest.main(verbosity=2)
