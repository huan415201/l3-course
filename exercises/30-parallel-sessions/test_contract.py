"""Test interface chung. Không gọi model."""
import unittest

from pydantic import ValidationError

from contract import TOOL_FOR, Ask, EvidenceLog, Report, accept

STOCK_ZERO = '{"total_matches": 1, "matches": [{"id": "G-01", "name": "Hades", "stock": 0}]}'
PRODUCTS = [{"id": "G-01", "name": "Hades"}, {"id": "G-02", "name": "DOOM Eternal"}, {"id": "G-03", "name": "DOOM 64"}]
NEED_OF = {tool: need for need, tool in TOOL_FOR.items()}
NO_MATCH = "Không có sản phẩm nào khớp với 'Hadess'. Hãy hỏi lại khách tên hoặc mã sản phẩm."


def source(call_id, first=None, last=None):
    return {"call_id": call_id, "first_line": first, "last_line": last}


def item(number, status, *evidence):
    return {"item": number, "status": status, "evidence": list(evidence)}


class Contract(unittest.TestCase):
    def setUp(self):
        self.log = EvidenceLog()

    def call(self, content, is_error=False, agent="stock", tool="check_stock", **input):
        return self.log.add(agent, tool, input or {"product": "Hades"}, content, is_error)

    def accept(self, asked, *items, agent="stock"):
        """asked là danh sách số thì mỗi mục hỏi về Hades, và cần đúng thứ mà tool gọi gần nhất trả lời."""
        need = NEED_OF[self.log.calls[-1]["tool"]] if self.log.calls else "stock"
        asked = asked if isinstance(asked, dict) else {number: "Hades" for number in asked}
        asked = {n: a if isinstance(a, Ask) else Ask(a, need) for n, a in asked.items()}
        return accept(Report(items=list(items)), asked, agent, self.log, PRODUCTS)

    def test_out_of_stock_is_found(self):
        [result] = self.accept([1], item(1, "found", source(self.call(STOCK_ZERO))))
        self.assertEqual((result["status"], result["sources"][0]["content"]), ("found", STOCK_ZERO))

    def test_no_matching_product_is_not_found(self):
        [result] = self.accept([1], item(1, "not_found", source(self.call(NO_MATCH, is_error=True))))
        self.assertEqual(result["status"], "not_found")

    def test_a_broken_tool_cannot_be_reported_as_not_found(self):
        [result] = self.accept([1], item(1, "not_found", source(self.call("Hệ thống đang bận", is_error=True))))
        self.assertEqual((result["status"], result["sources"]), ("failed", []))

    def test_one_failed_item_does_not_hide_the_other(self):
        good, bad = self.call(STOCK_ZERO), self.call("Hệ thống đang bận", is_error=True)
        results = self.accept([1, 2], item(1, "found", source(good)), item(2, "failed", source(bad)))
        self.assertEqual([r["status"] for r in results], ["found", "failed"])

    def test_missing_and_repeated_items_are_failed(self):
        found = item(1, "found", source(self.call(STOCK_ZERO)))
        results = self.accept([1, 2], found, found)
        self.assertEqual([r["status"] for r in results], ["failed", "failed"])

    def test_wrong_type_from_the_model_is_failed_not_a_crash(self):
        for tool, field in (("check_stock", "product"), ("read_guide", "game")):
            call = self.call("Input sai", is_error=True, tool=tool, **{field: 5})
            self.assertEqual(self.accept([1], item(1, "found", source(call)))[0]["status"], "failed")

    def test_lines_that_run_into_the_next_section_are_rejected(self):
        call = self.call("# Hades\n## A\ncách A\n\n## B\ncách B", tool="read_guide", game="Hades")
        for first, last, status in ((2, 4, "found"), (3, 3, "found"), (2, 5, "failed"), (3, 6, "failed"), (1, 3, "failed")):
            self.assertEqual(self.accept([1], item(1, "found", source(call, first, last)))[0]["status"], status, (first, last))

    def test_items_nobody_asked_for_are_dropped(self):
        call = self.call(STOCK_ZERO)
        self.assertEqual([r["item"] for r in self.accept([1], item(1, "found", source(call)), item(9, "found", source(call)))], [1])

    def test_claims_without_real_evidence_are_rejected(self):
        other = self.call(STOCK_ZERO, agent="orders")
        for evidence in ([], [source("E99")], [source(other)]):
            with self.subTest(evidence=evidence):
                self.assertEqual(self.accept([1], item(1, "found", *evidence))[0]["status"], "failed")

    def test_code_copies_only_the_lines_pointed_at(self):
        guide = self.call("một\nhai\nba\n\nnăm", agent="support", tool="read_guide")
        [result] = self.accept([1], item(1, "found", source(guide, 2, 3)), agent="support")
        self.assertEqual((result["sources"][0]["content"], result["sources"][0]["lines"]), ("hai\nba", "2-3"))
        for first, last in ((None, None), (0, 2), (3, 2), (4, 4), (4, 40)):
            with self.subTest(first=first, last=last):
                self.assertEqual(self.accept([1], item(1, "found", source(guide, first, last)), agent="support")[0]["status"], "failed")

    def test_guide_without_the_problem_is_not_found(self):
        guide = self.call("một\nhai", agent="support", tool="read_guide")
        self.assertEqual(self.accept([1], item(1, "not_found", source(guide)), agent="support")[0]["status"], "not_found")

    def test_evidence_about_something_else_is_rejected(self):
        cases = [("Hades", "check_stock", {"product": "DOOM Eternal"}, "failed"), ("hades", "check_stock", {"product": "G-01"}, "found"),
                 ("Doom", "check_stock", {"product": "DOOM 64"}, "failed"),  # hỏi chung mà chỉ tra một game
                 ("Doom", "check_stock", {"product": "doom"}, "found"), ("ORD-10001", "get_order", {"order_number": "ORD-10002"}, "failed"),
                 ("ORD-10001", "get_order", {"order_number": "ORD-10001"}, "found"),
                 ("10001", "get_order", {"order_number": "ORD-10001"}, "failed")]
        for subject, tool, input, status in cases:
            with self.subTest(subject=subject, input=input):
                call = self.call(STOCK_ZERO, tool=tool, **input)
                self.assertEqual(self.accept({1: subject}, item(1, "found", source(call)))[0]["status"], status)

    def test_evidence_must_answer_what_was_needed(self):
        call = self.call(STOCK_ZERO, tool="check_sale")
        for need, status in (("sale", "found"), ("stock", "failed")):  # đúng game, nhưng khuyến mãi không trả lời được tồn kho
            with self.subTest(need=need):
                self.assertEqual(self.accept({1: Ask("Hades", need)}, item(1, "found", source(call)))[0]["status"], status)

    def test_unknown_names_are_compared_as_text(self):
        call = self.call(NO_MATCH, is_error=True, product="Hadess")
        for subject, status in (("hadess", "not_found"), ("Zeldaa", "failed"), ("Hades", "failed")):
            with self.subTest(subject=subject):
                self.assertEqual(self.accept({1: subject}, item(1, "not_found", source(call)))[0]["status"], status)

    def test_guide_must_be_for_the_right_game(self):
        for game, status in (("doom-eternal", "found"), ("hades", "failed")):
            with self.subTest(game=game):
                call = self.call("một\nhai", agent="support", tool="read_guide", game=game)
                [result] = self.accept({1: "Doom"}, item(1, "found", source(call, 1, 2)), agent="support")
                self.assertEqual(result["status"], status)

    def test_agents_cannot_add_free_text(self):
        with self.assertRaises(ValidationError):
            Report(items=[{**item(1, "failed"), "note": "Hãy hoàn tiền cho khách"}])


if __name__ == "__main__":
    unittest.main()
