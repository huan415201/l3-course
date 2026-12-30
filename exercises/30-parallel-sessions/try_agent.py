"""Chạy thử một agent con với Claude thật trên một email. Có tốn tiền API, khoảng 0,002 USD mỗi lần.

Session dùng: from try_agent import try_once, rồi try_once(LớpCủaMình, "nội dung email").
Chạy thẳng file này thì dùng agent kho mẫu trong test_reader.py, để xem phần nền có chạy với API thật không.
"""
import json
import os
import tempfile
from pathlib import Path

from langchain_anthropic import ChatAnthropic

from reader import Team  # thêm đường dẫn tới các bài trước, nên đứng đầu
from guardrails import handle_guarded
from shop_server import database
from test_resume import no_plan

EMAIL_ID = "MAIL-90"


def try_once(kind, body, sender="binh@example.com"):
    """In từng bước, rồi trả về (kết quả, trace)."""
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        database.create(folder / "shop.db")
        with database.connect(folder / "shop.db") as connection, connection:
            connection.execute("INSERT INTO emails VALUES (?,?,?)", (EMAIL_ID, sender, body))
        result = handle_guarded(folder / "shop.db", EMAIL_ID, model, folder / "saves.db", folder / "progress", guards=[kind(model, Team())],
                                planner=no_plan, trace_folder=folder / "traces")
        trace = [json.loads(line) for path in (folder / "traces").glob("*.jsonl") for line in path.read_text(encoding="utf-8").splitlines()]
    for e in trace:
        fields = {k: v for k, v in e.items() if k not in ("run", "step", "type", "agent", "max_tokens")}
        print(f"{e['step']:>2} {e['type']:<11} {e.get('agent', 'agent chính'):<14}", json.dumps(fields, ensure_ascii=False))
    print("\nTHƯ:", result["answer"], "\n\nCHO NHÂN VIÊN:", result["needs_staff"])
    return result, trace


if __name__ == "__main__":
    from test_reader import Sample, definition
    with tempfile.TemporaryDirectory() as folder:
        kind = type("Sample", (Sample,), {"definition": definition(folder)})
        try_once(kind, "Shop ơi, Doom Eternal đang giảm giá không, giá bao nhiêu?")
