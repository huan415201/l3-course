"""Cố ý tạo ra từng lỗi trong failures.md bằng model giả, rồi so với kết quả đã ghi trước. Không gọi API.

Chạy: py -B -X utf8 test_failures.py. Số trong tên test là số dòng của bảng trong failures.md.
"""
import json
import threading
import unittest
from unittest import mock

import anthropic
import httpx
from langchain.agents.middleware import ModelRequest

from budget import CONFIG, Budget, handle_with_budget  # thêm đường dẫn tới các bài trước, nên đứng đầu
from agent import Limits, NeedsStaff
from failures import RULES, Breaker
from test_budget import PaidModel
from test_orchestrator import BODY, EMAIL, FOUR, task
from test_resume import Base

REQUEST = httpx.Request("POST", "http://x")
FOREVER = 99


def lost():
    return anthropic.APIConnectionError(request=REQUEST)


def bad_key():
    return anthropic.AuthenticationError("sai key", response=httpx.Response(401, request=REQUEST), body=None)


def overloaded():
    return anthropic.InternalServerError("quá tải", response=httpx.Response(529, request=REQUEST), body=None)


class BrokenModel(PaidModel):
    """Hỏng ở đúng chỗ được chỉ định. faults: {vai: [hàm tạo lỗi, số lần hỏng]}. Vai: list, letter, hoặc loại việc của worker."""
    faults: dict = {}
    bad_report: str = ""   # loại việc mà worker trả về báo cáo sai dạng
    cut: list = [None, 0]  # [loại việc, số lần câu trả lời của worker đó bị cắt]
    asked: list = []       # vai của từng lần gọi

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        system, last = messages[0].text, messages[-1]
        role = ("list" if system.startswith("Bạn đọc email") else "letter" if "<results>" in last.text
                else json.loads(messages[1].text.splitlines()[1])["need"])
        with self.lock:
            self.asked.append(role)
            fault = self.faults.get(role) or self.faults.get("all")
            broken = bool(fault and fault[1] > 0)
            if broken:
                fault[1] -= 1
        if broken:
            raise fault[0]()
        result = super()._generate(messages, stop, run_manager, **kwargs)
        if role == self.cut[0] and self.cut[1] > 0:
            self.cut[1] -= 1
            result.generations[0].message.response_metadata["stop_reason"] = "max_tokens"
        if role == self.bad_report and last.type == "tool":
            result.generations[0].message.content = "không phải JSON"
        return result


