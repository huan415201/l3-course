"""Test cho vòng sửa thư và quy tắc khi nào gọi evaluator. Dùng model giả, không gọi API.

Chạy: py -B -X utf8 test_revise.py
"""
import json
import unittest
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx

import revise
from evaluator import passed, total
from failures import Breaker
from revise import RULES, Revision, handle_with_review, note, why_review
from tracing import Trace

FACTS = ["Giá. Hades: 25 USD, không giảm giá."]
ENDING = "\n\nShop chưa kiểm tra được: giá của Elden Ring. Nhân viên sẽ xem lại phần này."


def scores(correct=2, complete=2, next_step=2, readable=2):
    return {"correct": correct, "complete": complete, "next_step": next_step, "readable": readable}


def verdict(marks, quote="thư"):
    reasons = [{"criterion": "correct", "kind": "overstated", "quote": quote, "reason": "hứa quá"}] if marks["correct"] < 2 else []
    return {"ok": True, "why": "", "scores": marks, "total": total(marks), "passed": passed(marks),
            "reasons": reasons + [{"criterion": c, "reason": f"lý do {c}"} for c in ("complete", "next_step", "readable")]}


class Writer:
    model = "claude-haiku-5-5"

    def __init__(self, *letters):
        self.letters, self.asked = list(letters), []

    def invoke(self, messages, **options):
        self.asked.append(messages[1][1])
        text = self.letters.pop(0)
        return SimpleNamespace(text=json.dumps({"letter": text}), response_metadata={"stop_reason": "end_turn"}, usage_metadata={"input_tokens": 1000, "output_tokens": 500})


class Loop(unittest.TestCase):
    def go(self, verdicts, letters=("bản 2", "bản 3", "bản 4"), first="bản 1", usage=None, clock=lambda: 0.0, breaker=None, rules=RULES):
        """verdicts: kết quả chấm lần lượt của từng bản. Phần tử là lỗi thì lần chấm đó báo lỗi."""
        self.writer, self.seen, left = Writer(*letters), [], list(verdicts)

        def fake(model, email, facts, letter, timeout):
            self.seen.append(letter)
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer, usage or {}
        self.trace = Trace()
        self.breaker = breaker or Breaker(clock=lambda: 0)
        with mock.patch.object(revise, "evaluate", fake):
            return Revision(SimpleNamespace(model="claude-sonnet-5-6"), self.writer, self.trace, rules, clock, self.breaker).run("email", FACTS, first)

    def test_good_letter_is_reviewed_once_and_kept(self):
        result = self.go([verdict(scores())])
        self.assertEqual((result["letter"], len(result["drafts"]), self.writer.asked), ("bản 1", 1, []))

    def test_bad_letter_is_rewritten_from_the_problems(self):
        result = self.go([verdict(scores(correct=1)), verdict(scores())])
        self.assertEqual((result["letter"], result["stopped"]), ("bản 2", "thư đã đạt"))
        self.assertIn("hứa quá", self.writer.asked[0])
        self.assertNotIn("lý do readable", self.writer.asked[0])  # tiêu chí đủ điểm thì không đòi sửa

    def test_never_more_than_three_reviews(self):
        result = self.go([verdict(scores(0, 0)), verdict(scores(0, 1)), verdict(scores(1, 1)), verdict(scores())])
        self.assertEqual((len(self.seen), result["letter"], result["stopped"]), (3, "bản 3", "đã chấm đủ 3 lần"))

    def test_stops_when_the_score_does_not_rise(self):
        result = self.go([verdict(scores(correct=1)), verdict(scores(correct=1)), verdict(scores())])
        self.assertEqual((len(self.seen), result["letter"], result["stopped"]), (2, "bản 1", "bản mới không tốt hơn"))

    def test_keeps_the_best_draft_not_the_last(self):
        result = self.go([verdict(scores(0, 1)), verdict(scores(1)), verdict(scores(0))])
        self.assertEqual((len(self.seen), result["letter"]), (3, "bản 2"))

    def test_more_correct_beats_a_higher_total(self):
        nicer, truer = verdict(scores(0)), verdict(scores(1, 0, 1, 1))
        self.assertGreater(nicer["total"], truer["total"])
        self.assertEqual(self.go([nicer, truer, truer])["letter"], "bản 2")

    def test_problem_found_by_code_blocks_a_pass(self):
        result = self.go([verdict(scores()), verdict(scores())], first="Hades giá 99 USD", letters=["Hades giá 25 USD"])
        self.assertEqual(result["letter"], "Hades giá 25 USD")
        self.assertIn("99 USD", self.writer.asked[0])

    def test_no_money_or_time_left_for_another_round(self):
        bad = [verdict(scores(1)), verdict(scores())]
        result = self.go(bad, usage={"input_tokens": 14000, "output_tokens": 0})  # 0,028 USD
        self.assertEqual((result["letter"], self.writer.asked), ("bản 1", []))
        times = iter([0, 0, 0, 21] + [21] * 20)
        result = self.go(bad, clock=lambda: next(times))
        self.assertEqual((result["letter"], self.writer.asked), ("bản 1", []))

    def test_evaluator_failure_keeps_the_letter(self):
        lost = anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
        unusable = {"ok": False, "why": "evaluator trích câu không có trong thư"}
        for problem in (lost, unusable, KeyError("lạ")):
            result = self.go([problem])
            self.assertEqual((result["letter"], result["best"], len(self.seen)), ("bản 1", None, 1))
            self.assertIn("chưa được evaluator chấm", note(result)[0])
            result = self.go([verdict(scores(1)), problem])
            self.assertEqual((result["letter"], result["best"]["letter"]), ("bản 1", "bản 1"))

    def test_open_breaker_means_no_call(self):
        breaker = Breaker(clock=lambda: 0)
        for _ in range(3):
            breaker.record("failed")
        self.assertEqual((self.go([verdict(scores())], breaker=breaker)["best"], self.seen), (None, []))

    def test_broken_rewrite_is_not_used(self):
        for text in ("", "<letter>bản 2</letter>"):
            self.assertEqual(self.go([verdict(scores(1)), verdict(scores())], letters=[text])["letter"], "bản 1")

    def test_code_keeps_the_unchecked_sentence(self):
        result = self.go([verdict(scores(1)), verdict(scores())], first="bản 1" + ENDING, letters=["bản 2"])
        self.assertEqual(result["letter"], "bản 2" + ENDING)
        self.assertIn("<letter>\nbản 1\n</letter>", self.writer.asked[0])

    def test_money_is_counted_for_both_models(self):
        self.go([verdict(scores(1)), verdict(scores())], usage={"input_tokens": 1000, "output_tokens": 100})
        last = self.trace.events[-1]
        self.assertAlmostEqual(last["usd"], 2 * 0.003 + 0.00035)
        self.assertEqual((last["reviews"], last["chosen"]), (2, 2))

    def test_trace_has_no_letter_text(self):
        self.go([verdict(scores(1)), verdict(scores())])
        self.assertNotIn("bản", json.dumps([e for e in self.trace.events if e["type"] != "revision"], ensure_ascii=False))


