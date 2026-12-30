"""Test evidence của agent con được các bước kiểm tra cũ nhìn thấy. Agent con ở đây là giả, còn MCP server là thật. Không gọi API."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "27-guardrails"))
from recheck import find_changes  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from guardrails import handle_guarded  # noqa: E402
from resume import handle_saved  # noqa: E402
from test_agent import DONE, FakeModel  # noqa: E402
from test_resume import EMAIL, KEEP, Base, PowerCut, ask, no_plan, step  # noqa: E402
from planning import Plan  # noqa: E402
from langchain.agents.middleware import AgentMiddleware  # noqa: E402
from langchain_core.tools import StructuredTool  # noqa: E402

from contract import Ask, EvidenceLog, Report, accept, cited  # noqa: E402

GAME = "Doom Eternal"
DELEGATE = ask(("look_up_stock", {"product": GAME}))


class FakeStockAgent(AgentMiddleware):
    """Gọi check_sale thật qua Shop, rồi báo cáo đúng hoặc sai theo ý của test."""
    trace = limits = gate = None

    def __init__(self, status="found"):
        super().__init__()
        self.status = status
        self.tools = [StructuredTool.from_function(self.look_up, name="look_up_stock", description="x", response_format="content_and_artifact")]

    def look_up(self, product: str):
        log, shop = EvidenceLog(), self.gate.shop
        result = shop.run("check_sale", {"product": product})
        call_id = log.add("stock", "check_sale", {"product": product}, result["content"], result["is_error"])
        report = Report(items=[{"item": 1, "status": self.status, "evidence": [{"call_id": call_id, "first_line": None, "last_line": None}]}])
        results = accept(report, {1: Ask(product, "sale")}, "stock", log, shop.store["products"])
        return json.dumps(results, ensure_ascii=False), {"evidence": cited(results, log)}

    def staff_notes(self, state):
        return []


def plan(model, email, timeout):
    return Plan(steps=[step("check_sale", products=[GAME])]), {}


class Evidence(Base):
    def sale_ends(self):
        self.sql("UPDATE products SET sale_price_cents = NULL WHERE id = 'GAME-104'")

    def run_saved(self, *replies, status="found", planner=no_plan, cut_at=None):
        def before_reply(n):
            if n == cut_at:
                raise PowerCut
        model = FakeModel(replies=list(replies), limits=[], calls=[], before_reply=before_reply)
        try:
            return handle_saved(self.db, EMAIL, model, self.saves, trace_folder=self.folder / "traces", planner=planner, guards=[FakeStockAgent(status)])
        except* PowerCut:
            pass  # Python không cho return trong except*
        return None

    def test_gate_sees_what_the_subagent_looked_up(self):
        self.assertEqual(self.run_saved(DELEGATE, DONE, planner=plan)["answer"], DONE.text)

    def test_gate_does_not_count_a_rejected_report(self):
        result = self.run_saved(DELEGATE, DONE, DONE, status="not_found", planner=plan)  # tool có kết quả mà agent con báo là không có
        self.assertIsNone(result["answer"])

    def test_recheck_sees_a_price_the_subagent_looked_up(self):
        model = FakeModel(replies=[DELEGATE, DONE], limits=[], calls=[])
        handle_guarded(self.db, EMAIL, model, self.saves, self.folder / "progress", planner=no_plan, guards=[FakeStockAgent()])
        self.assertEqual(find_changes(self.db, self.saves, EMAIL), [])
        self.sale_ends()
        self.assertEqual(find_changes(self.db, self.saves, EMAIL), ["Doom Eternal, đang giảm giá: có → không", "Doom Eternal, giá bán: 20.0 → 40.0"])

    def test_resume_starts_over_when_that_price_changed(self):
        self.assertIsNone(self.run_saved(DELEGATE, DONE, cut_at=2))
        self.sale_ends()
        self.assertEqual(self.run_saved(DELEGATE, KEEP)["answer"], KEEP.text)
        found = [json.loads(line).get("found") for path in (self.folder / "traces").glob("*.jsonl") for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertIn("changed", found)


if __name__ == "__main__":
    unittest.main(argv=["test_evidence.py", "-v", "Evidence"])
