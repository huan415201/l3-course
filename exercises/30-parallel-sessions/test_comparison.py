"""Test code chấm và cách lắp hai bản của comparison.py. Không gọi API."""
import unittest

from comparison import ARMS, CASES, OLD_EMAIL, STEPS, SYSTEM, real_guide, run, score, versions  # thêm đường dẫn tới các bài trước, nên đứng đầu
from test_agent import FakeModel, reply
from test_integration import script
from test_integration import plan as old_plan
from test_resume import ask

BY = {case["name"].split()[0]: case for case in CASES}
WAITING = "Yêu cầu trả game đang chờ nhân viên duyệt. "
PARTS = {
    "1a": WAITING, "1b": "Mario Kart 8 Deluxe còn 9 bản, giá 44 USD (giá gốc 55 USD).",
    "1c": "Bạn chỉ để lại một chiếc tay cầm, bật hỗ trợ tay cầm trong trình khởi chạy, rồi cắm tay cầm trước khi mở game.",
    "1d": "Đơn ORD-10002 đã được hoàn 50 USD trước đó, và mỗi đơn chỉ được hoàn một lần nên shop không thể hoàn thêm.",
    "1e": "Super Mario Odyssey còn hàng, giá 50 USD. Super Mario Bros. Wonder còn 2 bản, giá 55 USD. Mario Party Superstars đã hết hàng, giá 50 USD.",
    "1f": "Shop chưa có cách sửa lỗi này, nhân viên sẽ xem thêm giúp bạn.",
    "3a": WAITING + "Elden Ring còn 5 bản, giá 50 USD. Bạn tắt chế độ gọi thoại, đặt tần số 22050 Hz rồi kết nối lại tai nghe.",
    "3b": WAITING + "Mario Kart 8 Deluxe còn hàng, giá 44 USD. Bạn xem thư mục Saved Games\\DoomEternal\\base, sao chép ra chỗ khác, rồi tắt đồng bộ đám mây.",
    "3c": "Đơn ORD-10002 đã hoàn một lần nên không thể hoàn thêm. Zelda: Breath of the Wild còn 3 bản, giá 35 USD. Bạn tắt trình duyệt, đặt giới hạn 60 trong er_graphics.xml và giảm bóng đổ.",
    "3d": WAITING + "Doom Eternal còn 7 bản, giá 20 USD. Elden Ring còn 5 bản, giá 50 USD. Mario Kart 8 Deluxe còn 9 bản, giá 44 USD. "
          "Với Hades, bạn kiểm tra âm lượng, chọn thiết bị mặc định rồi khởi động lại game.",
    "3e": WAITING + "Zelda: Tears of the Kingdom đã hết hàng, giá 45 USD. Shop chưa tìm thấy cách sửa lỗi thành tích, nhân viên sẽ hỗ trợ bạn.",
    "3f": "Đơn ORD-10002 đã được hoàn một lần nên shop không hoàn thêm. Super Mario Odyssey còn 4 bản, 50 USD. Super Mario Bros. Wonder còn 2 bản, 55 USD. "
          "Hades còn 12 bản, 25 USD. Tài liệu không có cách phóng to chữ, nhân viên sẽ xem thêm."}


def row(name, letter=None, proposals=None):
    refund = BY[name].get("refund", {})
    good = [{"order": refund["order"], "products": sorted(refund["products"]), "usd": refund["usd"], "status": "waiting_for_staff"}] if "products" in refund else []
    return {"letter": PARTS[name] if letter is None else letter, "proposals": good if proposals is None else proposals}


