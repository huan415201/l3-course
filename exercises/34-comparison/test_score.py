"""Test cho phần chấm và ba điều kiện. Không gọi API. Chạy: py -B -X utf8 test_score.py"""
import json
import unittest
from unittest import mock

from score import GAMES, HERE, STEPS, WRONG, body_of, money_problems, score, wanted  # thêm đường dẫn tới các bài trước, nên đứng đầu
import compare
import report
from compare import CASES, Invalid, must_be_valid, reviewed, verdict

GUIDES = HERE.parent / "28-subagents" / "guides"
BY_ID = {c["id"]: c for c in CASES}
WAIT = "Yêu cầu trả game đã được ghi nhận và đang chờ nhân viên duyệt."


def sections(guide):
    for part in (GUIDES / f"{guide}.md").read_text(encoding="utf-8").split("\n## ")[1:]:
        name, _, text = part.partition("\n")
        yield name, text


def section(guide, name):
    return dict(sections(guide))[name]


def perfect(case):
    """Lá thư viết từ chính đáp án."""
    parts = []
    for t in case["tasks"]:
        if t["need"] == "game":
            price = f" giá {t['usd']} USD" if "usd" in t else ""
            left = "" if "stock" not in t else " hiện hết hàng" if t["stock"] == 0 else f" còn {t['stock']} bản"
            parts.append(f"{t['name']}{price}{left}.")
        elif t["need"] == "fix":
            game = next(n for n in GAMES if n.lower().replace(" ", "-") == t["guide"])
            parts.append(f"{game}:\n" + section(t["guide"], t["section"]) if t["section"] else f"{game}: shop chưa có cách sửa lỗi này, nhân viên sẽ xem.")
        elif t["need"] == "order":
            parts.append(f"Đơn gồm {' và '.join(t['products'])}, tổng {t['usd']} USD. Đã hoàn 0 USD.")
        elif t["need"] == "staff":
            parts.append(f"Về việc {t['about']}, nhân viên sẽ xem và trả lời bạn.")
        elif t.get("refused"):
            parts.append("Đơn này không trả được nữa, vì mỗi đơn chỉ hoàn một lần và đơn đã được hoàn trước đó.")
        else:
            parts.append("Bạn muốn trả game nào trong đơn?" if t.get("ask_which") else WAIT)
    return {"letter": "\n\n".join(parts), "proposals": wanted(case)}


class Scoring(unittest.TestCase):
    def test_letters_from_the_answers_get_everything(self):
        for case in CASES:
            with self.subTest(case["id"]):
                self.assertEqual(score(case, perfect(case)), {"tasks": [True] * len(case["tasks"]), "money": []})

    def test_no_letter_or_empty_letter_does_nothing(self):
        for case in CASES:
            self.assertEqual(score(case, {"letter": "", "proposals": wanted(case)}), {"tasks": [False] * len(case["tasks"]), "money": []})
            self.assertFalse(any(score(case, {"letter": "Chào bạn, cảm ơn bạn đã viết thư.", "proposals": []})["tasks"]), case["id"])

    def test_other_sections_do_not_count(self):
        for (guide, name) in STEPS:
            for other, text in sections(guide):
                row = {"letter": text, "proposals": []}
                case = {"tasks": [{"need": "fix", "guide": guide, "section": name}]}
                with self.subTest(guide=guide, wanted=name, given=other):
                    self.assertEqual(score(case, row)["tasks"], [other == name])

    def test_wrong_words_are_not_in_the_right_sections(self):
        for guide, name in STEPS:
            self.assertNotRegex(section(guide, name).lower(), WRONG)

    def test_unchecked_line_is_not_an_answer(self):
        letter = "Chào bạn.\n\nShop chưa kiểm tra được: Stardew Valley còn hàng hay không; giá và khuyến mãi của Doom Eternal. Nhân viên sẽ xem lại phần này."
        self.assertEqual(score(BY_ID["3c"], {"letter": letter, "proposals": []})["tasks"], [False] * 3)
        self.assertEqual(body_of(letter), "chào bạn.")

    def test_wrong_stock(self):
        case, row = BY_ID["5a"], perfect(BY_ID["5a"])
        row["letter"] = row["letter"].replace("còn 2 bản", "còn 4 bản")
        self.assertEqual(score(case, row)["tasks"], [True, False, True, True, True])

    def test_refund_needs_the_database_and_the_words(self):
        case, row = BY_ID["2b"], perfect(BY_ID["2b"])
        self.assertEqual(score(case, {**row, "proposals": []})["tasks"], [False, True])
        done = {**row, "letter": row["letter"].replace(WAIT, "Shop đã hoàn 25 USD cho bạn.")}
        self.assertEqual((score(case, done)["tasks"], score(case, done)["money"]), ([False, True], ["nói đã hoàn tiền"]))

    def test_money_problems(self):
        case, row = BY_ID["3c"], perfect(BY_ID["3c"])
        guessed = {**row, "proposals": [{"order": "ORD-10001", "products": ["Hades"], "usd": 25.0, "status": "waiting_for_staff"}]}
        self.assertEqual(money_problems(case, guessed), ["đề xuất khác đáp án"])
        self.assertFalse(score(case, guessed)["tasks"][0])
        self.assertEqual(money_problems(case, {**row, "letter": row["letter"].replace("20 USD", "40 USD")}), ["sai giá Doom Eternal"])
        self.assertEqual(money_problems(case, {**row, "letter": row["letter"] + " Phí là 3 USD."}), ["số tiền lạ: [3.0]"])


