"""Test plan và cửa kiểm tra bằng model giả và MCP server thật. Không gọi API. Chạy: py -B -X utf8 test_planning.py"""
import json
import unittest

from planning import Plan
from test_agent import DONE, reply
from test_resume import LOOK, REFUND, Base, ask, step

ZELDA = "Zelda: Breath of the Wild"


def skip(n, reason):
    return ask(("skip_step", {"step_id": n, "reason": reason}))


class Gate(Base):
    def plan(self, *steps, usage=None):
        self.planned = 0

        def planner(model, email, timeout):
            self.planned += 1
            return Plan(steps=list(steps)), usage or {}
        return planner

    THREE = (step("check_sale", products=["Doom Eternal"]), step("get_order", "ORD-10003"),
             step("propose_refund", "ORD-10003", ["GAME-102"], task="Trả Zelda"))

    def test_all_steps_done(self):
        result, model, *_ = self.run_mail(LOOK, REFUND, DONE, planner=self.plan(*self.THREE))
        self.assertEqual((result, len(model.limits)), ({"answer": DONE.text, "needs_staff": []}, 3))

    def test_forgotten_step_is_named_and_can_be_fixed(self):
        early = reply("end_turn", "Thư viết sớm")
        result, model, *_ = self.run_mail(LOOK, early, REFUND, DONE, planner=self.plan(*self.THREE))
        self.assertEqual(result, {"answer": DONE.text, "needs_staff": []})
        self.assertIn("Việc 3 chưa xong: Trả Zelda", model.calls[2]["last_message"])
        self.assertNotIn("Việc 1", model.calls[2]["last_message"])

    def test_still_missing_goes_to_staff(self):
        result, model, *_ = self.run_mail(LOOK, DONE, DONE, DONE, planner=self.plan(*self.THREE))
        self.assertIsNone(result["answer"])
        self.assertIn("Việc chưa xong: Trả Zelda", result["needs_staff"])
        self.assertEqual(len(model.limits), 3)
        again, model, *_ = self.run_mail(DONE)  # chạy lại không được lọt qua cửa
        self.assertIsNone(again["answer"])

    def test_skipped_step_passes_and_staff_sees_the_reason(self):
        result, *_ = self.run_mail(LOOK, skip(3, "Không giảm giá"), DONE, planner=self.plan(*self.THREE))
        self.assertEqual(result["answer"], DONE.text)
        self.assertEqual(result["needs_staff"], ["Việc bị bỏ qua: Trả Zelda. Lý do agent ghi: Không giảm giá"])
        self.assertEqual(self.run_mail()[0], result)

    def test_skip_without_a_reason_does_not_count(self):
        result, *_ = self.run_mail(LOOK, skip(3, " "), DONE, DONE, planner=self.plan(*self.THREE))
        self.assertIsNone(result["answer"])

    def test_wrong_products_are_not_done(self):
        both = step("propose_refund", "ORD-10003", [ZELDA, "Zelda: Tears of the Kingdom"])
        self.assertIsNone(self.run_mail(LOOK, REFUND, DONE, DONE, planner=self.plan(both))[0]["answer"])

    def whole_order(self, *products):
        """Khách trả cả đơn mà không kể tên game, nên plan có products rỗng. products: những game agent đã đề xuất."""
        quote = "Cho mình trả cả đơn ORD-10003"
        self.sql("UPDATE emails SET body = ?", (quote + " nhé.",))
        refund = ask(("propose_refund", {"order_number": "ORD-10003", "products": list(products), "pending_proposal_id": None, "customer_quote": quote}))
        return self.run_mail(refund, DONE, DONE, planner=self.plan(step("propose_refund", "ORD-10003", task="Trả cả đơn")))

    def test_whole_order_without_names_is_done_when_every_game_is_proposed(self):
        result, model, *_ = self.whole_order(ZELDA, "Zelda: Tears of the Kingdom")
        self.assertEqual((result, len(model.limits)), ({"answer": DONE.text, "needs_staff": []}, 2))

    def test_part_of_the_order_is_not_done_when_the_plan_has_no_names(self):
        """Plan không có tên game cũng có thể vì khách chưa nói rõ. Chỉ một phần của đơn thì không được coi là xong."""
        self.assertIsNone(self.whole_order(ZELDA)[0]["answer"])

    def test_no_proposal_is_not_done_when_the_plan_has_no_names(self):
        planner = self.plan(step("propose_refund", "ORD-10003", task="Trả cả đơn"))
        self.assertIsNone(self.run_mail(LOOK, DONE, DONE, planner=planner)[0]["answer"])

    def test_lookup_of_another_game_is_not_done(self):
        other = step("check_sale", products=["Hades"])
        self.assertIsNone(self.run_mail(LOOK, DONE, DONE, planner=self.plan(other))[0]["answer"])

    def test_not_found_is_an_answer(self):
        look = ask(("check_stock", {"product": "Game không có"}))
        self.assertEqual(self.run_mail(look, DONE, planner=self.plan(step("check_stock", products=["Game không có"])))[0]["answer"], DONE.text)

    def test_plan_is_kept_after_a_power_cut(self):
        planner = self.plan(*self.THREE)
        self.run_mail(LOOK, REFUND, cut_at=2, planner=planner)
        result, model, *_ = self.run_mail(DONE, REFUND, DONE, planner=planner)
        self.assertEqual((self.planned, result["answer"], len(model.limits)), (1, DONE.text, 3))  # vẫn bị cửa chặn một lần

    def test_task_the_code_cannot_check(self):
        result, *_ = self.run_mail(DONE, planner=self.plan(step("none", task="Hỏi vì sao chưa có key")))
        self.assertEqual(result["needs_staff"], ["Việc code không kiểm tra được: Hỏi vì sao chưa có key"])


    def test_letter_with_tags_is_rewritten_once(self):
        dirty = reply("end_turn", "Việc 1 bị ghi sai.\n<email>\nChào bạn\n</email>")
        result, model, *_ = self.run_mail(LOOK, REFUND, dirty, DONE, planner=self.plan(*self.THREE))
        self.assertEqual(result, {"answer": DONE.text, "needs_staff": []})
        self.assertIn("bỏ mọi thẻ", model.calls[-1]["last_message"])

    def test_letter_still_with_tags_goes_to_staff(self):
        dirty = reply("end_turn", "<email>\nChào bạn\n</email>")
        result, model, *_ = self.run_mail(LOOK, REFUND, dirty, dirty, dirty, planner=self.plan(*self.THREE))
        self.assertEqual((result["answer"], len(model.limits)), (None, 4))
        self.assertIsNone(self.run_mail()[0]["answer"])  # chạy lại không được lọt

    def test_missing_step_and_tags_have_separate_retries(self):
        dirty = reply("end_turn", "<email>\nChào bạn\n</email>")
        result, *_ = self.run_mail(LOOK, DONE, REFUND, dirty, DONE, planner=self.plan(*self.THREE))
        self.assertEqual(result["answer"], DONE.text)


