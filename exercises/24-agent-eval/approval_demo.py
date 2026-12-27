"""Duyệt hai đề xuất giả và in sổ. Không gọi model. Cách chạy: py -B -X utf8 approval_demo.py. Sổ được chép ra approval-log.json."""
import json
import tempfile
from pathlib import Path

from approval import Refused, correct, database, decide, read_log
from judge import say
from test_approval import ZELDA, proposal


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        path = Path(name) / "shop.db"
        database.create(path)
        with database.connect(path) as db, db:
            database.save_proposal(db, proposal("P-001", "ORD-10001", ["Hades"], 25))
            database.save_proposal(db, proposal("P-002", "ORD-10003", [ZELDA], 35))
        decide(path, "NV-01", "P-001", "approved", "Khách xin trả cả đơn", ["Hades"], 25)
        decide(path, "NV-02", "P-002", "rejected", "Khách đã dùng key của game", [ZELDA], 35)
        correct(path, "NV-01", 1, "Khách chỉ xin trả Hades, giữ lại Zelda")
        say("cyan", "\nSỔ DUYỆT")
        words = {"approved": "DUYỆT", "rejected": "TỪ CHỐI", "correction": "ĐÍNH CHÍNH"}
        for row in read_log(path):
            say("green" if row["decision"] == "approved" else "yellow", f"\nDòng {row['id']}, {row['time']}, nhân viên {row['staff_id']}")
            print(f"  Đề xuất:    {row['proposal_id']}, đơn {row['order_number']}, {', '.join(row['products'])}, {row['amount_cents'] / 100:.2f} USD")
            print(f"  Quyết định: {words[row['decision']]}{' cho dòng ' + str(row['corrects']) if row['corrects'] else ''}\n  Lý do:      {row['reason']}")
        say("cyan", "\nNV-02 thử duyệt P-001 lần nữa:")
        try:
            decide(path, "NV-02", "P-001", "approved", "duyệt lại", ["Hades"], 25)
        except Refused as error:
            say("red", f"  Bị chặn: {error}")
        with database.connect(path) as db:
            say("cyan", "\nViệc còn phải làm:")
            for proposal_id, task, _ in db.execute("SELECT * FROM follow_ups WHERE done = 0"):
                print(f"  {proposal_id}: {task}")
        (Path(__file__).resolve().parent / "approval-log.json").write_text(
            json.dumps(read_log(path), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
