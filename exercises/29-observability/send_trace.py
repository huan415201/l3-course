"""Gửi trace lên LangSmith, sau khi đã thay địa chỉ email và số thẻ bằng nhãn.

Việc che diễn ra trên máy này, trước khi dữ liệu được gửi. Code chỉ nhận ra thứ có hình dạng cố định, nên tên người và địa chỉ nhà
vẫn được gửi nguyên văn. Vì vậy chỉ dùng cho email giả của khóa học. Có khách thật thì phải ẩn toàn bộ nội dung.
"""
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path

from langsmith import Client, trace
from langsmith.run_helpers import tracing_context

import send_paths  # noqa: F401  (thêm đường dẫn tới các bài trước, nên đứng trước ba dòng dưới)
from progress import CARD
from subagents import handle_guarded
from versions import versions

API_URL = "https://apac.api.smith.langchain.com"  # region APAC. Sai region thì key không được chấp nhận
PROJECT = "game-shop-agent"
LABELS = [(re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"), (CARD, "<số thẻ>"),
          (re.compile(r"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\s\"']+"), r"\1<người dùng>")]  # nội dung lỗi có đường dẫn file


def hide(value):
    """Đi hết mọi lớp lồng nhau, kể cả tên field. Bộ che có sẵn của LangSmith mặc định dừng ở 10 lớp."""
    if isinstance(value, str):
        for pattern, label in LABELS:
            value = pattern.sub(label, value)
        return value
    if isinstance(value, dict):
        return {hide(key): hide(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [hide(item) for item in value]
    return value


def make_client(**options):
    options = {"api_key": os.environ.get("LANGSMITH_API_KEY"), **options}
    if not options["api_key"]:
        raise SystemExit("Chưa có LANGSMITH_API_KEY trong biến môi trường.")
    return Client(api_url=API_URL, anonymizer=hide, omit_traced_runtime_info=True, **options)


@contextmanager
def tracing(client, email_id):
    """Chỉ những gì chạy trong khối with này mới được gửi. Trả về run gốc của lần xử lý email."""
    with tracing_context(enabled=True, client=client, project_name=PROJECT, metadata={"email_id": email_id, **versions()}):
        with trace("handle_email", run_type="chain", inputs={"email_id": email_id}, client=client, project_name=PROJECT) as run:
            yield run


def own_events(folder):
    """Những sự kiện chỉ code của mình biết, như cửa kiểm tra, tool bị chặn và lý do dừng. Bước model và tool chạy bình thường thì đã có trong trace.

    Lấy từ trace JSON của bài 22, vốn không chứa lời khách, input hay kết quả của tool.
    """
    lines = [line for path in sorted(Path(folder).glob("*.jsonl")) for line in path.read_text(encoding="utf-8").splitlines()]
    events = [{k: v for k, v in json.loads(line).items() if k != "run"} for line in lines]
    return [e for e in events if e["type"] not in ("model", "tool") or "error" in e or e.get("status", "success") != "success"]


def handle_traced(client, db, email_id, *args, **options):
    """Như handle_guarded của bài 27, thêm việc gửi trace. Trả về (kết quả, mã trace)."""
    with tracing(client, email_id) as run, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        result = handle_guarded(db, email_id, *args, trace_folder=folder, **options)
        run.end(outputs={"answer": result["answer"], "needs_staff": result["needs_staff"],  # không gửi staff_note, vì có email gốc
                         "events": own_events(folder)})
    return result, run.trace_id
