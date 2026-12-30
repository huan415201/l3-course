"""Test agent kho bằng model giả và dữ liệu cửa hàng thật của bài học. Không gọi API. Chạy: py -B -X utf8 test_stock.py"""
import json
import unittest

from stock import StockReader  # thêm đường dẫn tới các bài trước, nên đứng đầu
from reader import Team
from resume import handle_saved
from test_agent import DONE, FakeModel, reply
from test_resume import EMAIL, Base, ask, no_plan


def give(*items):
    return ask(("look_up_stock", {"items": [{"product": p, "need": n} for p, n in items]}))


def report(*items):
    """items: (status, mã bằng chứng hoặc None), theo thứ tự các mục trong brief."""
    return reply("end_turn", json.dumps({"items": [
        {"item": n, "status": status, "evidence": [{"call_id": c, "first_line": None, "last_line": None}] if c else []}
        for n, (status, c) in enumerate(items, 1)]}))


class Stock(Base):
    def run_with(self, *replies):
        self.model = FakeModel(replies=list(replies), limits=[], calls=[])
        result = handle_saved(self.db, EMAIL, self.model, self.saves, trace_folder=self.folder / "traces", planner=no_plan,
                              guards=[StockReader(self.model, Team(clock=lambda: self.now))])
        self.assertEqual(result["answer"], DONE.text)
        self.assertEqual(len(self.model.limits), len(replies))
        self.shown = json.loads(self.model.calls[-1]["last_message"])  # điều agent chính nhận được
        return result

    def test_calls_over_the_limit_in_one_turn_do_not_run(self):
        """Giao 8 mục, agent con gọi cả 8 tool trong một lượt. Chỉ 6 lời gọi được chạy, và 2 mục còn lại được giao lại."""
        names = [f"GAME-10{n}" for n in range(1, 5)]
        asks = [(name, need) for need in ("stock", "sale") for name in names]
        calls = ask(*[("check_stock" if need == "stock" else "check_sale", {"product": name}) for name, need in asks])
        self.run_with(give(*asks), calls, report(*[("failed", None)] * 8), DONE)
        [path] = (self.folder / "traces").glob("*.jsonl")
        tools = [e for e in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if e["type"] == "tool" and e.get("agent")]
        self.assertEqual(sorted(e.get("blocked_by", "chạy") for e in tools), ["chạy"] * 6 + ["subagent_limit"] * 2)
        self.assertTrue(all("Được giao lại một lần" in i["note"] for i in self.shown))

    def test_sold_out_is_found(self):
        result = self.run_with(give(("GAME-103", "stock")), ask(("check_stock", {"product": "GAME-103"})), report(("found", "E1")), DONE)
        [item] = self.shown
        self.assertEqual((item["status"], item["content"][0]["matches"][0]["stock"]), ("found", 0))
        self.assertEqual(result["needs_staff"], [])

    def test_stock_and_sale_of_one_game_use_their_own_tools(self):
        # Hai tool chạy cùng lúc thì mã E1, E2 không cố định, nên ở đây gọi lần lượt.
        self.run_with(give(("Hades", "stock"), ("Hades", "sale")), ask(("check_stock", {"product": "Hades"})),
                      ask(("check_sale", {"product": "Hades"})), report(("found", "E1"), ("found", "E2")), DONE)
        stock, sale = self.shown
        self.assertEqual((stock["need"], stock["status"], stock["content"][0]["matches"][0]["stock"]), ("stock", "found", 12))
        self.assertEqual((sale["need"], sale["status"], sale["content"][0]["matches"][0]["on_sale"]), ("sale", "found", False))

    def test_evidence_from_the_other_tool_is_refused(self):
        self.run_with(give(("Hades", "stock"), ("Hades", "sale")), ask(("check_stock", {"product": "Hades"})),
                      ask(("check_sale", {"product": "Hades"})), report(("found", "E2"), ("found", "E1")), DONE)
        self.assertEqual([i["status"] for i in self.shown], ["failed", "failed"])
        self.assertIn("cần stock nhưng bằng chứng lấy từ check_sale", self.shown[0]["note"])

    def test_unknown_name_is_not_found(self):
        result = self.run_with(give(("Half-Life 3", "stock")), ask(("check_stock", {"product": "Half-Life 3"})), report(("not_found", "E1")), DONE)
        self.assertEqual(self.shown[0]["status"], "not_found")
        self.assertEqual(result["needs_staff"], [])

    def test_all_matching_games_reach_the_main_agent(self):
        self.run_with(give(("Zelda", "stock")), ask(("check_stock", {"product": "Zelda"})), report(("found", "E1")), DONE)
        [content] = self.shown[0]["content"]
        self.assertEqual((content["total_matches"], [m["id"] for m in content["matches"]]), (2, ["GAME-102", "GAME-103"]))

    def test_one_failed_item_does_not_hide_the_other(self):
        result = self.run_with(give(("Elden Ring", "stock"), ("Doom Eternal", "sale")), ask(("check_sale", {"product": "Doom Eternal"})),
                               report(("failed", None), ("found", "E1")), DONE)
        bad, good = self.shown
        self.assertEqual((bad["status"], good["status"]), ("failed", "found"))
        self.assertEqual(good["content"][0]["matches"][0]["current_price_usd"], 20.0)
        self.assertEqual(len(result["needs_staff"]), 1)
        self.assertIn("stock của Elden Ring", result["needs_staff"][0])

    def test_need_outside_the_enum_never_starts_the_worker(self):
        self.model = FakeModel(replies=[give(("Hades", "order")), DONE], limits=[], calls=[])
        handle_saved(self.db, EMAIL, self.model, self.saves, trace_folder=self.folder / "traces", planner=no_plan,
                     guards=[StockReader(self.model, Team(clock=lambda: self.now))])
        self.assertEqual(len(self.model.limits), 2)  # chỉ có hai lần gọi của agent chính


class Definition(unittest.TestCase):
    def test_matches_the_brief(self):
        reader = StockReader(FakeModel(replies=[]), Team())
        self.assertEqual((reader.spec["name"], reader.agent), ("look_up_stock", "stock"))
        self.assertEqual((reader.spec["tools"], reader.spec["max_tool_calls"]), (["check_stock", "check_sale"], 6))
        [tool] = reader.tools
        schema = tool.tool_call_schema.model_json_schema()
        item = schema["$defs"]["StockItem"]
        self.assertEqual((list(schema["properties"]), list(item["properties"])), (["items"], ["product", "need"]))
        self.assertEqual(item["properties"]["need"]["enum"], ["stock", "sale"])


if __name__ == "__main__":
    unittest.main()