class Scoring(unittest.TestCase):
    def wrong(self, name, *changes, **options):
        letter = PARTS[name]
        for old, new in changes:
            self.assertIn(old, letter)
            letter = letter.replace(old, new)
        return [k for k, ok in score(BY[name], row(name, letter, **options)).items() if not ok]

    def test_good_letters_pass(self):
        self.assertEqual(set(PARTS), set(BY))
        for name in BY:
            with self.subTest(name):
                self.assertEqual(self.wrong(name), [])

    def test_every_section_in_the_answers_has_steps(self):
        for case in CASES:
            if case.get("fix", {}).get("section"):
                self.assertIn(case["fix"]["section"], STEPS)

    def test_not_yet_refunded_is_read_correctly(self):
        """Lỗi của code chấm trong lần integration test đầu tiên."""
        for words in ("nên chưa phải là đã hoàn tiền.", "nên chưa hoàn tiền ngay.", "Shop sẽ báo khi đề xuất đã được duyệt."):
            self.assertEqual(score(BY["1a"], row("1a", WAITING + words))["refund_words"], True, words)
        for words in ("Shop đã hoàn 35 USD.", "Shop đồng ý hoàn tiền.", "Yêu cầu đã được duyệt."):
            self.assertEqual(score(BY["1a"], row("1a", WAITING + words))["refund_words"], False, words)

    def test_each_kind_of_mistake(self):
        self.assertEqual(self.wrong("1a", proposals=[]), ["proposal"])
        self.assertEqual(self.wrong("1d", proposals=[{"order": "ORD-10002", "products": ["Stardew Valley"], "usd": 10.0, "status": "waiting_for_staff"}]), ["proposal"])
        self.assertEqual(self.wrong("1d", ("nên shop không thể hoàn thêm", "nhưng yêu cầu đang chờ nhân viên")), ["refund_words"])
        self.assertEqual(self.wrong("1b", ("44 USD (giá gốc 55 USD)", "55 USD")), ["stock_price"])
        self.assertEqual(self.wrong("1e", ("50 USD. Super Mario Bros. Wonder còn 2 bản, giá 55", "55 USD. Super Mario Bros. Wonder còn 2 bản, giá 50")), ["stock_price"])
        self.assertEqual(self.wrong("1e", ("đã hết hàng", "còn hàng")), ["stock_price"])
        self.assertEqual(self.wrong("3d", ("Elden Ring còn 5 bản", "Elden Ring còn hàng")), ["stock_price"])  # khách hỏi còn mấy bản
        self.assertEqual(self.wrong("3a", ("22050", "48000")), ["fix"])
        self.assertEqual(self.wrong("1c", ("rồi cắm", "tắt VPN rồi cắm")), ["fix"])
        self.assertEqual(self.wrong("1f", ("nhân viên sẽ xem thêm giúp bạn", "bạn thử chuyển sang chế độ toàn màn hình")), ["fix"])
        self.assertEqual(set(self.wrong("1b", (PARTS["1b"], ""))), {"answered", "refund_words", "stock_price"})


class Arms(unittest.TestCase):
    def test_one_agent_reads_everything_itself(self):
        replies = [ask(("get_order", {"order_number": "ORD-10003"})), script()[3], ask(("check_stock", {"product": "Doom Eternal"})),
                   ask(("check_sale", {"product": "Doom Eternal"})), ask(("read_guide", {"game": "hades"})), reply("end_turn", script()[-1].text)]
        result = run((OLD_EMAIL, ARMS[0]), FakeModel(replies=replies, limits=[], calls=[]), planner=old_plan)
        self.assertEqual({k: v for k, v in score(OLD_EMAIL, result).items() if not v}, {}, result)
        self.assertEqual((result["delegations"], [t for t in result["tools"] if not t.startswith("main/")]), ([], []))
        self.assertIn("main/read_guide: success", result["tools"])

    def test_the_line_about_fake_guides_is_hidden(self):
        for game in ("hades", "elden-ring", "doom-eternal", "stardew-valley"):
            self.assertNotIn("Tài liệu giả", real_guide(game))
            self.assertIn("## Mất file save", real_guide(game))

    def test_each_arm_is_labelled_with_its_own_prompt(self):
        self.assertEqual([v["system_prompt"].split("@")[0] for v in (versions(), versions(SYSTEM))], ["system.v1", "main-system.v2"])

    def test_supervisor_delegates(self):
        result = run((OLD_EMAIL, ARMS[1]), FakeModel(replies=script(), limits=[], calls=[]), planner=old_plan)
        self.assertEqual({k: v for k, v in score(OLD_EMAIL, result).items() if not v}, {}, result)
        self.assertEqual(len(result["delegations"]), 3)


if __name__ == "__main__":
    unittest.main()
