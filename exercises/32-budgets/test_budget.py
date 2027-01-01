"""Test từng giới hạn và fallback bằng model giả. Không gọi API. Chạy: py -B -X utf8 test_budget.py"""
import copy
import json
import threading
import unittest
from types import SimpleNamespace

from langchain.agents.middleware import ModelRequest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from budget import CONFIG, Budget, BudgetRun, JobBudget, handle_with_budget  # thêm đường dẫn tới các bài trước, nên đứng đầu
from test_orchestrator import BODY, EMAIL, FOUR, RoleModel, task
from test_resume import Base
from agent import NeedsStaff
from reader import WorkerStopped


class PaidModel(RoleModel):
    """Model giả có báo số token và làm đồng hồ giả chạy tới. role: list, worker hoặc letter."""
    usage: dict = {}   # role -> (token vào, token ra)
    tick: dict = {}    # role -> số giây
    pass_time: object = None

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        system = messages[0].text
        role = "list" if system.startswith("Bạn đọc email") else "letter" if "<results>" in messages[-1].text else "worker"
        result = super()._generate(messages, stop, run_manager, **kwargs)
        self.pass_time(self.tick.get(role, 0))
        tokens_in, tokens_out = self.usage.get(role, (100, 10))
        message = result.generations[0].message
        message.usage_metadata = {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": tokens_in + tokens_out}
        return result


class Budgets(Base):
    def handle(self, tasks=FOUR, config=None, make_run=BudgetRun, **options):
        self.sql("INSERT INTO emails VALUES (?,?,?)", (EMAIL, "binh@example.com", BODY))

        def pass_time(seconds):
            with lock:
                self.now += seconds
        lock = threading.Lock()
        self.model = PaidModel(replies=[], tasks=tasks, seen=[], running=[], lock=threading.Lock(), pass_time=pass_time, **options)
        result = handle_with_budget(self.db, EMAIL, self.model, self.saves, self.folder / "progress", self.folder / "traces",
                                    config=self.changed(config or {}), clock=lambda: self.now, make_run=make_run)
        self.trace = [json.loads(line) for p in (self.folder / "traces").glob("*.jsonl") for line in p.read_text(encoding="utf-8").splitlines()]
        self.budget = next((e for e in self.trace if e["type"] == "budget"), None)
        return result

    @staticmethod
    def changed(values):
        config = copy.deepcopy(CONFIG)
        for path, value in values.items():
            place, name = path.split(".") if "." in path else (None, path)
            (config[place] if place else config)[name] = value
        return config

    def test_normal_email_is_complete_and_everything_is_counted(self):
        result = self.handle()
        self.assertEqual((result["status"], self.budget["hit"]), ("complete", []))
        models = [e for e in self.trace if e["type"] == "model"]
        self.assertEqual(self.budget["used"]["tokens"], sum(e["input_tokens"] + e["output_tokens"] for e in models))
        self.assertAlmostEqual(self.budget["used"]["usd"], sum(e["usd"] for e in models), places=6)
        self.assertEqual(self.budget["used"]["tool_calls"], 4)

    def test_time_stops_the_workers_but_not_the_letter(self):
        result = self.handle(tick={"list": 11, "worker": 2}, config={"workers_at_once": 1})  # worker chỉ còn 1 giây
        self.assertEqual(result["answer"], None)
        self.assertEqual({f["reason"] for f in result["failed_tasks"]}, {"hết budget thời gian"})
        self.assertEqual(self.budget["hit"], ["seconds"])

    def test_time_for_only_some_workers_gives_a_partial_letter(self):
        result = self.handle(tick={"list": 5, "worker": 2}, config={"workers_at_once": 1})  # 7 giây: đủ cho worker đầu, không đủ cho hai worker
        self.assertEqual(result["status"], "partial")
        self.assertEqual(self.budget["hit"], ["seconds"])
        self.assertLess(len(result["failed_tasks"]), 4)
        self.assertIn("Shop chưa kiểm tra được", result["answer"])

    def test_letter_may_use_the_time_kept_for_it(self):
        self.assertEqual(self.handle(tick={"list": 5, "worker": 1, "letter": 7})["status"], "complete")

    def test_token_budget_gives_a_partial_letter(self):
        result = self.handle(usage={"worker": (5000, 100)}, config={"tokens.total": 22000, "workers_at_once": 1})
        self.assertEqual((result["status"], self.budget["hit"]), ("partial", ["tokens"]))
        self.assertLessEqual(self.budget["used"]["tokens"], 22000)

    def test_money_budget_gives_a_partial_letter(self):
        result = self.handle(usage={"worker": (4000, 100)}, config={"usd.total": 0.0032, "workers_at_once": 1})
        self.assertEqual((result["status"], self.budget["hit"]), ("partial", ["usd"]))
        self.assertLessEqual(self.budget["used"]["usd"], 0.0032)

    def test_workers_at_the_same_time_do_not_use_the_part_kept_for_the_letter(self):
        self.handle(usage={"worker": (5400, 100)}, config={"tokens.total": 17000})  # chỗ của worker: 12.000, đủ hai lần gọi
        workers = sum(e["input_tokens"] + e["output_tokens"] for e in self.trace if e["type"] == "model" and e["agent"] not in ("lập danh sách", "viết thư"))
        self.assertLessEqual(workers, 12000)

    def test_a_worker_that_used_tools_can_always_report(self):
        for total in range(12000, 40001, 2000):  # mọi mức token, từ quá thấp tới đủ
            with self.subTest(total=total):
                self.setUp()
                self.handle(usage={"worker": (5400, 100)}, config={"tokens.total": total})
                paid = {e["agent"] for e in self.trace if e["type"] == "tool" and e["status"] == "success"}
                lost = {e["agent"] for e in self.trace if e["type"] == "delegation" and "failed" in e["statuses"]}
                self.assertEqual(paid & lost, set())
                self.assertLessEqual(self.budget["used"]["tokens"], total)

    def test_worker_short_of_budget_must_report_instead_of_calling_more_tools(self):
        budget = Budget(self.changed({"tokens.total": 5000 + 11500}))
        budget.stage, job = "workers", JobBudget(budget, "worker")
        seen = []

        def call(messages, tokens):
            def handler(request):
                seen.append(request.tool_choice)
                return SimpleNamespace(result=[AIMessage("", usage_metadata={"input_tokens": tokens, "output_tokens": 0, "total_tokens": tokens})])
            job.wrap_model_call(ModelRequest(model=None, messages=messages), handler)
        call([HumanMessage("việc")], 5500)
        call([HumanMessage("việc"), ToolMessage("kết quả", tool_call_id="1")], 5500)
        self.assertEqual((seen, budget.hits, budget.held), ([None, {"type": "none"}], ["tokens"], 0))

    def test_when_the_list_runs_out_of_time_the_reason_is_time(self):
        class Slow(BudgetRun):
            def list_tasks(run):
                self.now += 13
                return super().list_tasks()
        result = self.handle(make_run=Slow)
        self.assertIn("hết budget thời gian", result["needs_staff"])
        self.assertEqual(self.budget["hit"], ["seconds"])

    def test_tool_budget_gives_a_partial_letter(self):
        result = self.handle(config={"tool_calls.total": 2, "workers_at_once": 1})
        self.assertEqual((result["status"], self.budget["hit"]), ("partial", ["tool_calls"]))
        self.assertEqual(len([e for e in self.trace if e["type"] == "tool" and e["status"] == "success"]), 2)

    def test_workers_at_once_comes_from_the_config(self):
        self.assertEqual(self.handle([task("fix", "Hades", details=f"lỗi {n}") for n in range(5)], {"workers_at_once": 2})["status"], "complete")
        self.assertEqual(max(self.model.running), 2)

    def test_when_the_letter_fails_staff_still_get_the_results(self):
        result = self.handle(letter="<email>")
        self.assertEqual(result["status"], "needs_staff")
        self.assertTrue(any("Đã tra được việc 3: sale Elden Ring" in n and "50" in n for n in result["needs_staff"]))

    def test_one_request_keeps_the_time_of_the_whole_email(self):
        self.assertEqual(self.handle([task("sale", "Elden Ring")], tick={"list": 5})["route"], "one_agent")


class Stages(unittest.TestCase):
    def test_same_limit_stops_a_worker_or_the_whole_email(self):
        now = [13]
        budget = Budget(clock=lambda: now[0])
        budget.deadline = 20
        self.assertEqual(budget.time_left(), 7)
        budget.stage = "workers"
        self.assertRaises(WorkerStopped, budget.time_left)
        budget.stage = "list"
        self.assertRaises(NeedsStaff, budget.time_left)

    def test_the_part_kept_for_the_letter_is_smaller_than_the_total(self):
        for name in ("seconds", "usd", "tokens"):
            self.assertLess(CONFIG[name]["keep_for_letter"], CONFIG[name]["total"])


if __name__ == "__main__":
    unittest.main(argv=["test_budget.py", "-v", "Budgets", "Stages"])
