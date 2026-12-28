"""Đọc một trace từ LangSmith và in các bước chính. Chỉ đọc, không gọi model.

Cách chạy: py -B -X utf8 read_trace.py <mã trace>. Mã trace nằm ở cuối địa chỉ trang, sau trace_id=.
"""
import asyncio
import sys
import time
from datetime import datetime, timedelta, timezone

from send_trace import PROJECT, make_client  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say

FIELDS = ["ID", "NAME", "RUN_TYPE", "STATUS", "START_TIME", "END_TIME", "TOTAL_TOKENS", "ERROR", "INPUTS", "OUTPUTS", "EXTRA", "METADATA",
          "PARENT_RUN_IDS", "DOTTED_ORDER", "APP_PATH"]  # chỉ những field được chọn mới có trong kết quả
DAYS = 14  # không ghi thì LangSmith chỉ tìm trong 1 ngày gần nhất


async def query(client, trace_id):
    project = await client.aread_project(project_name=PROJECT)
    since = datetime.now(timezone.utc) - timedelta(days=DAYS)
    found = client.runs.query(project_ids=[str(project.id)], trace_id=str(trace_id), min_start_time=since, selects=FIELDS,
                              include_subtree_usage=True, page_size=1000)
    return [run async for run in found]


def read_trace(client, trace_id, tries=15):
    """Các run theo thứ tự cây. LangSmith nhận trace xong vẫn cần vài giây mới đọc lại được."""
    for _ in range(tries):
        runs = asyncio.run(query(client, trace_id))
        if any(not r.parent_run_ids and r.end_time for r in runs):
            return sorted(runs, key=lambda r: r.dotted_order)
        time.sleep(2)
    raise SystemExit("Chưa đọc được trace này. Hãy mở LangSmith để xem.")


def tokens(run, runs):
    """Cộng từ các lần gọi model bên trong, vì LangSmith cần vài phút mới có tổng đúng cho run cha."""
    return sum(r.total_tokens or 0 for r in runs if r.run_type == "llm" and run.id in (r.id, *(r.parent_run_ids or [])))


def show(runs):
    for r in runs:
        if r.run_type in ("llm", "tool") or not r.parent_run_ids:
            seconds = (r.end_time - r.start_time).total_seconds() if r.end_time else 0
            say("red" if r.error else "green",
                f"{'  ' * min(len(r.parent_run_ids or []), 8)}{r.run_type}: {r.name} | {seconds:.1f} giây | {tokens(r, runs)} token")
    say("cyan", f"\nTổng cộng {len(runs)} run")
    root = runs[0]
    say("cyan", "\nPhiên bản")
    for name in ("commit", "uncommitted", "system_prompt", "plan_prompt", "replan_prompt", "harness", "fix_finder"):
        print(f"  {name}: {(root.metadata or {}).get(name, 'không ghi')}")
    say("cyan", "\nSự kiện của mình")
    for event in (root.outputs or {}).get("events", []):
        print("  " + " | ".join(f"{k}: {v}" for k, v in event.items() if k != "step"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    show(read_trace(make_client(), sys.argv[1]))