class When(unittest.TestCase):
    def test_only_unfinished_work_needs_a_review(self):
        def one(need, status):
            return why_review([{"need": need, "status": status}], [])
        self.assertEqual([one("sale", "found"), one("fix", "found"), one("stock", "not_found")], [[], [], []])
        self.assertEqual([one("refund", "refused"), one("other", "staff"), one("fix", "not_found"), one("sale", "failed")],
                         [["refund"], ["staff"], ["staff"], ["unchecked"]])
        self.assertEqual(why_review([{"need": "sale", "status": "found"}], ["số tiền lạ"]), ["code_found_a_problem"])


class Handle(unittest.TestCase):
    def go(self, result, marks=None):
        result = {"route": "orchestrator", "status": "complete", "needs_staff": [], **result}
        self.evaluate = mock.Mock(return_value=(verdict(marks or scores()), {}))
        with mock.patch.object(revise, "handle_with_budget", return_value=result), mock.patch.object(revise, "evaluate", self.evaluate), \
                mock.patch.object(revise, "SecureShop", return_value=SimpleNamespace(body="email")):
            return handle_with_review("db", "MAIL-1", Writer("bản 2"), SimpleNamespace(model="claude-sonnet-5-6"), "s", "f", clock=lambda: 0, breaker=Breaker())

    PRICE = {"need": "sale", "subject": "Hades", "status": "found", "content": [{"matches": [{"name": "Hades", "on_sale": False, "current_price_usd": 25, "regular_price_usd": 25}]}]}
    STAFF = {"need": "other", "subject": "", "status": "staff", "note": "Khách hỏi gói quà."}

    def test_letter_outside_the_rule_is_not_reviewed(self):
        result = self.go({"answer": "Hades giá 25 USD.", "results": [self.PRICE]})
        self.evaluate.assert_not_called()
        self.assertIn("chưa được evaluator chấm", result["needs_staff"][0])

    def test_wrong_price_is_caught_for_free_then_reviewed(self):
        self.assertEqual(self.go({"answer": "Hades giá 52 USD.", "results": [self.PRICE]})["review"]["reasons"], ["code_found_a_problem"])

    def test_staff_always_get_a_note_and_the_letter(self):
        good = self.go({"answer": "bản 1", "results": [self.STAFF]})
        self.assertIn("Vẫn cần đối chiếu", good["needs_staff"][0])
        self.assertEqual(len(good["needs_staff"]), 1)
        almost = self.go({"answer": "bản 1", "results": [self.STAFF]}, scores(next_step=1))
        self.assertEqual(almost["needs_staff"][1], "Góp ý thêm: lý do next_step")
        bad = self.go({"answer": "bản 1", "results": [self.STAFF]}, scores(1))
        self.assertEqual(bad["answer"], "bản 1")
        self.assertIn("CHƯA ĐẠT", bad["needs_staff"][0])
        self.assertIn("hứa quá", bad["needs_staff"][1])

    def test_no_letter_or_one_agent_letter(self):
        self.assertIsNone(self.go({"answer": None, "results": []})["review"])
        self.assertIn("một agent", self.go({"answer": "bản 1", "route": "one_agent"})["needs_staff"][0])
        self.evaluate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
