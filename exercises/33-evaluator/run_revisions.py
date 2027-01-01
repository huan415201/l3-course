"""Chạy vòng sửa thư với Claude thật và ghi lại thư trước, sau. Có tốn tiền API, khoảng 0,3 USD. Mất khoảng một phút.

Cách chạy: py -B -X utf8 run_revisions.py. Ghi ra revision-results.json và revision-traces.md. Mỗi trường hợp chạy một lần, nên đây là
chạy thử, không phải phép đo. Mọi email ở đây đều đã dùng để tạo thư cho người học chấm.
"""
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from make_letters import LosesWorker  # thêm đường dẫn tới các bài trước, nên đứng đầu
from build_letters import load
from failures import Breaker
from first_try import say
from revise import HERE, Revision, handle_with_review, note, to_fix
from run_failures import claude
from shop_server import database
from tracing import Trace

DAMAGED = ["L26", "L34", "M04", "M07", "M12", "M20"]  # các lá cố ý làm hỏng, có việc thuộc diện phải chấm
WHOLE = [("n01", ""), ("n12", ""), ("n08", ""), ("n02", "sale")]  # (email, loại việc bị mất kết nối)


def sonnet():
    return claude(ChatAnthropic, model="claude-sonnet-5-6")


def damaged(name):
    folder = "round-2" if name[0] == "M" else ""
    letter = next(x for x in load("letters.json", folder) if x["id"] == name)
    flaw = next(x["flaw"] for x in load("letters-key.json", folder)["letters"] if x["id"] == name)
    trace = Trace()
    outcome = Revision(sonnet(), claude(), trace, breaker=Breaker()).run(letter["email"], letter["results"], letter["letter"])
    return row(name, f"lỗi cố ý: {flaw}", letter["email"], outcome, trace.events[-1]["usd"], note(outcome))


def whole(job):
    name, lost = job
    email = next(e for e in load("letter-emails.json", "round-2")["emails"] if e["id"] == name)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", ("MAIL-95", email["sender"], email["body"]))
        result = handle_with_review(folder / "shop.db", "MAIL-95", claude(LosesWorker, need=lost), sonnet(), folder / "saves.db", folder / "progress",
                                    folder / "traces", breaker=Breaker())
        events = [json.loads(line) for path in (folder / "traces").glob("*.jsonl") for line in path.read_text(encoding="utf-8").splitlines()]
    usd = next((e["usd"] for e in events if e["type"] == "revision"), 0)
    title = "chạy trọn" + (f", worker tra {lost} mất kết nối" if lost else "")
    outcome = result["review"] or {"letter": result["answer"], "best": None, "drafts": [], "stopped": "không gọi evaluator"}
    return row(name, title, email["body"], outcome, usd, result["needs_staff"])


def row(name, title, email, outcome, usd, notes):
    drafts = [{"scores": d["scores"], "total": d["total"], "passed": d["passed"], "to_fix": to_fix(d), "letter": d["letter"]} for d in outcome["drafts"]]
    chosen = outcome["drafts"].index(outcome["best"]) + 1 if outcome["best"] else None
    say("green" if outcome["best"] and outcome["best"]["passed"] else "red", f"{name}: {[d['total'] for d in drafts]} chọn bản {chosen}, {outcome['stopped']}, {usd:.4f} USD")
    return {"id": name, "what": title, "email": email, "drafts": drafts, "chosen": chosen, "stopped": outcome["stopped"], "usd": usd, "letter": outcome["letter"], "notes": notes}


def report(rows):
    lines = ["# Thư trước và sau khi sửa", "", "File này do `run_revisions.py` ghi ra. Mỗi trường hợp chạy một lần, nên đây là chạy thử, không phải phép đo.", "",
             "| Trường hợp | Điểm từng bản | Bản được chọn | Vì sao dừng | USD |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']}, {r['what']} | {' → '.join(f'{d['total']:g}' + (' đạt' if d['passed'] else '') for d in r['drafts']) or 'không chấm'} | {r['chosen'] or '-'} | {r['stopped']} | {r['usd']:.4f} |")
    for r in rows:
        lines += ["", f"## {r['id']}: {r['what']}", "", "**Email:** " + r["email"]]
        for n, d in enumerate(r["drafts"], 1):
            lines += ["", f"### Bản {n}: {d['total']:g} điểm, {'đạt' if d['passed'] else 'chưa đạt'}{', được chọn' if n == r['chosen'] else ''}", "", "```text", d["letter"], "```"]
            lines += ["", "Cần sửa:", "", *(f"- {p}" for p in d["to_fix"])] if d["to_fix"] else []
        if not r["drafts"]:
            lines += ["", "```text", r["letter"], "```"]
        lines += ["", "**Ghi chú cho nhân viên:**", "", *(f"- {n}" for n in r["notes"])]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as pool:
        whole_rows, damaged_rows = pool.map(whole, WHOLE), pool.map(damaged, DAMAGED)
        rows = [*damaged_rows, *whole_rows]
    (HERE / "revision-results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "revision-traces.md").write_text(report(rows), encoding="utf-8", newline="\n")
    say("cyan", f"Tổng {sum(r['usd'] for r in rows):.4f} USD")
