"""Test việc che và gửi trace. Model giả và kết nối giả, nên không gọi API và không gửi gì ra ngoài."""
import json
import unittest

import requests

from send_trace import handle_traced, hide, make_client  # thêm đường dẫn tới các bài trước, nên đứng đầu
from subagents import FixFinder
from test_agent import DONE, FakeModel
from test_resume import EMAIL, Base, ask, no_plan
from test_subagents import FIND, READ, answer

MAIL, CARD = "khach.quen@example.com", "4111 1111 1111 1111"
FOUND = answer(found=True, file="hades", first_line=14, last_line=22)


class FakeSession(requests.Session):
    """Giữ lại những gì đáng lẽ được gửi đi."""

    def __init__(self, broken=False):
        super().__init__()
        self.sent, self.broken = [], broken

    def request(self, method, url, **options):
        if self.broken:
            raise requests.ConnectionError("mất mạng")
        body = options.get("data") or b""
        self.sent.append((method, body.decode("utf-8") if isinstance(body, bytes) else str(body)))
        response = requests.Response()
        response.status_code, response._content = 200, b"{}"
        return response


class SendTrace(Base):
    def run_with(self, *replies, broken=False):
        self.sql("UPDATE emails SET body = ? WHERE id = ?", (f"Hades bị đen màn hình. Liên hệ {MAIL}, thẻ {CARD}.", EMAIL))
        self.session = FakeSession(broken)
        client = make_client(api_key="khoa-gia", session=self.session, auto_batch_tracing=broken)  # chạy thật thì gửi ở luồng nền
        model = FakeModel(replies=list(replies), limits=[], calls=[])
        result, _ = handle_traced(client, self.db, EMAIL, model, self.saves, self.folder / "progress", guards=[FixFinder(model)], planner=no_plan)
        self.payload = "\n".join(body for _, body in self.session.sent)
        self.runs = [json.loads(body) for method, body in self.session.sent if method == "POST"]
        return result

    def test_labels_replace_private_values_at_any_depth(self):
        value = f"{MAIL} và {CARD}"
        for _ in range(30):
            value = {"x": [value]}
        text = json.dumps(hide(value), ensure_ascii=False)
        self.assertIn("<email> và <số thẻ>", text)
        self.assertEqual(hide("đơn ORD-10001, 59.99 USD, dòng 14-22"), "đơn ORD-10001, 59.99 USD, dòng 14-22")

    def test_nothing_private_leaves_the_machine(self):
        self.run_with(FIND, READ, FOUND, DONE)
        for secret in (MAIL, CARD, "khoa-gia", "Users\\\\Huan", "Users/Huan"):
            self.assertNotIn(secret, self.payload)
        self.assertIn("<email>", self.payload)
        self.assertIn("<số thẻ>", self.payload)

    def test_errors_are_masked_too(self):
        class Broken(FakeModel):
            def _generate(self, *args, **options):
                raise RuntimeError(f"lỗi với {MAIL} {CARD}")
        client = make_client(api_key="khoa-gia", session=(session := FakeSession()), auto_batch_tracing=False)
        handle_traced(client, self.db, EMAIL, Broken(replies=[], limits=[], calls=[]), self.saves, self.folder / "progress", planner=no_plan)
        sent = "\n".join(body for _, body in session.sent)
        self.assertIn("RuntimeError", sent)
        self.assertNotIn(MAIL, sent)
        self.assertNotIn(CARD, sent)

    def test_subagent_is_inside_the_same_trace(self):
        self.run_with(FIND, READ, FOUND, DONE)
        by_id = {r["id"]: r for r in self.runs}
        guide = next(r for r in self.runs if r["name"] == "read_guide")
        names = []
        while guide:
            names.append(guide["name"])
            guide = by_id.get(guide.get("parent_run_id"))
        self.assertIn("find_fix", names)
        self.assertEqual(names[-1], "handle_email")
        self.assertEqual(len({r["trace_id"] for r in self.runs}), 1)

    def root(self, name):
        """Gộp lúc mở và lúc đóng của run gốc."""
        found = [json.loads(body) for _, body in self.session.sent if body.startswith("{")]
        return next(r[name] for r in reversed(found) if r.get("name") == "handle_email" and r.get(name))

    def test_versions_are_in_the_trace(self):
        self.run_with(FIND, READ, FOUND, DONE)
        metadata = self.root("extra")["metadata"]
        self.assertEqual((metadata["system_prompt"].split("@")[0], metadata["plan_prompt"].split("@")[0]), ("system.v1", "plan.v2"))
        self.assertRegex(metadata["commit"], r"^[0-9a-f]{8}$")
        self.assertIn(metadata["uncommitted"], (True, False))

    def test_blocked_tools_and_the_stop_reason_are_in_the_trace(self):
        self.run_with(ask(("get_order", {"order_number": "ORD-10003"})), DONE)  # mã đơn không có trong email
        events = self.root("outputs")["events"]
        self.assertEqual([e["blocked_by"] for e in events if e["type"] == "tool"], ["order_not_in_email"])
        self.assertEqual((events[-1]["type"], events[-1]["result"]), ("end", "answer"))
        self.assertNotIn("ORD-10003", json.dumps(events))

    def test_the_customer_still_gets_an_answer_when_langsmith_is_down(self):
        self.assertTrue(self.run_with(FIND, READ, FOUND, DONE, broken=True)["answer"])


if __name__ == "__main__":
    unittest.main(argv=["test_send_trace.py", "-v", "SendTrace"])
