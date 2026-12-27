"""Test vòng lặp bằng model giả: không gọi API, không tốn tiền. Chạy: py -B -X utf8 test_agent.py"""
import unittest

import anthropic
import httpx
from langchain.tools import tool
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent import LAST_TURN, MAX_LENGTH_RETRIES, MAX_TOOL_USES, Limits, handle


class FakeModel(BaseChatModel):
    """Trả lần lượt từng câu trả lời đã soạn sẵn và ghi lại max_tokens nhận được."""
    replies: list
    limits: list = []
    calls: list = []       # mọi tham số của từng lần gọi
    before_reply: object = None  # hàm chạy trước mỗi câu trả lời, ví dụ để đồng hồ giả chạy tới

    @property
    def _llm_type(self):
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self.bind(**kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.limits.append(kwargs["max_tokens"])
        self.calls.append({**kwargs, "last_message": messages[-1].text})
        if self.before_reply:
            self.before_reply(len(self.limits))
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


class Clock:
    """Đồng hồ giả, để test giới hạn 15 giây mà không phải chờ thật."""

    def __init__(self):
        self.now, self.waits = 0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


def ask(number, order="ORD-10001"):
    return reply("tool_use", tool_calls=[{"name": "get_order", "args": {"order_number": order}, "id": f"t{number}"}])


def run_with(replies, tick=None):
    clock, ran = Clock(), []

    @tool
    def get_order(order_number: str) -> str:
        """Xem đơn."""
        ran.append(order_number)
        return "ok"

    model = FakeModel(replies=replies, limits=[], calls=[], before_reply=tick and (lambda n: tick(clock, n)))
    result = handle("x", model, 100, tools=[get_order], limits=Limits(clock=clock, sleep=clock.sleep))
    return result, model, ran, clock


class TimeAndSteps(unittest.TestCase):
    def slow(self, seconds):
        def tick(clock, n):
            clock.now += seconds
        return tick

    def test_slow_model_is_stopped_after_15_seconds(self):
        result, model, ran, _ = run_with([ask(n, f"ORD-1000{n}") for n in range(9)], self.slow(6))
        self.assertEqual(len(model.limits), 3)  # hết giờ sau 18 giây, không gọi lần thứ tư
        self.assertIsNone(result["answer"])
        self.assertIn("15 giây", result["needs_staff"][0])

    def test_letter_in_time_is_used(self):
        result, *_ = run_with([ask(1), DONE], self.slow(5))
        self.assertEqual(result, {"answer": DONE.text, "needs_staff": []})

    def test_each_call_only_gets_the_time_left(self):
        _, model, *_ = run_with([ask(1), DONE], self.slow(5))
        self.assertEqual([c["timeout"] for c in model.calls], [15, 10])

    def test_retries_for_cut_letters_also_count(self):
        result, model, *_ = run_with([CUT] * 9, self.slow(8))
        self.assertEqual(len(model.limits), 2)
        self.assertIn("15 giây", result["needs_staff"][0])

    def test_same_call_runs_twice_only(self):
        result, model, ran, _ = run_with([ask(1), ask(2), ask(3), DONE])
        self.assertEqual(len(ran), 2)
        self.assertIn("Chưa chạy", model.calls[-1]["last_message"])
        self.assertEqual(result["answer"], DONE.text)

    def test_tool_cap_forces_a_letter_and_tells_staff(self):
        result, model, ran, _ = run_with([ask(n, f"ORD-{10000 + n}") for n in range(MAX_TOOL_USES)] + [DONE])
        self.assertEqual(len(ran), MAX_TOOL_USES)
        self.assertEqual(model.calls[-1]["tool_choice"], {"type": "none"})
        self.assertEqual(model.calls[-1]["last_message"], LAST_TURN)
        self.assertEqual(result["answer"], DONE.text)
        self.assertEqual(len(result["needs_staff"]), 1)

    def test_too_many_calls_in_one_turn(self):
        many = reply("tool_use", tool_calls=[{"name": "get_order", "args": {"order_number": f"ORD-{10000 + n}"}, "id": f"t{n}"}
                                             for n in range(MAX_TOOL_USES + 3)])
        _, _, ran, _ = run_with([many, DONE])
        self.assertEqual(len(ran), MAX_TOOL_USES)


class ApiErrors(unittest.TestCase):
    request = httpx.Request("POST", "https://example.test")

    def failing(self, times, error):
        def tick(clock, n):
            if n <= times:
                raise error
        return tick

    def status(self, code):
        return anthropic.APIStatusError("lỗi", response=httpx.Response(code, request=self.request), body=None)

    def test_temporary_error_is_retried(self):
        result, model, _, clock = run_with([DONE] * 5, self.failing(2, self.status(529)))
        self.assertEqual(result["answer"], DONE.text)
        self.assertEqual(len(clock.waits), 2)

    def test_gives_up_after_three_retries(self):
        result, model, *_ = run_with([DONE] * 9, self.failing(9, anthropic.APIConnectionError(request=self.request)))
        self.assertEqual(len(model.limits), 4)
        self.assertIsNone(result["answer"])

    def test_wrong_key_is_not_retried(self):
        with self.assertRaises(anthropic.APIStatusError):
            run_with([DONE] * 9, self.failing(9, self.status(401)))


if __name__ == "__main__":
    unittest.main()