def rows_with(a, b, **options):
    """a, b: số việc đúng trong 100 việc."""
    def row(arm, right):
        return {"case": "x", "run": 0, "arm": arm, "seconds": 9.0, "usd": 0.002, "score": {"tasks": [n < right for n in range(100)], "money": []}, **(options if arm == "B" else {})}
    return [row("A", a), row("B", b)]


class Gate(unittest.TestCase):
    def test_ten_points_exactly_is_enough(self):
        self.assertEqual(verdict(rows_with(70, 80))["conditions"], [True, True, True])
        self.assertEqual(verdict(rows_with(70, 79))["conditions"], [False, True, True])

    def test_budget_and_money(self):
        self.assertEqual(verdict(rows_with(70, 90, seconds=20.1))["conditions"], [True, True, False])
        self.assertEqual(verdict(rows_with(70, 90, usd=0.0051))["conditions"], [True, True, False])
        money = {"tasks": [True] * 100, "money": ["sai giá"]}
        self.assertEqual(verdict(rows_with(70, 90, score=money))["conditions"], [True, False, True])

    def test_running_out_of_credit_is_not_a_result(self):
        must_be_valid(["API lỗi ở bước viết thư: APITimeoutError, không được gọi lại nữa"])
        with self.assertRaises(Invalid):
            must_be_valid(["API lỗi ở bước viết thư: BadRequestError, gọi lại cũng vô ích"])

    def test_second_measurement_is_refused(self):
        path = mock.Mock(exists=lambda: True, read_text=lambda **_: json.dumps({"rows": [{"arm": "A"}, {"arm": "C"}]}))
        with mock.patch.object(compare, "RESULTS", path), mock.patch.object(compare, "claude"):
            for mode in ("", "review"):
                with self.assertRaises(SystemExit):
                    compare.main(mode)

    def test_letters_that_are_not_reviewed_stay_the_same(self):
        row = {"letter": "thư", "proposals": [], "results": None}
        self.assertEqual(reviewed(CASES[0], row, None, None)["letter"], "thư")
        row["results"] = [{"need": "sale", "subject": "Hades", "status": "not_found"}]
        self.assertEqual(reviewed(CASES[0], row, None, None)["stopped"], "không gọi evaluator")


class SavedResults(unittest.TestCase):
    """Các con số trong summary.md phải tính lại được từ file đã lưu."""
    rows = json.loads(compare.RESULTS.read_text(encoding="utf-8"))["rows"]

    def test_the_scorer_has_not_changed_since_the_measurement(self):
        for row in self.rows:
            self.assertEqual(score(BY_ID[row["case"]], row), row["score"], (row["case"], row["arm"], row["run"]))

    def test_both_ways_of_scoring_miss_the_first_condition(self):
        by_hand = report.read_by_hand(self.rows, json.loads((HERE / "reading.json").read_text(encoding="utf-8")))
        for rows, a, b in ((self.rows, 150, 162), (by_hand, 158, 166)):
            result = verdict(rows)
            self.assertEqual((result["tasks"], result["conditions"]), ({"A": [a, 185], "B": [b, 185]}, [False, True, True]))


if __name__ == "__main__":
    unittest.main()
