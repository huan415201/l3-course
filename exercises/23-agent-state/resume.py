"""Lưu state của agent sau mỗi bước, và chạy tiếp khi chương trình bị tắt giữa chừng.

LangGraph lo việc ghi và đọc checkpoint. File này quyết định khi nào được tin checkpoint.
File checkpoint có chứa email và thông tin đơn hàng, nên phải giữ kín như database.
"""
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
from agent import Limits, handle, staff_note  # noqa: E402
from shop_server import SecureShop, server_tools  # noqa: E402
from tracing import Trace  # noqa: E402

from answer import AnswerFields, read_answer  # noqa: E402
from planning import PlanGate, make_plan  # noqa: E402

READ_ONLY = ("get_order", "check_stock", "check_sale")  # chỉ xem, nên gọi lại bao nhiêu lần cũng vô hại
SIDE_EFFECT = ("propose_refund",)  # thay đổi dữ liệu của cửa hàng
MAX_STARTS = 3  # số lần được bật lên cho một email. Bật lại mãi vẫn sập thì chuyển cho nhân viên


class SavedLimits(Limits):
    """Giới hạn của bài 22, nhưng bộ đếm nằm trên ổ đĩa, nên bật lại thì đếm tiếp chứ không về 0.

    Ghi ngay khi bộ đếm thay đổi, không chờ checkpoint, vì tiền đã tiêu trong bước bị sập cũng phải tính.
    Thời gian chỉ tính lúc agent đang chạy, không tính lúc máy tắt.
    """
    COUNTERS = ("starts", "spent", "used", "tool_count", "seen", "reasons")

    def __init__(self, path, email_id, **options):
        super().__init__(**options)
        self.path, self.email_id, self.starts, self.began, self.ran_before = str(path), email_id, 0, self.clock(), 0
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS counters (email_id TEXT PRIMARY KEY, data TEXT NOT NULL)")
            row = db.execute("SELECT data FROM counters WHERE email_id = ?", (email_id,)).fetchone()
        if row:
            saved = json.loads(row[0])
            self.ran_before = saved.pop("seconds")
            self.__dict__.update(saved)
            self.deadline -= self.ran_before

    def save(self):
        data = {name: getattr(self, name) for name in self.COUNTERS}
        data["seconds"] = self.ran_before + self.clock() - self.began
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO counters VALUES (?,?)", (self.email_id, json.dumps(data, ensure_ascii=False)))

    def start(self, from_scratch):
        self.starts += 1
        if from_scratch:  # kết quả cũ đã bị bỏ, nên được tra lại. Tiền, thời gian và tổng số lần gọi tool vẫn đếm tiếp
            self.tool_count, self.seen = {}, {}
        self.save()


def saved_messages(saver, email_id):
    """Các message đã lưu, kể cả kết quả của tool đã xong trong một lượt đang chạy dở."""
    saved = saver.get_tuple({"configurable": {"thread_id": email_id}})
    if saved is None:
        return []
    messages = list(saved.checkpoint["channel_values"].get("messages", []))
    for _, channel, value in saved.pending_writes or []:
        if channel == "messages":
            messages += value if isinstance(value, list) else [value]
    return messages


def changed_tools(messages, tools, ignore=()):
    """Gọi lại các tool chỉ xem với đúng input cũ. Trả về tên những tool cho kết quả khác lúc lưu."""
    def content(message):
        try:
            return {k: v for k, v in json.loads(message.content).items() if k not in ignore}
        except ValueError:  # câu báo lỗi, không phải JSON
            return message.content

    tools = {t.name: t for t in tools}
    results = {m.tool_call_id: m for m in messages if isinstance(m, ToolMessage)}
    changed = []
    for call in [c for m in messages for c in getattr(m, "tool_calls", [])]:
        old = results.get(call["id"])
        if call["name"] not in READ_ONLY or old is None or (old.artifact or {}).get("blocked_by"):
            continue  # không gọi lại tool có side effect, tool chưa có kết quả, hoặc tool đã bị chặn
        new = tools[call["name"]].invoke({**call, "type": "tool_call"})
        if (content(new), new.status) != (content(old), old.status) and call["name"] not in changed:
            changed.append(call["name"])
    return changed


def check(saver, email_id, tools):
    """Quyết định làm gì với checkpoint của email này. Trả về (kết luận, tên các tool có kết quả đã đổi).

    none: chưa có gì để chạy tiếp.
    finished: đã viết xong thư, trả lại đúng lá thư đó.
    acted: tool có side effect đã chạy xong. Viết nốt thư theo những gì đã lưu, vì trong đó có lý do của việc đã làm.
    same, changed: chưa có side effect, và kết quả tra lại giống hay khác lúc lưu.
    """
    messages = saved_messages(saver, email_id)
    if not messages:
        return "none", []
    finished = isinstance(messages[-1], AIMessage) and not messages[-1].tool_calls
    acted = any(isinstance(m, ToolMessage) and m.name in SIDE_EFFECT and m.status == "success" for m in messages)
    if finished or acted:  # đề xuất đang chờ là do chính agent vừa tạo, nên không tính là dữ liệu đã đổi
        return "finished" if finished else "acted", changed_tools(messages, tools, ignore=("pending_proposal",))
    changed = changed_tools(messages, tools)
    return "changed" if changed else "same", changed


def handle_saved(db, email_id, model, saves, trace_folder=None, planner=make_plan, limit_options=None, guards=(), replanner=None, **options):
    """Như handle_mail của bài 22, thêm phần lưu và chạy tiếp. Mỗi email có một thread_id riêng, chính là email_id.

    guards: middleware kiểm tra thêm, ví dụ quyền của từng tool ở bài 25.
    """
    limits = SavedLimits(saves, email_id, **(limit_options or {}))
    with Trace(email_id, trace_folder) as trace, SqliteSaver.from_conn_string(str(saves)) as saver:
        shop = SecureShop(db, email_id)
        with server_tools(db, email_id) as tools:
            found, changed = check(saver, email_id, tools)
            trace.add("checkpoint", found=found, changed_tools=changed)
            if found == "changed":  # quyết định cũ dựa trên dữ liệu cũ, nên bỏ hết và làm lại từ đầu
                saver.delete_thread(email_id)
            elif changed:  # thư dựa trên dữ liệu cũ và có thể đã có đề xuất, nên để người quyết định
                note = f"Kết quả {', '.join(changed)} đã khác so với lúc agent tra cứu, hãy kiểm tra trước khi duyệt"
                if note not in limits.reasons:
                    limits.reasons.append(note)
            if found != "finished":  # xem lại thư đã viết xong thì không tính là một lần chạy
                limits.start(from_scratch=found == "changed")
            if limits.starts > MAX_STARTS:
                reasons = [*limits.reasons, f"đã bật lại quá {MAX_STARTS} lần mà vẫn chưa xong"]
                trace.end("needs_staff", reasons, usd=round(limits.spent, 6))
                return {"answer": None, "needs_staff": reasons, "staff_note": staff_note(shop.body, reasons, shop)}
            gate = PlanGate(shop.body, shop, model, limits, trace, planner, replanner)
            for guard in guards:  # để guard ghi được trace, tính được tiền và đọc được plan, ví dụ compaction ở bài 26
                guard.trace, guard.limits, guard.gate = trace, limits, gate
            result = handle(shop.body, model, tools=tools, limits=limits, shop=shop, trace=trace, checkpointer=saver,
                            thread_id=email_id, resume=found in ("same", "acted", "finished"), extra=[*guards, gate, AnswerFields()], **options)
            return {**result, "answer": result["answer"] and read_answer(result["answer"])[0]}
