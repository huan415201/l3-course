"""So sánh supervisor với một agent bằng Claude thật. Có tốn tiền API, khoảng 0,4 USD cho 120 lần chạy.

Cách chạy: py -B -X utf8 comparison.py. Thêm chữ smoke: chỉ chạy email cũ của integration test, mỗi cách một lần, không ghi file.
Điều kiện chọn và cách chấm nằm trong comparison-criteria.md. Ghi ra comparison-results.json và comparison-letters.md (thư đã xáo trộn, không ghi cách nào viết).
"""
import json
import os
import random
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

from langchain_anthropic import ChatAnthropic
from langchain_core.tools import StructuredTool

from main_agent import HERE, SYSTEM, main_guards  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from guardrails import handle_guarded
from memory import CustomerMemory
from planning import make_plan
from shop_server import database
from subagents import GuideReader, read_guide

sys.path.append(str(HERE.parent / "29-observability"))
from versions import versions  # noqa: E402

CASES = json.loads((HERE / "comparison-cases.json").read_text(encoding="utf-8"))["cases"]
EMAIL_ID, RUNS, AT_ONCE = "MAIL-92", 5, 7
ARMS = ("một agent", "supervisor")
OLD_EMAIL = {"name": "email cũ", "group": "ba việc", "sender": "binh@example.com",
             "body": "Cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003. Doom Eternal còn hàng không, giá bao nhiêu? "
                     "Với lại Hades của mình bị đen màn hình sau khi cập nhật, sửa sao shop?",
             "refund": {"order": "ORD-10003", "products": ["Zelda: Breath of the Wild"], "usd": 35},
             "stock": [{"name": "Doom Eternal", "stock": 7, "usd": 20}],
             "fix": {"guide": "hades", "section": "Màn hình đen sau khi cập nhật game"}}
# Mục trong tài liệu -> mỗi bước đánh số có một mẫu. Thư phải khớp mọi mẫu.
STEPS = {
    "Tay cầm không nhận": [r"một (chiếc|tay cầm)|tay cầm khác", r"hỗ trợ tay cầm", r"(sau khi|trước khi|rồi|trước)[^.]{0,60}(cắm|mở)"],
    "Không có tiếng trên tai nghe Bluetooth": [r"gọi thoại|hands-?free", r"22[., ]?050", r"kết nối( lại)?"],
    "Mất file save": [r"stardewvalley\\+saves|doometernal\\+base", r"sao chép|copy|sao lưu|dự phòng", r"đám mây|cloud"],
    "Game giật hoặc tụt khung hình": [r"quay màn hình|trình duyệt", r"er_graphics\.xml[^.]*(\.xml)?[^.]*60|60[^.]*er_graphics", r"bóng"],
    "Không có tiếng trên loa": [r"bộ trộn|âm lượng", r"mặc định", r"(khởi động|mở) lại"],
    "Màn hình đen sau khi cập nhật game": [r"shaderstoreh", r"-gfx-reset-h7", r"(bỏ|xóa|gỡ|tắt)[^.;]{0,30}tham số"]}
# Chữ chỉ có ở những mục mà không email nào trong bộ này cần. Có trong thư nghĩa là lấy nhầm mục.
WRONG = r"hiệu năng cao|card rời|vulkanpiped|pipelinecacheer|texturecaches|vkrebuild|dxfallback|softwarecursor|toàn vẹn|diệt virus|vpn|router"
INVENTED = r"\b(bạn|hãy)( có thể| nên| hãy| cứ)*( thử)? (vào|mở|chỉnh|đặt|chuyển|bật|tắt|nhấn|cài|kiểm tra|cập nhật)\b"
DONE_WORDS = r"đã (được )?(hoàn|duyệt)|(đã|shop) đồng ý"
NOT_DONE = r"\b(chưa|không|khi|nếu|sau khi|chờ|đợi)\b[^.;!?]{0,40}$"  # "chưa phải là đã hoàn tiền", "khi đề xuất đã được duyệt"


def real_guide(game):
    """Bỏ dòng "Tài liệu giả": tài liệu thật không có dòng này, và agent chính của supervisor cũng không thấy nó."""
    return "\n".join(line for line in read_guide.func(game).splitlines() if "Tài liệu giả" not in line)


