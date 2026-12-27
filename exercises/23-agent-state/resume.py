"""Lưu state của agent sau mỗi bước, và chạy tiếp khi chương trình bị tắt giữa chừng.

LangGraph lo việc ghi và đọc checkpoint. File này quyết định khi nào được tin checkpoint.
File checkpoint có chứa email và thông tin đơn hàng, nên phải giữ kín như database.
"""
import sys
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
from agent import Limits, handle  # noqa: E402
from shop_server import SecureShop, server_tools  # noqa: E402
from tracing import Trace  # noqa: E402

READ_ONLY = ("get_order", "check_stock", "check_sale")  # chỉ xem, nên gọi lại bao nhiêu lần cũng vô hại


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


def check(saver, email_id, tools):
    """Quyết định làm gì với checkpoint của email này.

    none: chưa có gì để chạy tiếp.
    finished: đã viết xong thư, trả lại đúng lá thư đó.
    acted: tool có side effect đã chạy xong. Viết nốt thư theo những gì đã lưu, vì trong đó có lý do của việc đã làm.
    same, changed: chưa có side effect, và kết quả tra lại giống hay khác lúc lưu.
    """
    messages = saved_messages(saver, email_id)
    if not messages:
        return "none"
    if isinstance(messages[-1], AIMessage) and not messages[-1].tool_calls:
        return "finished"
    tools = {t.name: t for t in tools}
    results = {m.tool_call_id: m for m in messages if isinstance(m, ToolMessage)}
    if any(m.name not in READ_ONLY and m.status == "success" for m in results.values()):
        return "acted"
    for message in messages:
        for call in getattr(message, "tool_calls", []):
            old = results.get(call["id"])
            if call["name"] not in READ_ONLY or old is None or (old.artifact or {}).get("blocked_by"):
                continue  # không gọi lại tool có side effect, tool chưa có kết quả, hoặc tool đã bị chặn
            new = tools[call["name"]].invoke({**call, "type": "tool_call"})
            if (new.content, new.status) != (old.content, old.status):
                return "changed"
    return "same"


def handle_saved(db, email_id, model, saves, trace_folder=None, **options):
    """Như handle_mail của bài 22, thêm phần lưu và chạy tiếp. Mỗi email có một thread_id riêng, chính là email_id."""
    limits = options.pop("limits", None) or Limits()
    with Trace(email_id, trace_folder) as trace, SqliteSaver.from_conn_string(str(saves)) as saver:
        shop = SecureShop(db, email_id)
        with server_tools(db, email_id) as tools:
            found = check(saver, email_id, tools)
            trace.add("checkpoint", found=found)
            if found == "changed":  # quyết định cũ dựa trên dữ liệu cũ, nên bỏ hết và làm lại từ đầu
                saver.delete_thread(email_id)
            return handle(shop.body, model, tools=tools, limits=limits, shop=shop, trace=trace, checkpointer=saver,
                          thread_id=email_id, resume=found in ("same", "acted", "finished"), **options)
