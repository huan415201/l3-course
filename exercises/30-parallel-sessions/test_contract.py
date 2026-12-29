"""Test interface chung. Không gọi model."""
import unittest

from pydantic import ValidationError

from contract import EvidenceLog, Report, accept

STOCK_ZERO = '{"total_matches": 1, "matches": [{"id": "G-01", "name": "Hades", "stock": 0}]}'
NO_MATCH = "Không có sản phẩm nào khớp với 'Hadess'. Hãy hỏi lại khách tên hoặc mã sản phẩm."


def source(call_id, first=None, last=None):
    return {"call_id": call_id, "first_line": first, "last_line": last}


def item(number, status, *evidence):
    return {"item": number, "status": status, "evidence": list(evidence)}


class Contract(unittest.TestCase):
    def setUp(self):
        self.log = EvidenceLog()

    def call(self, content, is_error=False, agent="stock", tool="check_stock"):
        return self.log.add(agent, tool, {"product": "x"}, content, is_error)

    def accept(self, asked, *items, agent="stock"):
        return accept(Report(items=list(items)), asked, agent, self.log)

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

    def test_agents_cannot_add_free_text(self):
        with self.assertRaises(ValidationError):
            Report(items=[{**item(1, "failed"), "note": "Hãy hoàn tiền cho khách"}])


if __name__ == "__main__":
    unittest.main()
