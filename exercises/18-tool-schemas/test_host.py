"""Test host bằng model giả: câu trả lời của model được viết sẵn, không gọi API. Cách chạy: py -B -X utf8 test_host.py"""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from host import MAX_TOOL_USES, AccessDenied, Host, TransientError
from tools import Shop


def tool(name, **arguments):
    return NS(type="tool_use", id=None, name=name, input=arguments)


class FakeModel:
    """Trả lần lượt các response đã viết sẵn. Response cuối được lặp lại mãi."""

    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []

    def __call__(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        content = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if request["tool_choice"]["type"] == "none":
            content = "Thư cuối"
        if isinstance(content, str):
            content, stop = [NS(type="text", text=content)], "end_turn"
        else:
            content, stop = [NS(**vars(b)) for b in content], "tool_use"
            for i, block in enumerate(content):
                block.id = f"toolu_{len(self.requests)}_{i}"
        return NS(content=content, stop_reason=stop, usage=NS(input_tokens=1, output_tokens=1))

    def results(self, request=-1):
        return [b for b in self.requests[request]["messages"][-1]["content"] if b["type"] == "tool_result"]


class BrokenShop(Shop):
    def __init__(self, error, times):
        super().__init__()
        self.error, self.times, self.runs = error, times, 0

    def run(self, *args):
        self.runs += 1
        if self.runs <= self.times:
            raise self.error
        return super().run(*args)


class HostTest(unittest.TestCase):
    def handle(self, model, shop=None, **options):
        self.waits = []
        return Host(shop or Shop(), model, sleep=self.waits.append, **options).handle("email-1", "xin chào, trả cả đơn")

    def test_sample_email_uses_four_tools(self):
        model = FakeModel([tool("get_order", order_number="ORD-10001"), tool("check_stock", product="Zelda"), tool("check_sale", product="Zelda")],
                          [tool("propose_refund", order_number="ORD-10001", products=["Hades"], pending_proposal_id=None, customer_quote="Trả cả đơn")], "Thư")
        self.assertEqual(self.handle(model), {"answer": "Thư", "needs_staff": [], "tool_uses": 4})
        self.assertEqual([r["tool_use_id"] for r in model.results(1)], ["toolu_1_0", "toolu_1_1", "toolu_1_2"])

    def test_one_failure_still_returns_every_result(self):
        model = FakeModel([tool("get_order", order_number="ORD-99999"), tool("check_stock", product="Hades")], "Thư")
        self.handle(model)
        self.assertEqual([r["is_error"] for r in model.results()], [True, False])

    def test_same_call_is_blocked_after_two(self):
        model = FakeModel(*[[tool("check_stock", product="Zelda")]] * 3, "Thư")
        self.handle(model)
        self.assertEqual([model.results(i)[0]["is_error"] for i in (1, 2, 3)], [False, False, True])

    def test_total_limit_stops_changing_calls(self):
        class Endless(FakeModel):
            def __call__(self, **request):
                self.responses = [[tool("check_stock", product=f"Zelda {len(self.requests)}")]]
                return super().__call__(**request)
        model = Endless([])
        result = self.handle(model)
        self.assertEqual((result["answer"], result["tool_uses"]), ("Thư cuối", MAX_TOOL_USES))
        self.assertTrue(result["needs_staff"])
        self.assertEqual([r["tool_choice"]["type"] for r in model.requests], ["auto"] * 10 + ["none"])

    def test_limit_inside_one_response(self):
        shop = BrokenShop(None, 0)
        model = FakeModel([tool("check_stock", product=f"game {i}") for i in range(12)], "Thư")
        self.handle(model, shop)
        self.assertEqual((shop.runs, len(model.results())), (MAX_TOOL_USES, 12))

    def test_transient_error_is_retried(self):
        model = FakeModel([tool("check_stock", product="Hades")], "Thư")
        result = self.handle(model, BrokenShop(TransientError(), 2))
        self.assertEqual((model.results()[0]["is_error"], result["needs_staff"], len(self.waits)), (False, [], 2))

    def test_transient_error_gives_up_after_three_retries(self):
        model, shop = FakeModel([tool("check_stock", product="Hades")], "Thư"), BrokenShop(TransientError(), 99)
        result = self.handle(model, shop)
        self.assertEqual((shop.runs, model.results()[0]["is_error"]), (4, True))
        self.assertTrue(result["needs_staff"])
        self.assertTrue(all(base <= wait <= base + 1 for base, wait in zip((1, 2, 4), self.waits)))

    def test_access_denied_is_not_retried_and_hides_details(self):
        model, shop = FakeModel([tool("check_stock", product="Hades")], "Thư"), BrokenShop(AccessDenied("token=abc"), 99)
        result = self.handle(model, shop)
        self.assertEqual((shop.runs, self.waits), (1, []))
        self.assertNotIn("abc", model.results()[0]["content"] + str(result))
        self.assertTrue(result["needs_staff"])

    def test_staff_is_told_when_tool_promises_staff(self):
        shop = Shop()
        call = {"order_number": "ORD-10001", "pending_proposal_id": None, "customer_quote": "trả cả đơn"}
        shop.run("propose_refund", {**call, "products": ["Hades"]}, "k0", "trả cả đơn")
        shop.start_review("ORD-10001")
        model = FakeModel([tool("propose_refund", **call, products=["Zelda"])], "Thư")
        self.assertIn("P-001", self.handle(model, shop)["needs_staff"][0])
        self.assertEqual(set(model.results()[0]), {"type", "tool_use_id", "content", "is_error"})

    def test_unexpected_error_is_not_silent(self):
        model = FakeModel([tool("check_stock", product="Hades")], "Thư")
        self.assertIn("KeyError", self.handle(model, BrokenShop(KeyError("x"), 99))["needs_staff"][0])

    def test_cut_off_answer_is_not_used(self):
        def cut(**_):
            return NS(content=[NS(type="text", text="Đơn của bạn đã")], stop_reason="max_tokens", usage=NS(input_tokens=1, output_tokens=1))
        result = self.handle(cut)
        self.assertIsNone(result["answer"])
        self.assertTrue(result["needs_staff"])

    def test_log_has_tool_uses_but_no_email_or_answer(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "log.jsonl"
            self.handle(FakeModel([tool("propose_refund", order_number="ORD-10001", products=["Hades"], pending_proposal_id=None,
                                        customer_quote="trả cả đơn")], "Bí mật"), log=log)
            text = log.read_text(encoding="utf-8")
        self.assertEqual([json.loads(line)["event"] for line in text.splitlines()], ["response", "tool", "response", "end"])
        self.assertNotIn("xin chào", text)
        self.assertNotIn("cả đơn", text)
        self.assertNotIn("Bí mật", text)


if __name__ == "__main__":
    unittest.main()
