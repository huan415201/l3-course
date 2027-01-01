"""Cho orchestrator viết thư cho 20 email giả, mỗi email hai lần, bằng Claude thật. Có tốn tiền API, khoảng 0,12 USD. Mất khoảng 3 phút.

Cách chạy: py -B -X utf8 make_letters.py, hoặc thêm round-2 cho 12 email của lần đo lại. Ghi ra raw-letters.json. Không có thư (đường một agent, hoặc chuyển nhân viên) thì ghi lại lý do.
"""
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
import httpx

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "32-budgets"))
from budget import handle_with_budget  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from failures import Breaker  # noqa: E402
from first_try import say  # noqa: E402
from run_failures import LosesConnection, claude  # noqa: E402
from shop_server import database  # noqa: E402


class LosesWorker(LosesConnection):
    """Worker nhận loại việc này không bao giờ gọi được API."""
    need: str = ""

    def _generate(self, messages, *args, **kwargs):
        if self.need and len(messages) > 1 and f'"need": "{self.need}"' in messages[1].text and "<brief>" in messages[1].text:
            raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
        return super()._generate(messages, *args, **kwargs)


def write(job):
    email, turn = job
    model = claude(LosesWorker, need=email.get("lost", "") if turn == 2 else "")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", ("MAIL-95", email["sender"], email["body"]))
        result = handle_with_budget(folder / "shop.db", "MAIL-95", model, folder / "saves.db", folder / "progress", folder / "traces", breaker=Breaker())
    say("green" if result["answer"] else "red", f"{email['id']} lần {turn}: {result['route']} {result['status']}")
    return {"id": f"{email['id']}-{turn}", "email": email["body"], "route": result["route"], "status": result["status"], "results": result.get("results", []),
            "letter": result["answer"], "needs_staff": result["needs_staff"]}


if __name__ == "__main__":
    folder = HERE.joinpath(*sys.argv[1:])
    emails = json.loads((folder / "letter-emails.json").read_text(encoding="utf-8"))["emails"]
    with ThreadPoolExecutor(4) as pool:
        letters = list(pool.map(write, [(email, turn) for email in emails for turn in (1, 2)]))
    (folder / "raw-letters.json").write_text(json.dumps(letters, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    say("cyan", f"Có thư: {sum(bool(r['letter']) for r in letters)}/{len(letters)}")
