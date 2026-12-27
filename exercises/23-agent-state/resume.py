"""Lưu state của agent sau mỗi bước, và chạy tiếp khi chương trình bị tắt giữa chừng.

LangGraph lo việc ghi và đọc checkpoint. File này quyết định khi nào được tin checkpoint.
File checkpoint có chứa email và thông tin đơn hàng, nên phải giữ kín như database.
"""
import json
import sys
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
from agent import Limits, handle  # noqa: E402
from shop_server import SecureShop, server_tools  # noqa: E402
from tracing import Trace  # noqa: E402

from planning import PlanGate, make_plan  # noqa: E402

READ_ONLY = ("get_order", "check_stock", "check_sale")  # chỉ xem, nên gọi lại bao nhiêu lần cũng vô hại
SIDE_EFFECT = ("propose_refund",)  # thay đổi dữ liệu của cửa hàng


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


def handle_saved(db, email_id, model, saves, trace_folder=None, planner=make_plan, **options):
    """Như handle_mail của bài 22, thêm phần lưu và chạy tiếp. Mỗi email có một thread_id riêng, chính là email_id."""
    limits = options.pop("limits", None) or Limits()
    with Trace(email_id, trace_folder) as trace, SqliteSaver.from_conn_string(str(saves)) as saver:
        shop = SecureShop(db, email_id)
        with server_tools(db, email_id) as tools:
            found, changed = check(saver, email_id, tools)
            trace.add("checkpoint", found=found, changed_tools=changed)
            if found == "changed":  # quyết định cũ dựa trên dữ liệu cũ, nên bỏ hết và làm lại từ đầu
                saver.delete_thread(email_id)
            elif changed:  # thư dựa trên dữ liệu cũ và có thể đã có đề xuất, nên để người quyết định
                limits.reasons.append(f"Kết quả {', '.join(changed)} đã khác so với lúc agent tra cứu, hãy kiểm tra trước khi duyệt")
            gate = PlanGate(shop.body, shop, model, limits, trace, planner)
            return handle(shop.body, model, tools=tools, limits=limits, shop=shop, trace=trace, checkpointer=saver,
                          thread_id=email_id, resume=found in ("same", "acted", "finished"), extra=[gate], **options)