class Failures(Base):
    def setUp(self):
        super().setUp()
        self.time, self.sent = 0, 0
        self.breaker = Breaker(clock=lambda: self.time)

    def handle(self, faults=None, tasks=FOUR, **options):
        self.sent += 1
        email = EMAIL if self.sent == 1 else f"{EMAIL}{self.sent}"
        self.sql("INSERT INTO emails VALUES (?,?,?)", (email, "binh@example.com", BODY))
        start, lock = self.time, threading.Lock()

        def pass_time(seconds):
            with lock:
                self.time += seconds
        self.model = BrokenModel(replies=[], tasks=tasks, seen=[], running=[], asked=[], lock=threading.Lock(), pass_time=pass_time,
                                 faults=faults or {}, **options)
        traces = self.folder / f"traces{self.sent}"
        result = handle_with_budget(self.db, email, self.model, self.saves, self.folder / "progress", traces,
                                    clock=lambda: self.time, sleep=pass_time, breaker=self.breaker)
        self.trace = [json.loads(line) for p in traces.glob("*.jsonl") for line in p.read_text(encoding="utf-8").splitlines()]
        self.retries = [e["agent"] for e in self.trace if e["type"] == "retry"]
        self.waited = self.time - start
        return result

    def failed(self, result):
        return [f["need"] for f in result["failed_tasks"]]

    def test_1_one_worker_loses_the_connection_once(self):
        result = self.handle({"fix": [lost, 1]})
        self.assertEqual((result["status"], self.failed(result)), ("complete", []))
        self.assertEqual(self.retries, ["find_fix"])
        self.assertFalse(any("chạm giới hạn" in n for n in result["needs_staff"]))

    def test_2_one_worker_never_gets_the_connection_back(self):
        result = self.handle({"fix": [lost, FOREVER]})
        self.assertEqual((result["status"], self.failed(result)), ("partial", ["fix"]))
        self.assertIn("Shop chưa kiểm tra được: cách sửa lỗi của Hades", result["answer"])
        self.assertEqual((len(self.retries), self.model.asked.count("fix")), (1, 2))

    def test_3_two_workers_fail_but_the_email_has_one_retry(self):
        result = self.handle({"fix": [lost, 1], "stock": [lost, 1]})
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(self.retries), 1)
        self.assertIn(self.failed(result), (["fix"], ["stock", "sale"]))

    def test_4_bad_key_is_not_retried(self):
        result = self.handle({"all": [bad_key, FOREVER]})
        self.assertEqual((result["status"], self.model.asked, self.retries), ("needs_staff", ["list"], []))
        self.assertIn("gọi lại cũng vô ích", result["needs_staff"][0])

    def test_4b_bad_key_in_one_worker_only_stops_that_worker(self):
        result = self.handle({"fix": [bad_key, FOREVER]})
        self.assertEqual((result["status"], self.failed(result), self.retries), ("partial", ["fix"], []))

    def test_5_bad_report_is_not_retried(self):
        result = self.handle(bad_report="fix")
        self.assertEqual((result["status"], self.failed(result), self.retries), ("partial", ["fix"], []))
        self.assertEqual(result["failed_tasks"][0]["reason"], "báo cáo không đúng dạng")

    def test_6_letter_fails_after_the_retry_is_gone(self):
        result = self.handle({"fix": [lost, 1], "letter": [lost, FOREVER]})
        self.assertEqual((result["status"], self.retries, self.model.asked.count("letter")), ("needs_staff", ["find_fix"], 1))
        self.assertTrue(any("Đã tra được việc 3: sale Elden Ring" in n for n in result["needs_staff"]))

    def test_7_api_down_stops_calls_for_the_next_emails(self):
        asked = []
        for _ in range(5):
            self.assertEqual(self.handle({"all": [lost, FOREVER]})["status"], "needs_staff")
            asked.append(len(self.model.asked))
        self.assertEqual(asked, [2, 1, 0, 0, 0])  # lỗi thứ ba ở email thứ hai, nên email đó cũng không gọi lại
        self.assertEqual(self.waited, 0)

    def test_8_one_trial_call_after_the_rest_then_back_to_normal(self):
        for _ in range(2):
            self.handle({"all": [lost, FOREVER]})
        self.time += RULES["breaker"]["rest_seconds"] - 1
        self.handle()
        self.assertEqual(self.model.asked, [])
        self.time += 1
        self.assertEqual(self.handle()["status"], "complete")
        self.assertEqual(self.breaker.state, "closed")

    def test_overloaded_server_is_retried_too(self):
        self.assertEqual(self.handle({"list": [overloaded, 1]})["status"], "complete")

    def test_waits_as_long_as_the_api_asks(self):
        def busy(seconds):
            return lambda: anthropic.RateLimitError("chậm lại", response=httpx.Response(429, request=REQUEST, headers={"retry-after": seconds}), body=None)
        self.assertEqual(self.handle({"list": [busy("4"), 1]})["status"], "complete")
        self.assertTrue(4 <= self.waited < 5.01)
        result = self.handle({"list": [busy("60"), 1]})  # chờ 60 giây thì quá giờ của email, nên không gọi lại sớm hơn
        self.assertEqual((result["status"], self.model.asked, self.waited), ("needs_staff", ["list"], 0))

    def test_not_found_is_a_result_so_nothing_is_retried(self):
        result = self.handle(tasks=[task("stock", "Game Không Bán"), task("sale", "Elden Ring"), task("fix", "Hades", details="đen màn hình")])
        self.assertEqual((result["status"], self.retries, result["results"][0]["status"]), ("complete", [], "not_found"))

    def test_cut_answer_uses_the_same_retry(self):
        result = self.handle(cut=["fix", 1])
        self.assertEqual((result["status"], self.retries), ("complete", ["find_fix"]))
        result = self.handle({"list": [lost, 1]}, cut=["fix", 1])
        self.assertEqual((result["status"], self.failed(result), self.retries), ("partial", ["fix"], ["lập danh sách"]))

    def test_one_agent_is_told_how_many_retries_are_left(self):
        for faults, left in ((None, 1), ({"list": [lost, 1]}, 0)):
            with self.subTest(left=left), mock.patch("orchestrator.handle_guarded", return_value={"answer": "thư", "needs_staff": []}) as agent:
                self.assertEqual(self.handle(faults, tasks=[task("sale", "Elden Ring")])["route"], "one_agent")
                self.assertEqual(agent.call_args.kwargs["limit_options"]["retries"], left)

    def test_one_agent_gets_only_the_retry_that_is_left(self):
        for used, calls in ((1, 1), (0, 2)):  # lượt đã dùng ở bước lập danh sách -> số lần một agent được gọi
            with self.subTest(used=used):
                run = self.one_agent(used)
                self.assertEqual(run, calls)

    def one_agent(self, used):
        limits, calls = Limits(retries=RULES["retries_per_email"] - used, sleep=lambda _: None), []

        def broken(request):
            calls.append(1)
            raise lost()
        self.assertRaises(NeedsStaff, limits.wrap_model_call, ModelRequest(model=None, messages=[]), broken)
        return len(calls)


class BreakerStates(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.breaker = Breaker({"failures_in_a_row": 3, "rest_seconds": 30}, lambda: self.now)

    def call(self, result):
        allowed = self.breaker.allow()
        if allowed:
            self.breaker.record(result)
        return allowed

    def test_success_starts_the_count_again(self):
        for result in ("failed", "failed", "ok", "failed", "failed"):
            self.call(result)
        self.assertEqual(self.breaker.state, "closed")

    def test_failed_trial_rests_again(self):
        for _ in range(3):
            self.call("failed")
        self.now = 30
        self.assertTrue(self.call("failed"))
        self.assertFalse(self.breaker.allow())
        self.now = 59
        self.assertFalse(self.breaker.allow())
        self.now = 60
        self.assertTrue(self.call("ok"))
        self.assertEqual(self.breaker.state, "closed")

    def test_only_one_trial_at_a_time(self):
        for _ in range(3):
            self.call("failed")
        self.now = 30
        self.assertEqual([self.breaker.allow(), self.breaker.allow()], [True, False])

    def test_interrupted_call_proves_nothing(self):
        for _ in range(5):
            self.call("unknown")
        self.assertEqual(self.breaker.state, "closed")

    def test_timeout_counts_only_when_the_call_had_enough_time(self):
        for spent, failures in ((0, 1), (6, 0)):  # bước lập danh sách có 12 giây
            with self.subTest(spent=spent):
                breaker = Breaker(clock=lambda: 0)
                now = [0]
                budget = Budget(CONFIG, clock=lambda: now[0], sleep=lambda _: None, retries=0, breaker=breaker)
                budget.stage, now[0] = "list", spent

                def hang():
                    raise anthropic.APITimeoutError(request=REQUEST)
                self.assertRaises(Exception, budget.call, "lập danh sách", hang)
                self.assertEqual(breaker.failures, failures)


if __name__ == "__main__":
    unittest.main(argv=["test_failures.py", "-v", "Failures", "BreakerStates"])
