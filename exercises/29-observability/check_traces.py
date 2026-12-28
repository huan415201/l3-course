"""Đọc các trace gần đây trên LangSmith và báo mọi lần gọi model thiếu giới hạn. Chỉ đọc, không gọi model.

Cách chạy: py -B -X utf8 check_traces.py [số ngày]. Không ghi thì xem 1 ngày gần nhất. Có lỗi thì kết thúc với mã 1.
Script chỉ phát hiện sau khi đã chạy, không chặn trước. Xem root-cause.md.
"""
import asyncio
import sys
from datetime import datetime, timedelta, timezone

from send_trace import PROJECT, make_client  # thêm đường dẫn tới các bài trước, nên đứng đầu
from agent import MAX_LENGTH_RETRIES, MAX_SECONDS, MAX_TOKENS
from first_try import say

MOST_TOKENS = MAX_TOKENS * 2 ** MAX_LENGTH_RETRIES  # thư bị cắt thì được gọi lại với giới hạn gấp đôi


def problems(extra):
    """Các giới hạn bị thiếu hoặc quá lớn trong một lần gọi model, tính theo những gì trace ghi là đã gửi."""
    sent = (extra or {}).get("invocation_params")
    if not sent:
        return ["trace không ghi tham số, nên không kiểm tra được"]
    tokens, timeout, found = sent.get("max_tokens"), sent.get("timeout"), []
    if tokens is None or tokens > MOST_TOKENS:
        found.append(f"max_tokens là {tokens}, tối đa được phép {MOST_TOKENS}")
    if timeout is None or timeout > MAX_SECONDS:
        found.append(f"timeout là {timeout}, tối đa được phép {MAX_SECONDS} giây")
    return found


async def model_calls(client, days):
    project = await client.aread_project(project_name=PROJECT)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    found = client.runs.query(project_ids=[str(project.id)], run_type="LLM", min_start_time=since, page_size=1000,
                              selects=["ID", "TRACE_ID", "START_TIME", "EXTRA"])
    return sorted([run async for run in found], key=lambda run: run.start_time)


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    runs = asyncio.run(model_calls(make_client(), days))
    if not runs:
        raise SystemExit(f"Không có lần gọi model nào trong {days} ngày gần nhất, nên chưa kết luận được gì.")
    bad = [(run, found) for run in runs if (found := problems(run.extra))]
    for run, found in bad:
        say("red", f"{run.start_time:%d/%m %H:%M} UTC | trace {run.trace_id}")
        print("   " + "; ".join(found))
    traces = len({run.trace_id for run in runs})
    say("red" if bad else "green", f"\n{len(bad)}/{len(runs)} lần gọi model thiếu giới hạn, trong {traces} trace của {days} ngày gần nhất")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
