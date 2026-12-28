"""Bước gửi thư. Code luôn dừng lại cho nhân viên xem thư, đồng ý rồi mới gửi. Model không có tool này. Gửi thư là giả lập.

LangGraph lo việc dừng: interrupt() lưu state xuống ổ đĩa, nên nhân viên có thể trả lời sau nhiều giờ, ở một lần chạy khác.
"""
import hashlib
from typing import TypedDict

import permissions  # noqa: F401  (thêm đường dẫn tới bài 22 và 23)
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from shop_server import database
from tracing import Trace

# Một email chỉ có một quyết định. Sổ chỉ ghi thêm, giống sổ duyệt hoàn tiền ở bài 24.
TABLES = """
CREATE TABLE IF NOT EXISTS reply_decisions (email_id TEXT PRIMARY KEY REFERENCES emails, time TEXT NOT NULL, staff_id TEXT NOT NULL,
    decision TEXT NOT NULL, reason TEXT NOT NULL, letter_sha256 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS outbox (email_id TEXT PRIMARY KEY REFERENCES emails, time TEXT NOT NULL, letter TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS replies_no_update BEFORE UPDATE ON reply_decisions BEGIN SELECT RAISE(ABORT, 'sổ duyệt không được sửa'); END;
CREATE TRIGGER IF NOT EXISTS replies_no_delete BEFORE DELETE ON reply_decisions BEGIN SELECT RAISE(ABORT, 'sổ duyệt không được xóa'); END;
"""


class Refused(Exception):
    """Quyết định không hợp lệ nên chưa có gì thay đổi."""


class Reply(TypedDict, total=False):
    email_id: str
    letter: str
    notes: list[str]
    decision: dict


def build(db_path, saver):
    def ask_staff(state):
        # Khi có câu trả lời, LangGraph chạy lại hàm này từ đầu, nên trước interrupt() không được làm gì có side effect.
        return {"decision": interrupt({"letter": state["letter"], "notes": state["notes"]})}

    def carry_out(state):
        """Ghi sổ và gửi trong cùng một transaction. Chạy lại sau khi sập cũng không gửi hai lần."""
        d, email_id, letter = state["decision"], state["email_id"], state["letter"]
        with database.connect(db_path) as db:
            db.executescript(TABLES)
            with db:
                new = db.execute("INSERT OR IGNORE INTO reply_decisions VALUES (?,?,?,?,?,?)",
                                 (email_id, database.now(), d["staff_id"], d["decision"], d["reason"],
                                  hashlib.sha256(letter.encode()).hexdigest())).rowcount
                if new and d["decision"] == "approved":
                    db.execute("INSERT INTO outbox VALUES (?,?,?)", (email_id, database.now(), letter))
                saved = db.execute("SELECT staff_id, decision, reason FROM reply_decisions WHERE email_id = ?", (email_id,)).fetchone()
        if saved != (d["staff_id"], d["decision"], d["reason"]):
            raise Refused("thư này đã có người khác quyết định rồi")
        return {}

    graph = StateGraph(Reply)
    graph.add_node("ask_staff", ask_staff)
    graph.add_node("carry_out", carry_out)
    graph.add_edge(START, "ask_staff")
    graph.add_edge("ask_staff", "carry_out")
    graph.add_edge("carry_out", END)
    return graph.compile(checkpointer=saver)


def options(email_id):
    return {"configurable": {"thread_id": f"{email_id}:reply"}}


def ask_to_send(db_path, saves, email_id, result, trace_folder=None):
    """Tạo approval prompt cho một lá thư. Trả về những gì nhân viên cần xem. Không có thư thì trả về None."""
    if not result["answer"]:
        return None
    with Trace(email_id, trace_folder) as trace, SqliteSaver.from_conn_string(str(saves)) as saver:
        graph, config = build(db_path, saver), options(email_id)
        state = graph.get_state(config)
        if state.values and not state.next:
            raise Refused("thư này đã được quyết định rồi")
        if not state.next:
            graph.invoke({"email_id": email_id, "letter": result["answer"], "notes": result["needs_staff"]}, config, durability="sync")
            state = graph.get_state(config)
        trace.add("approval_prompt", action="send_reply", letter_chars=len(state.values["letter"]), notes=len(state.values["notes"]))
        trace.end("waiting_for_staff")
        return {"letter": state.values["letter"], "notes": state.values["notes"]}


def answer_prompt(db_path, saves, email_id, staff_id, decision, reason="", trace_folder=None):
    """Nhân viên trả lời approval prompt. Thư được gửi chính là thư đã lưu lúc hỏi, không nhận thư từ người gọi."""
    if decision not in ("approved", "rejected") or not staff_id.strip():
        raise Refused("cần mã nhân viên, và quyết định phải là approved hoặc rejected")
    if decision == "rejected" and not reason.strip():
        raise Refused("từ chối thì phải có lý do")
    with Trace(email_id, trace_folder) as trace, SqliteSaver.from_conn_string(str(saves)) as saver:
        graph, config = build(db_path, saver), options(email_id)
        if not graph.get_state(config).next:
            raise Refused("không có thư nào của email này đang chờ duyệt")
        trace.add("approval_decision", action="send_reply", staff_id=staff_id, decision=decision)
        wanted = {"staff_id": staff_id, "decision": decision, "reason": reason}
        done = graph.invoke(Command(resume=wanted), config, durability="sync")
        if done["decision"] != wanted:  # lần trước bị sập sau khi đã có quyết định, nên quyết định đó được làm nốt
            raise Refused("thư này đã có quyết định trước đó, và quyết định đó đã được thực hiện")
        trace.end("sent" if decision == "approved" else "not_sent")


def outbox(db_path):
    with database.connect(db_path) as db:
        db.executescript(TABLES)
        return db.execute("SELECT email_id, letter FROM outbox").fetchall()