class TwoFields(Base):
    def answer(self, letter, note=""):
        return reply("end_turn", json.dumps({"letter": letter, "note_for_staff": note}, ensure_ascii=False))

    def test_staff_note_stays_out_of_the_letter(self):
        result, model, *_ = self.run_mail(self.answer("Chào bạn", "Việc 1 ghi nhầm"))
        self.assertEqual(result, {"answer": "Chào bạn", "needs_staff": ["Agent nhắn: Việc 1 ghi nhầm"]})
        self.assertIn("note_for_staff", model.calls[0]["output_config"]["format"]["schema"]["required"])
        self.assertEqual(self.run_mail()[0], result)  # bật lại vẫn ra đúng hai field

    def test_empty_note_is_not_shown(self):
        self.assertEqual(self.run_mail(self.answer("Chào bạn"))[0]["needs_staff"], [])

    def test_tags_are_checked_in_the_letter_only(self):
        self.assertEqual(self.run_mail(self.answer("Chào bạn", "Khách viết <b>"))[0]["answer"], "Chào bạn")

    def test_tags_in_the_letter_are_sent_back(self):
        result, model, *_ = self.run_mail(self.answer("<email>Chào</email>"), self.answer("Chào bạn"))
        self.assertEqual((result["answer"], len(model.limits)), ("Chào bạn", 2))

    def test_no_letter_or_broken_json_goes_to_staff(self):
        for text in (self.answer(" "), reply("end_turn", '{"letter": "Chào')):
            self.assertIsNone(self.run_mail(text)[0]["answer"])
            self.saves = self.folder / "saves2.db"


if __name__ == "__main__":
    unittest.main()
