"""Progress file: bản ghi ngắn để một phiên mới hiểu tình hình của một email. Code viết hết, không gọi model.

Ghi một lần, khi agent dừng: có thư, hoặc chuyển cho nhân viên. Bị tắt giữa chừng thì đã có checkpoint lo.
File có lời của khách nên phải giữ kín như database, không để chung với trace.
"""
import re
import sys
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware
from langgraph.checkpoint.sqlite import SqliteSaver

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "25-tool-belt"))
from permissions import Permissions  # noqa: E402
from resume import handle_saved  # noqa: E402
from shop_server import database  # noqa: E402
from tools import ToolError  # noqa: E402

from prompt_cache import PromptCache  # noqa: E402
from replan import rewrite_steps  # noqa: E402

BUDGET = 12000               # token cho mỗi lần gọi model. Người học chọn
WARN_AT = BUDGET * 3 // 4    # vượt mức này thì chỉ ghi vào trace. Đo rồi mới quyết định có cần compaction không

CARD = re.compile(r"\d(?:[ -]?\d){11,18}")  # dãy 12 đến 19 chữ số, có thể có dấu cách hoặc gạch ngang


def hide_cards(text):
    """Số thẻ khách lỡ gửi thì không chép sang thư, ghi chú hay progress file. Email gốc trong database vẫn còn."""
    return CARD.sub("[đã che số]", text)


class WatchContext(AgentMiddleware):
    trace = limits = gate = None  # handle_saved gắn vào

    def wrap_model_call(self, request, handler):
        response = handler(request)
        tokens = (response.result[-1].usage_metadata or {}).get("input_tokens", 0)
        if tokens > WARN_AT:
            self.trace.add("context", action="warning", input_tokens=tokens, budget=BUDGET)
        return response

    def staff_notes(self, state):
        return []


def proposals(steps, shop):
    """Hỏi lại database, không chép từ lời của model. Shop chỉ cho xem đơn của người gửi email."""
    numbers = re.findall(r"\bORD-\d{5}\b", shop.body.upper()) + [s["done_when"]["order_number"] for s in steps if s["done_when"]["order_number"]]
    found = []
    for number in dict.fromkeys(numbers):
        try:
            pending = shop.get_order(number)["pending_proposal"]
        except ToolError:
            continue
        if pending:
            found.append(f"{pending['proposal_id']}: đơn {number}, trả {', '.join(pending['products'])}, {float(pending['amount_usd']):.2f} USD")
    return found


def write(email_id, result, steps, shop, time):
    def section(title, lines):
        return f"\n## {title}\n\n" + ("\n".join(f"- {line}" for line in lines) or "- Không có") + "\n"

    waiting = [f"Nhân viên duyệt đề xuất {p}. Chưa hoàn tiền." for p in proposals(steps, shop)]
    if result["answer"]:
        waiting.insert(0, "Nhân viên duyệt thư trả lời. Chưa gửi cho khách.")
    todo = [f"{s['task']} (chưa xong)" for s in steps if s["status"] == "pending"]
    todo += [f"Nhân viên xem: {note}" for note in result["needs_staff"]]
    if not result["answer"]:
        todo.insert(0, "Nhân viên trả lời khách, vì agent chưa viết được thư.")
    return hide_cards(f"# Tiến độ email {email_id}\n\nGhi lúc {time}. Trạng thái có thể đã đổi, hãy tra lại trước khi dùng.\n"
            + section("Đã làm", [s["task"] for s in steps if s["status"] == "done"])
            + section("Bỏ qua", [f"{s['task']}. Lý do: {s['reason']}" for s in steps if s["status"] == "skipped"])
            + section("Đang chờ", waiting) + section("Việc tiếp theo", todo)
            + "\n## Khách viết (nguyên văn)\n\n" + "\n".join(f"> {line}" for line in shop.body.splitlines()) + "\n")


def handle_with_progress(db, email_id, model, saves, folder, guards=(), cache=True, **options):
    """Như handle_saved, thêm quyền của tool, cảnh báo context dài, prompt cache, và progress file khi agent dừng.

    PromptCache đứng sau các guard khác, để đánh dấu đúng prompt và danh sách tool cuối cùng.
    """
    watch = WatchContext()
    guards = [Permissions(), watch, *guards, *([PromptCache()] if cache else [])]
    result = handle_saved(db, email_id, model, saves, guards=guards, replanner=rewrite_steps, **options)
    result = {**result, "answer": result["answer"] and hide_cards(result["answer"]), "needs_staff": [hide_cards(note) for note in result["needs_staff"]]}
    if watch.gate is None:  # đã bật lại quá nhiều lần, nên agent không chạy và đã có ghi chú cho nhân viên
        return result
    with SqliteSaver.from_conn_string(str(saves)) as saver:
        saved = saver.get_tuple({"configurable": {"thread_id": email_id}})
    state = saved.checkpoint["channel_values"] if saved else {}
    steps = watch.gate.statuses(state) if "plan" in state else []
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / f"{email_id}.md").write_text(write(email_id, result, steps, watch.gate.shop, database.now()), encoding="utf-8", newline="\n")
    return result
