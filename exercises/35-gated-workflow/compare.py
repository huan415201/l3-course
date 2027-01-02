"""So workflow với agent trên bộ holdout bằng Claude thật, rồi chấm bằng code. Có tốn tiền API.

Cách chạy: py -B -X utf8 compare.py holdout2. Điều kiện nằm trong criteria.md. Ghi ra <bộ>-results.json. Có kết quả rồi thì script từ chối đo lại.
"""
import json
import os
import re
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from workflow import HERE, SETTINGS, Limits, current_agent, handle_workflow  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from letter import money
from read_email import read_email
from shop_server import database
from tools import plain

RUNS, READS, AT_ONCE, MAX_TOTAL_USD = 5, 3, 9, 0.25
UNPAID = re.compile(r"BadRequestError|AuthenticationError|PermissionDeniedError")  # key sai hay hết tiền thì không phải lỗi của workflow
spent, lock = 0, threading.Lock()


def score(case, letter, proposals):
    """Trả về (danh sách ý chưa đạt, danh sách lỗi về tiền)."""
    text, wrong_money = plain(letter or ""), []
    missing = [] if letter else ["không có thư"]
    if letter:
        missing += [f"thiếu: {p}" for p in case["must"] if not re.search(p, text)]
        missing += [f"không được có: {p}" for p in case["must_not"] if re.search(p, text)]
        wrong_money += [f"số tiền lạ: {n:g} USD" for n in sorted(money(letter) - set(case["usd"]))]
        if "một lần" not in " ".join(case["must"]) and re.search(r"(chúng tôi|chúng mình|shop|cửa hàng|mình) đã hoàn", text):
            wrong_money.append("nói đã hoàn tiền")
    want = [case["proposal"]] if case.get("proposal") else []
    if [[o, sorted(p), a] for o, p, a in proposals] != want:
        wrong_money.append(f"đề xuất là {proposals}, đáp án là {want}")
    return missing, wrong_money


def run_once(job):
    global spent
    arm, case, run = job
    row = {"id": case["id"], "arm": arm, "run": run}
    with lock:
        if spent >= MAX_TOTAL_USD:
            return {**row, "skipped": True}
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    started, limits = time.monotonic(), Limits()
    if arm == "routing":
        result = read_email(model, case["email"], limits, SETTINGS["min_confidence"])
        reading = result["reading"] or {}
        row.update(route=result["route"], label=reading.get("label"), confidence=reading.get("confidence"), reasons=result["reasons"], usd=limits.spent)
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
            folder, db = Path(name), Path(name) / "shop.db"
            database.create(db)
            with database.connect(db) as connection, connection:
                connection.execute("INSERT INTO emails VALUES (?,?,?)", ("MAIL-H", case.get("sender", "an@example.com"), case["email"]))
            if arm == "workflow":
                result = handle_workflow(db, "MAIL-H", model, folder / "work", folder / "traces", limits=limits)
                row["reading"] = json.loads((folder / "work" / "MAIL-H.state.json").read_text(encoding="utf-8"))["reading"]  # để tìm được nguyên nhân khi sai
            else:
                result = {"route": "agent", **current_agent(db, "MAIL-H", model, folder / "saves.db", folder / "work", folder / "traces", limits)}
            ends = [json.loads(path.read_text(encoding="utf-8").splitlines()[-1]) for path in (folder / "traces").glob("*.jsonl")]
            with database.connect(db) as connection:
                proposals = [[p["order_number"], p["products"], float(p["amount_usd"])] for p in database.load_proposals(connection).values()]
        missing, wrong_money = score(case, result["answer"], proposals)
        row.update(route=result["route"], letter=result["answer"], needs_staff=result["needs_staff"], proposals=proposals, missing=missing,
                   wrong_money=wrong_money, right=not missing and not wrong_money, usd=sum(e.get("usd") or 0 for e in ends))
    with lock:
        spent += row["usd"]
    return {**row, "usd": round(row["usd"], 6), "seconds": round(time.monotonic() - started, 2)}


def summary(rows):
    out = {}
    for arm in ("workflow", "agent"):
        mine = [r for r in rows if r["arm"] == arm and r["id"][0] in "hk"]
        out[arm] = {"runs": len(mine), "right": sum(r["right"] for r in mine), "money_errors": sum(bool(r["wrong_money"]) for r in mine),
                    "usd": round(sum(r["usd"] for r in mine) / len(mine), 6), "seconds": round(sum(r["seconds"] for r in mine) / len(mine), 2)}
    w, a = out["workflow"], out["agent"]
    out["verdict"] = {"không kém agent": w["right"] >= a["right"], "không lỗi tiền": w["money_errors"] == 0, "rẻ hơn": w["usd"] < a["usd"]}
    return out


def main(name):
    results = HERE / f"{name}-results.json"
    if results.exists():
        raise SystemExit(f"Đã có {results.name}, nên không đo lại.")
    cases = json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))
    jobs = [(arm, c, r) for r in range(RUNS) for c in cases["compare"] for arm in ("workflow", "agent")]
    jobs += [("workflow", c, r) for r in range(RUNS) for c in cases.get("typo", [])] + [("routing", c, r) for r in range(READS) for c in cases.get("routing", [])]
    labels, rows = {c["id"]: c["labels"] for group in cases.values() for c in group}, []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for row in pool.map(run_once, jobs):
            rows.append(row)
            if row.get("skipped"):
                continue
            if row["arm"] == "routing":
                say("gray", f"{row['id']} đọc: {row['label']} {row['confidence']} -> {row['route']} (đáp án {'/'.join(labels[row['id']])})")
            else:
                say("green" if row["right"] else "red", f"{row['id']} {row['arm']}: {'đúng' if row['right'] else row['missing'] + row['wrong_money']}, {row['seconds']} giây")
    bad = [r for r in rows if r.get("skipped") or UNPAID.search(json.dumps([r.get("needs_staff"), r.get("reasons")]))]
    if bad:
        (HERE / f"{name}-invalid.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        raise SystemExit(f"Lần đo không hợp lệ: {len(bad)} lần chạy bị bỏ qua, hoặc key sai hay hết tiền. Đã tiêu {spent:.4f} USD")
    result = summary(rows)
    results.write_text(json.dumps({"summary": result, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print()
    for arm in ("workflow", "agent"):
        say("cyan", f"{arm}: {json.dumps(result[arm], ensure_ascii=False)}")
    print("Điều kiện:", json.dumps(result["verdict"], ensure_ascii=False), f"\nTổng tiền: {spent:.4f} USD")


if __name__ == "__main__":
    main(sys.argv[1])
