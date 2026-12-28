"""Lập lại plan: viết lại những việc không thể xong theo plan cũ, từ những gì agent đã tra được.

Model chỉ đề xuất. Code bỏ qua thay đổi nào làm mất việc, đổi sang tool khác, hoặc đụng tới việc hoàn tiền.
"""
import html
import json
import sys
from pathlib import Path

import anthropic
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "25-tool-belt"))
import permissions  # noqa: E402, F401  (thêm đường dẫn tới bài 22 và 23)
from planning import MAX_PLAN_TOKENS, DoneWhen  # noqa: E402
from structured import ask_structured  # noqa: E402
from tools import plain  # noqa: E402

from compaction import results  # noqa: E402

PROMPT = (HERE / "replan.v1.md").read_text(encoding="utf-8")


class Rewritten(BaseModel):
    id: int
    task: str
    done_when: DoneWhen


class Changes(BaseModel):
    steps: list[Rewritten]


def tagged(tag, text):
    return f"<{tag}>\n{html.escape(text, quote=False)}\n</{tag}>"


def allowed(missing, proposed, known):
    """Chỉ nhận thay đổi hợp lệ, với tên game có thật trong known (email và kết quả tool). Việc không có trong kết quả thì giữ nguyên bản cũ, nên không việc nào biến mất."""
    old, kept = {s["id"]: s for s in missing}, {}
    for step in proposed:
        before = old.get(step["id"])
        if before is None or before["done_when"]["tool"] in ("propose_refund", "none") or step["done_when"]["tool"] != before["done_when"]["tool"]:
            continue
        if not all(plain(p) and plain(p) in plain(known) for p in step["done_when"]["products"]):
            continue
        if step["done_when"] != before["done_when"]:
            kept[step["id"]] = {"task": step["task"], "done_when": step["done_when"], "old_task": before["task"]}
    return kept


def rewrite_steps(model, email, missing, messages, timeout):
    """Trả về ({id: phần thay đổi}, usage). Lỗi thì coi như không đổi gì, và cửa kiểm tra chuyển cho nhân viên như trước."""
    steps = json.dumps([{k: s[k] for k in ("id", "task", "done_when")} for s in missing], ensure_ascii=False)
    found = "\n".join(f"{call}: {text}" for call, text in results(messages).items())
    try:
        changes, raw = ask_structured(model, Changes, [("system", PROMPT), ("human", "\n".join(
            [tagged("email", email), tagged("steps", steps), tagged("tool_results", found)]))], timeout, MAX_PLAN_TOKENS)
    except anthropic.APIError:
        return {}, {}
    usage = raw.usage_metadata or {}
    if changes is None:
        return {}, usage
    return allowed(missing, [s.model_dump() for s in changes.steps], email + "\n" + found), usage
