"""Test trace bằng model giả. Không gọi API. Chạy: py -B -X utf8 test_tracing.py"""
import json
import tempfile
import unittest
from pathlib import Path

import anthropic
import httpx
from langchain.tools import tool

from agent import Limits, handle
from test_agent import CUT, DONE, FakeModel, reply
from tracing import Trace

EMAIL = "Mình là An, số 0900000000. Đơn ORD-10001 gồm game nào?"


def ask(name="get_order", number="ORD-10001"):
    return reply("tool_use", tool_calls=[{"name": name, "args": {"order_number": number}, "id": "t1"}])


class Tracing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_with(self, *replies, before_reply=None, broken=False):
        @tool
        def get_order(order_number: str) -> str:
            """Xem đơn."""
            if broken:
                raise RuntimeError("hỏng ở đơn của An")
            return "Hades, 20 USD"

        model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before_reply)
        with Trace("MAIL-3", self.folder) as trace:
            handle(EMAIL, model, 100, tools=[get_order], trace=trace, limits=Limits(sleep=lambda _: None))

    def saved(self):
        [path] = self.folder.glob("*.jsonl")
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def test_steps_are_saved_in_order(self):
        self.run_with(ask(), DONE)
        events = self.saved()
        self.assertEqual([e["type"] for e in events], ["start", "model", "tool", "model", "end"])
        self.assertEqual([e["step"] for e in events], [1, 2, 3, 4, 5])
        self.assertEqual(len({e["run"] for e in events}), 1)
        self.assertEqual((events[0]["email_id"], events[2]["status"], events[-1]["result"]), ("MAIL-3", "success", "answer"))

    def test_nothing_from_the_customer_is_saved(self):
        self.run_with(ask(), ask(number="ORD-10002"), ask(name="gui thu cho An"), DONE)
        text = json.dumps(self.saved(), ensure_ascii=False)
        for secret in ("0900000000", "An", "ORD-", "Hades", DONE.text, "gui thu"):
            self.assertNotIn(secret, text)

    def test_blocked_call_says_which_rule(self):
        self.run_with(ask(number="ORD-10002"), ask(), ask(), ask(), DONE)
        tools = [(e["status"], e.get("blocked_by")) for e in self.saved() if e["type"] == "tool"]
        self.assertEqual(tools, [("blocked", "order_not_in_email"), ("success", None), ("success", None), ("blocked", "tool_limit")])

    def test_every_retry_is_a_step(self):
        self.run_with(CUT, DONE)
        self.assertEqual([(e["stop_reason"], e["max_tokens"]) for e in self.saved() if e["type"] == "model"],
                         [("max_tokens", 100), ("end_turn", 200)])

    def test_api_error_is_a_step(self):
        def fail_once(n):
            if n == 1:
                raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
        self.run_with(DONE, DONE, before_reply=fail_once)
        self.assertEqual([e.get("error") for e in self.saved() if e["type"] == "model"], ["APIConnectionError", None])

    def test_reason_for_staff_is_saved(self):
        self.run_with(reply("refusal"))
        end = self.saved()[-1]
        self.assertEqual(end["result"], "needs_staff")
        self.assertIn("từ chối", end["reasons"][0])

    def test_crash_still_has_a_last_line(self):
        with self.assertRaises(RuntimeError):
            self.run_with(ask(), DONE, broken=True)
        events = self.saved()
        self.assertEqual((events[-2]["status"], events[-1]["result"], events[-1]["reasons"]), ("crash", "crash", ["RuntimeError"]))
        self.assertNotIn("An", json.dumps(events, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
