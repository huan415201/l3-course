"""Test quyền của tool bằng model giả và MCP server thật. Không gọi API."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import permissions
from permissions import Permissions, load
import agent
import planning
import resume
from test_agent import DONE, FakeModel
from test_resume import ask, no_plan
from shop_server import database

EMAIL = "MAIL-3"  # An hỏi về đơn ORD-10001


class SeeTools(FakeModel):
    """Model giả, ghi lại tên những tool được đưa cho nó."""
    shown: list = []

    def bind_tools(self, tools, **kwargs):
        self.shown.append({t.name for t in tools})
        return self.bind(**kwargs)


class ToolBelt(unittest.TestCase):
    def run_mail(self, *replies, config=None):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        folder = Path(folder.name)
        database.create(folder / "shop.db")
        model = SeeTools(replies=list(replies), limits=[], calls=[], shown=[])
        result = resume.handle_saved(folder / "shop.db", EMAIL, model, folder / "saves.db", trace_folder=folder / "traces",
                                     planner=no_plan, guards=[Permissions(config)])
        [path] = (folder / "traces").glob("*.jsonl")
        return result, model, [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def changed(self, section, name, **fields):
        config = copy.deepcopy(load())
        config[section].setdefault(name, {}).update(fields)
        return config

    def test_model_only_sees_allowed_tools(self):
        _, model, _ = self.run_mail(DONE)
        self.assertEqual(model.shown, [{"check_stock", "check_sale", "skip_step", "get_order", "propose_refund"}])

    def test_denied_tool_is_hidden_and_does_not_run(self):
        config = self.changed("model_tools", "get_order", permission="deny")
        result, model, events = self.run_mail(ask(("get_order", {"order_number": "ORD-10001"})), DONE, config=config)
        self.assertNotIn("get_order", model.shown[0])
        [event] = [e for e in events if e["type"] == "tool"]
        self.assertEqual((event["status"], event["blocked_by"]), ("blocked", "permission"))
        self.assertIn("Agent đòi gọi tool bị cấm: get_order", result["needs_staff"])

    def test_tool_missing_from_the_file_is_denied(self):
        config = copy.deepcopy(load())
        del config["model_tools"]["get_order"]
        result, model, events = self.run_mail(ask(("get_order", {"order_number": "ORD-10001"})), DONE, config=config)
        self.assertNotIn("get_order", model.shown[0])
        self.assertIn("Agent đòi gọi tool bị cấm: (tool lạ)", result["needs_staff"])

    def test_model_asking_for_high_risk_tools_is_blocked(self):
        for name in ("approve_refund", "send_reply"):
            result, _, events = self.run_mail(ask((name, {"proposal_id": "P-001"})), DONE)
            self.assertEqual([e["status"] for e in events if e["type"] == "tool"], ["blocked"])
            self.assertIn(f"Agent đòi gọi tool bị cấm: {name}", result["needs_staff"])

    def test_bad_config_stops_at_start(self):
        bad = [{**load(), "default": "allow"},
               self.changed("model_tools", "send_reply", permission="allow"),
               self.changed("model_tools", "propose_refund", permission="ask"),
               self.changed("code_steps", "send_reply", permission="allow")]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "harness.json"
            for config in bad:
                path.write_text(json.dumps(config), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load(path)

    def test_limits_in_the_file_match_the_code(self):
        self.assertEqual(load()["limits"], {
            "seconds": agent.MAX_SECONDS, "usd": agent.MAX_USD, "tool_calls": agent.MAX_TOOL_USES, "same_call": agent.MAX_SAME,
            "per_tool": agent.MAX_PER_TOOL, "plan_steps": planning.MAX_STEPS, "starts": resume.MAX_STARTS})


if __name__ == "__main__":
    unittest.main()