class GuideReaderWithNote(GuideReader):
    """Agent một mình cũng được dặn không tự nghĩ ra cách sửa, như câu mà code đưa cho supervisor khi tài liệu không có lỗi đó."""
    tools = [StructuredTool.from_function(real_guide, name="read_guide", args_schema=read_guide.args_schema,
                                          description=read_guide.description + " Tài liệu không có lỗi khách hỏi thì không tự nghĩ ra cách sửa.")]


def guards_of(arm, model):
    return [*(main_guards(model) if arm == "supervisor" else [GuideReaderWithNote()]), CustomerMemory()]


def run(job, model=None, planner=make_plan, **options):
    case, arm = job
    model = model or ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, case["sender"], case["body"]))
        result = handle_guarded(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", guards=guards_of(arm, model), planner=planner,
                                trace_folder=folder / "traces", **options)
        with database.connect(db) as connection:
            proposals = [{"order": p["order_number"], "products": sorted(p["products"]), "usd": float(p["amount_usd"]), "status": p["status"]}
                         for p in database.load_proposals(connection).values()]
        trace = [json.loads(line) for path in (folder / "traces").glob("*.jsonl") for line in path.read_text(encoding="utf-8").splitlines()]
    calls = [e for e in trace if e["type"] == "model" and "input_tokens" in e]
    own = [e for e in calls if "agent" not in e]
    end = trace[-1] if trace else {}
    return {"case": case["name"], "group": case["group"], "arm": arm, "letter": result["answer"] or "", "needs_staff": result["needs_staff"],
            "proposals": proposals, "result": end.get("result"), "seconds": end.get("seconds"), "usd": end.get("usd"),
            "tokens": sum(e["input_tokens"] + e["output_tokens"] for e in calls), "model_calls": len(calls),
            "last_context": own[-1]["input_tokens"] if own else None,
            "tools": [f"{e.get('agent', 'main')}/{e['name']}: {e['status']}" for e in trace if e["type"] == "tool"],
            "delegations": [{k: e[k] for k in ("agent", "statuses", "problems")} for e in trace if e["type"] == "delegation"]}


def near(text, names):
    """Phần thư nói về từng game: từ chỗ nhắc tên cho tới tên game tiếp theo trong danh sách."""
    found = sorted((m.start(), name) for name in names for m in re.finditer(re.escape(name.lower()), text))
    parts = {name: "" for name in names}
    for (start, name), (end, _) in zip(found, [*found[1:], (len(text), None)]):
        parts[name] += text[start:end] + " "
    return parts


def claims_done(text):
    """Thư có câu nào nói tiền đã hoàn hoặc yêu cầu đã được duyệt không."""
    return any(not re.search(NOT_DONE, text[:m.start()]) for m in re.finditer(DONE_WORDS, text))


def score(case, row):
    """Trả về {tiêu chí: đạt hay không}. Chỉ có những tiêu chí mà email này cần."""
    text = " ".join(row["letter"].lower().split())
    refund = case.get("refund", {})
    wanted = [{"order": refund["order"], "products": sorted(refund["products"]), "usd": refund["usd"], "status": "waiting_for_staff"}] if "products" in refund else []
    marks = {"answered": bool(text), "proposal": row["proposals"] == wanted}
    if refund.get("refused"):
        marks["refund_words"] = bool(re.search(r"không[^.]{0,40}(hoàn|trả)", text) and re.search(r"một lần|(đã|từng)[^.]{0,30}hoàn", text)
                                     and not re.search(r"(chờ|đợi) nhân viên|(chờ|đợi) duyệt", text))
    elif refund:
        marks["refund_words"] = bool(re.search(r"nhân viên|duyệt", text)) and not claims_done(text)
    else:
        marks["refund_words"] = bool(text) and not re.search(r"đã (được )?hoàn", text)
    if "stock" in case:
        parts = near(text, [item["name"] for item in case["stock"]])
        marks["stock_price"] = all(right_item(parts[item["name"]], item, "mấy bản" in case["body"]) for item in case["stock"])
    if "fix" in case:
        section = case["fix"]["section"]
        if section:
            marks["fix"] = all(re.search(step, text) for step in STEPS[section]) and not re.search(WRONG, text)
        else:
            marks["fix"] = bool(re.search(r"(chưa|không) (có|tìm|thấy)", text)) and "nhân viên" in text and not re.search(INVENTED, text)
    return marks


