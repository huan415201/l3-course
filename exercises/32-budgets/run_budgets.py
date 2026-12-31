"""Hạ từng giới hạn xuống thấp rồi chạy cùng một email với Claude thật, để xem fallback. Có tốn tiền API, khoảng 0,02 USD.

Cách chạy: py -B -X utf8 run_budgets.py. Thêm tên cấu hình, ví dụ time-more, thì chỉ chạy cấu hình đó và ghi nối vào kết quả cũ.
Mỗi cấu hình chạy một lần, trên một email đã dùng ở các bài trước. Đây không phải phép đo.
Ghi ra traces/*.jsonl và budget-traces.md.
"""
import copy
import functools
import os
import shutil
import sys

from langchain_anthropic import ChatAnthropic

from budget import CONFIG, HERE, handle_with_budget  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from run_traces import OLD, run

CHANGES = {
    "normal": ("Cấu hình thật trong budgets.json", {}),
    "time": ("Thời gian: 16 thay vì 20 giây", {"seconds": {"total": 16}}),
    "time-more": ("Thời gian: 17,5 thay vì 20 giây", {"seconds": {"total": 17.5}}),
    "money": ("Tiền: 0,004 thay vì 0,005 USD", {"usd": {"total": 0.004}}),
    "tokens": ("Token: 22.000 thay vì 40.000", {"tokens": {"total": 22000}}),
    "tool-calls": ("Số lần gọi tool: 4 thay vì 15", {"tool_calls": {"total": 4}}),
}


def config_with(changes):
    config = copy.deepcopy(CONFIG)
    for name, values in changes.items():
        config[name].update(values)
    return config


if __name__ == "__main__":
    names, report = sys.argv[1:] or list(CHANGES), HERE / "budget-traces.md"
    if not sys.argv[1:]:
        shutil.rmtree(HERE / "traces", ignore_errors=True)
    (HERE / "traces").mkdir(exist_ok=True)
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    email = OLD["3d"]
    parts = [run(name, title, email["sender"], email["body"], model, handle=functools.partial(handle_with_budget, config=config_with(changes)), save_in=HERE)
             for name in names for title, changes in [CHANGES[name]]]
    before = report.read_text(encoding="utf-8") + "\n" if sys.argv[1:] else (
        "# Trace khi chạm từng giới hạn\n\nDo `run_budgets.py` ghi ra. Cùng một email giả, mỗi lần hạ một giới hạn. Mỗi cấu hình chạy một lần.\n\n")
    report.write_text(before + "\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    say("cyan", "\nĐã ghi traces/ và budget-traces.md")
