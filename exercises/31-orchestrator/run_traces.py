"""Chạy orchestrator với Claude thật trên bốn email cũ và lưu trace. Có tốn tiền API, khoảng 0,01 USD.

Cách chạy: py -B -X utf8 run_traces.py. Cần API key trong environment variable L3_COURSE_API_KEY.
Đây là bản chạy thử để xem từng bước, không phải phép đo: mỗi email chỉ chạy một lần, và email đều đã dùng ở các bài trước.
Ghi ra traces/*.jsonl (không có lời khách) và coordinator-traces.md (có email giả, danh sách việc và thư).
"""
import json
import os
import shutil
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from orchestrator import HERE, handle_email  # thêm đường dẫn tới các bài trước, nên đứng đầu
from comparison import CASES
from first_try import say
from shop_server import database

EMAIL_ID = "MAIL-93"
OLD = {c["name"][:2]: c for c in CASES}
EMAILS = {
    "one-request": ("Một yêu cầu", OLD["1b"]["sender"], OLD["1b"]["body"]),
    "three-requests": ("Ba yêu cầu", OLD["3a"]["sender"], OLD["3a"]["body"]),
    "five-requests": ("Năm yêu cầu, email làm cả hai cách của bài 30 hết giờ", OLD["3d"]["sender"], OLD["3d"]["body"]),
    "depends": ("Hai việc phụ thuộc nhau", "binh@example.com",
                "Nếu Doom Eternal đang giảm giá thì cho mình trả Zelda: Breath of the Wild trong đơn ORD-10003 để mua game đó."),
}


def run(name, title, sender, body, model, into="traces", handle=handle_email, save_in=HERE, **options):
    say("cyan", f"\n=== {title}\n{body}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        db = folder / "shop.db"
        database.create(db)
        with database.connect(db) as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, sender, body))
        result = handle(db, EMAIL_ID, model, folder / "saves.db", folder / "progress", folder / "traces", **options)
        files = sorted((folder / "traces").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
        lines = [line for path in files for line in path.read_text(encoding="utf-8").splitlines()]
        with database.connect(db) as connection:
            proposals = [f"{p['order_number']}: {', '.join(p['products'])}, {float(p['amount_usd'])} USD, {p['status']}"
                         for p in database.load_proposals(connection).values()]
    (save_in / into / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    events = [json.loads(line) for line in lines]
    for e in events:
        fields = {k: v for k, v in e.items() if k not in ("run", "step", "type", "agent", "max_tokens")}
        say("gray", f"{e['step']:>2} {e['type']:<10} {e.get('agent', ''):<15} {json.dumps(fields, ensure_ascii=False)}")
    ends = [e for e in events if e["type"] == "end"]
    seconds, usd = round(sum(e["seconds"] for e in ends), 2), ends[-1].get("usd")
    status = f" Trạng thái: `{result['status']}`." if "status" in result else ""
    say("green" if result["answer"] else "red", f"Đường xử lý: {result['route']}.{status} {seconds} giây, {usd} USD.\nTHƯ: {result['answer']}")
    if result.get("failed_tasks"):
        say("red", f"FAILED_TASKS: {json.dumps(result['failed_tasks'], ensure_ascii=False)}")
    say("yellow", f"CHO NHÂN VIÊN: {result['needs_staff']}\nĐỀ XUẤT: {proposals}")
    parts = [f"## {title}", f"Trace từng bước: `{into}/{name}.jsonl`. Đường xử lý: `{result['route']}`.{status} {seconds} giây, {usd} USD.", f"**Email:** {body}"]
    if result.get("tasks"):
        parts += ["**Danh sách việc do model viết:**", "\n".join(f"{n}. `{t.need}` {t.subject or '(không có)'}: {t.details}" for n, t in enumerate(result.get("tasks", []), 1))]
    if "results" in result:
        parts += ["**Kết quả của từng việc:**", "\n".join(f"{n}. `{r['need']}` {r['subject']}: `{r['status']}`" for n, r in enumerate(result["results"], 1))]
    if result.get("failed_tasks"):
        parts += ["**Field `failed_tasks`, do code điền:**", "```json\n" + json.dumps(result["failed_tasks"], ensure_ascii=False, indent=1) + "\n```"]
    parts += ["**Thư:**", "> " + (result["answer"] or "Không có thư, chuyển cho nhân viên.").replace("\n", "\n> "),
              "**Cho nhân viên:** " + ("; ".join(result["needs_staff"]) or "không có") + "\n\n**Đề xuất trong database:** " + ("; ".join(proposals) or "không có")]
    return "\n\n".join(parts)


if __name__ == "__main__":
    shutil.rmtree(HERE / "traces", ignore_errors=True)
    (HERE / "traces").mkdir()
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    parts = [run(name, *email, model) for name, email in EMAILS.items()]
    (HERE / "coordinator-traces.md").write_text(
        "# Trace của orchestrator\n\nDo `run_traces.py` ghi ra. Email giả, đã dùng ở các bài trước. Mỗi email chạy một lần, nên đây không phải phép đo.\n\n"
        + "\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    say("cyan", "\nĐã ghi traces/ và coordinator-traces.md")
