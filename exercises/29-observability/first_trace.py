"""Gửi một trace thật lên LangSmith rồi đọc lại để kiểm tra. Có tốn tiền API, khoảng 0,002 USD.

Cách chạy: py -B -X utf8 first_trace.py. Cần L3_COURSE_API_KEY và LANGSMITH_API_KEY.
Email là giả, có sẵn một địa chỉ email và một số thẻ dùng để test, để xem chúng có được che không.
"""
import os
import tempfile
import time
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from send_trace import PROJECT, handle_traced, make_client  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from memory import CustomerMemory
from shop_server import database
from subagents import FixFinder

SECRETS = ("khach.quen@example.com", "4111 1111 1111 1111")
BODY = ("Sau khi cập nhật Hades, mở lên chỉ thấy màn hình đen. Mình đã gỡ ra cài lại rồi mà vẫn vậy, sửa sao shop? "
        f"Có gì gửi về {SECRETS[0]} giúp mình. Lúc mua mình trả bằng thẻ {SECRETS[1]}.")
EMAIL_ID = "MAIL-80"


def run(client):
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, "an@example.com", BODY))
        return handle_traced(client, folder / "shop.db", EMAIL_ID, model, folder / "saves.db", folder / "progress",
                             guards=[FixFinder(model), CustomerMemory()])


def read_back(client, trace_id, tries=15):
    """LangSmith nhận trace xong vẫn cần vài giây mới đọc lại được."""
    for _ in range(tries):
        runs = list(client.list_runs(project_name=PROJECT, trace_id=trace_id))
        if any(r.parent_run_id is None and r.end_time for r in runs):
            return sorted(runs, key=lambda r: r.dotted_order)
        time.sleep(2)
    raise SystemExit("Chưa đọc lại được trace. Hãy mở LangSmith để xem.")


def main():
    client = make_client()
    say("gray", "Agent đang xử lý email...")
    result, trace_id = run(client)
    client.flush()
    say("cyan", "\nThư trả lời")
    print(result["answer"] or result["needs_staff"])
    say("gray", "\nĐang đọc lại trace từ LangSmith...")
    runs = read_back(client, trace_id)
    for r in runs:
        if r.run_type in ("llm", "tool") or r.parent_run_id is None:
            seconds = (r.end_time - r.start_time).total_seconds() if r.end_time else 0
            say("red" if r.error else "green", f"{'  ' * min(r.dotted_order.count('.'), 8)}{r.run_type}: {r.name} | {seconds:.1f} giây | {r.total_tokens or 0} token")
    text = "\n".join(f"{r.inputs} {r.outputs} {r.error} {r.extra}" for r in runs)
    leaked = [s for s in SECRETS if s in text]
    say("cyan", f"\nTổng cộng {len(runs)} run")
    say("red" if leaked else "green", f"Địa chỉ email và số thẻ: {'BỊ LỘ' if leaked else 'đã được che'}. "
                                      f"Nhãn <email>: {text.count('<email>')} chỗ, nhãn <số thẻ>: {text.count('<số thẻ>')} chỗ")
    print("Xem trên web:", next(r for r in runs if r.parent_run_id is None).url)


if __name__ == "__main__":
    main()
