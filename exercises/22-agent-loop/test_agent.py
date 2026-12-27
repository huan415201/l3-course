"""Test vòng lặp bằng model giả: không gọi API, không tốn tiền. Chạy: py -B -X utf8 test_agent.py"""
import unittest

from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent import MAX_LENGTH_RETRIES, handle


class FakeModel(BaseChatModel):
    """Trả lần lượt từng câu trả lời đã soạn sẵn và ghi lại max_tokens nhận được."""
    replies: list
    limits: list = []

    @property
    def _llm_type(self):
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self.bind(**kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.limits.append(kwargs["max_tokens"])
        return ChatResult(generations=[ChatGeneration(message=self.replies[len(self.limits) - 1])])


def reply(stop_reason, text="", tool_calls=(), **metadata):
    return AIMessage(content=text, tool_calls=list(tool_calls), response_metadata={"stop_reason": stop_reason, **metadata})


CALL = {"name": "get_order", "args": {"order_number": "ORD-10001"}, "id": "t1"}
CUT = reply("max_tokens", "Đơn của bạn gồm Hades và")
DONE = reply("end_turn", "Đơn của bạn gồm Hades và Zelda.")


class Truncation(unittest.TestCase):
    def test_finished_letter_needs_no_retry(self):
        model = FakeModel(replies=[reply("tool_use", tool_calls=[CALL]), DONE], limits=[])
        self.assertEqual(handle("x", model, 100), {"answer": DONE.text, "needs_staff": []})
        self.assertEqual(model.limits, [100, 100])

    def test_cut_letter_is_retried_with_double_limit(self):
        model = FakeModel(replies=[CUT, CUT, DONE], limits=[])
        self.assertEqual(handle("x", model, 100)["answer"], DONE.text)
        self.assertEqual(model.limits, [100, 200, 400])

    def test_third_retry_can_still_succeed(self):
        model = FakeModel(replies=[CUT] * MAX_LENGTH_RETRIES + [DONE], limits=[])
        self.assertEqual(handle("x", model, 100)["answer"], DONE.text)

    def test_stops_after_three_retries_and_asks_staff(self):
        model = FakeModel(replies=[CUT] * 10, limits=[])
        result = handle("x", model, 100)
        self.assertEqual(model.limits, [100, 200, 400, 800])  # 1 lần đầu + 3 lần gọi lại, không có lần thứ 5
        self.assertIsNone(result["answer"])
        self.assertEqual(len(result["needs_staff"]), 1)

    def test_cut_tool_call_never_runs(self):
        ran = []

        @tool
        def get_order(order_number: str) -> str:
            """Xem đơn."""
            ran.append(order_number)
            return "ok"

        model = FakeModel(replies=[reply("max_tokens", tool_calls=[CALL])] * 10, limits=[])
        self.assertIsNone(handle("x", model, 100, tools=[get_order])["answer"])
        self.assertEqual(ran, [])


class Refusal(unittest.TestCase):
    def test_refusal_goes_to_staff_without_retry(self):
        model = FakeModel(replies=[reply("refusal", stop_details={"type": "refusal", "category": "cyber"}), DONE], limits=[])
        result = handle("x", model, 100)
        self.assertEqual(len(model.limits), 1)
        self.assertIsNone(result["answer"])
        self.assertIn("cyber", result["needs_staff"][0])

    def test_refusal_without_category(self):
        for details in (None, {"type": "refusal", "category": None}):
            model = FakeModel(replies=[reply("refusal", stop_details=details)], limits=[])
            self.assertIn("không rõ", handle("x", model, 100)["needs_staff"][0])

    def test_partial_text_before_refusal_is_not_used(self):
        model = FakeModel(replies=[reply("refusal", "Chào bạn, để")], limits=[])
        self.assertIsNone(handle("x", model, 100)["answer"])

    def test_refusal_after_a_tool_call(self):
        model = FakeModel(replies=[reply("tool_use", tool_calls=[CALL]), reply("refusal")], limits=[])
        self.assertIsNone(handle("x", model, 100)["answer"])


class Unknown(unittest.TestCase):
    def test_unknown_reason_is_tried_once_more(self):
        model = FakeModel(replies=[reply("pause_turn", "Đang tìm"), DONE], limits=[])
        self.assertEqual(handle("x", model, 100)["answer"], DONE.text)
        self.assertEqual(model.limits, [100, 100])  # không tăng token, vì nguyên nhân không phải hết chỗ

    def test_still_unknown_goes_to_staff_with_the_value(self):
        for reason in ("pause_turn", "model_context_window_exceeded", "gia_tri_moi", None):
            model = FakeModel(replies=[reply(reason, "Trông như đã xong.")] * 5, limits=[])
            result = handle("x", model, 100)
            self.assertEqual(len(model.limits), 2)
            self.assertIsNone(result["answer"])
            self.assertIn(str(reason), result["needs_staff"][0])

    def test_mixed_reasons_still_stop(self):
        model = FakeModel(replies=[CUT, reply("pause_turn"), CUT, CUT, CUT, DONE], limits=[])
        self.assertIsNone(handle("x", model, 100)["answer"])
        self.assertEqual(len(model.limits), 5)  # nhiều nhất: 1 lần đầu + 3 lần bị cắt + 1 lần lạ

    def test_empty_letter_is_not_success(self):
        model = FakeModel(replies=[reply("end_turn", " ")], limits=[])
        self.assertIsNone(handle("x", model, 100)["answer"])


if __name__ == "__main__":
    unittest.main()