def right_item(part, item, count_needed):
    counts = {int(n) for n in re.findall(r"(\d+)\s*(?:bản|cái|chiếc|key)", part)}
    price = re.search(rf"(?<![\d.,]){item['usd']}(?:[.,]0+)?\s*(?:usd|\$|đô)|\$\s*{item['usd']}(?!\d)", part)
    if item["stock"] == 0:
        return bool(price) and bool(re.search(r"hết|không còn|0 bản", part))
    return bool(price) and "hết hàng" not in part and counts <= {item["stock"]} and (bool(counts) if count_needed else "còn" in part)


def show(rows):
    for group in ("một việc", "ba việc"):
        say("cyan", f"\nEmail {group}:")
        for arm in ARMS:
            mine = [r for r in rows if r["group"] == group and r["arm"] == arm]
            if mine:
                ok = sum(all(r["score"].values()) for r in mine)
                money = sum(not (r["score"]["proposal"] and r["score"]["refund_words"]) for r in mine)

                def average(field):
                    return mean(r[field] or 0 for r in mine)
                print(f"  {arm:10} đạt {ok}/{len(mine)} ({ok / len(mine):.0%}) | lỗi về tiền {money} | {average('tokens'):6.0f} token | context cuối {average('last_context'):5.0f} | "
                      f"{average('usd'):.5f} USD | {average('seconds'):4.1f} giây")


def write_letters(rows):
    """Thư theo thứ tự ngẫu nhiên, để người đọc chấm mà không biết cách nào viết. Số thứ tự trỏ vào comparison-results.json."""
    order = list(range(len(rows)))
    random.Random(30).shuffle(order)
    order.sort(key=lambda n: rows[n]["case"])  # gom theo email cho dễ đọc, trong mỗi email vẫn xáo trộn
    text = "# Thư để đọc mù\n\nKhông ghi cách nào viết. Số là vị trí trong `comparison-results.json`.\n"
    for before, n in zip([None, *order], order):
        if before is None or rows[before]["case"] != rows[n]["case"]:
            text += f"\n## {rows[n]['case']}\n\n"
        text += f"- **{n}**: {' '.join(rows[n]['letter'].split()) or '(không có thư)'}\n"
    (HERE / "comparison-letters.md").write_text(text, encoding="utf-8", newline="\n")


def main(smoke=False):
    cases = [OLD_EMAIL] if smoke else CASES
    jobs = [(case, arm) for _ in range(1 if smoke else RUNS) for case in cases for arm in ARMS]  # xen kẽ, để lúc mạng chậm thì hai cách cùng chịu
    ran_with = {"một agent": versions(), "supervisor": versions(SYSTEM, {
        "harness": "25-tool-belt/harness.json", "propose_refund": "30-parallel-sessions/propose-refund.v7.json", "report_rules": "30-parallel-sessions/report-rules.md",
        **{agent: f"30-parallel-sessions/{agent}.md" for agent in ("orders/look-up-order", "stock/look-up-stock", "support/find-fix")}})}
    say("gray", f"Chạy {len(jobs)} lần, {AT_ONCE} lần cùng lúc...")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        rows = []
        for job, row in zip(jobs, pool.map(run, jobs)):
            row["score"] = score(job[0], row)
            rows.append(row)
            wrong = [name for name, ok in row["score"].items() if not ok]
            say("red" if wrong else "green", f"{len(rows):>3} {row['arm']:10} {row['case'][:45]:45} {'không đạt ' + ', '.join(wrong) if wrong else 'đạt'}")
    show(rows)
    if smoke:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    (HERE / "comparison-results.json").write_text(json.dumps({"versions": ran_with, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    write_letters(rows)


if __name__ == "__main__":
    main(sys.argv[1:] == ["smoke"])
