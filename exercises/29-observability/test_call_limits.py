"""Bài kiểm tra cho lỗi mất giới hạn: xem yêu cầu thật sự gửi tới Claude, không xem code định gửi gì.

Chặn ở bước cuối trước khi gửi, nên không gọi API. Xem root-cause.md.
"""
import unittest
from unittest.mock import patch

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

import send_trace  # noqa: F401  (thêm đường dẫn tới các bài trước, nên đứng trước ba dòng dưới)
from agent import MAX_TOKENS
from planning import make_plan
from replan import rewrite_steps

STEP = {"id": 1, "task": "xem giá", "done_when": {"tool": "check_sale", "order_number": None, "products": ["Hades"]}, "status": "todo"}


class Sent(Exception):
    """Ném ra thay cho việc gửi."""


class CallLimits(unittest.TestCase):
    def sent_by(self, call):
        payloads = []

        def stop(model, payload):
            payloads.append(payload)
            raise Sent
        with patch.object(ChatAnthropic, "_create", stop), self.assertRaises(Sent):
            call(ChatAnthropic(model="claude-haiku-5-5", api_key="khoa-gia", max_retries=0))
        return payloads[0]

    def check(self, call):
        payload = self.sent_by(call)
        self.assertLessEqual(payload["max_tokens"], MAX_TOKENS)
        self.assertEqual(payload.get("timeout"), 7)
        self.assertEqual(payload["output_config"]["format"]["type"], "json_schema")  # vẫn phải trả lời đúng cấu trúc

    def test_plan_call_keeps_its_limits(self):
        self.check(lambda model: make_plan(model, "Hades giá bao nhiêu?", 7))

    def test_replan_call_keeps_its_limits(self):
        self.check(lambda model: rewrite_steps(model, "Hades giá bao nhiêu?", [STEP], [HumanMessage("x")], 7))


if __name__ == "__main__":
    unittest.main(argv=["test_call_limits.py", "-v", "CallLimits"])
