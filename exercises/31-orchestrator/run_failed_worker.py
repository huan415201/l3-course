"""Cố ý làm hỏng worker kho với Claude thật, để xem thư có nêu đúng phần chưa kiểm tra được không. Có tốn tiền API, khoảng 0,01 USD.

Cách chạy: py -B -X utf8 run_failed_worker.py. Worker kho chỉ được 0,5 giây thay vì 8, nên lần gọi model đầu tiên của nó hết giờ thật.
Mỗi email chạy một lần, và email đều đã dùng ở các bài trước. Ghi ra traces-failed/*.jsonl và failed-worker-traces.md.
"""
import os
import shutil

from langchain_anthropic import ChatAnthropic

from orchestrator import HERE, Run, StockReader, Team  # thêm đường dẫn tới các bài trước, nên đứng đầu
from first_try import say
from run_traces import OLD, run


class SlowStock(Run):
    def reader(self, kind):
        worker = super().reader(kind)
        if kind is StockReader:
            worker.team = Team(seconds=0.5)
        return worker


EMAILS = {"three-requests": ("Ba yêu cầu, worker kho hết giờ", OLD["3a"]["sender"], OLD["3a"]["body"]),
          "only-stock": ("Hai yêu cầu đều cần worker kho, nên mọi việc đều hỏng", "chi@example.com",
                         "Super Mario Odyssey còn hàng không shop? Hades giá bao nhiêu vậy?")}

if __name__ == "__main__":
    shutil.rmtree(HERE / "traces-failed", ignore_errors=True)
    (HERE / "traces-failed").mkdir()
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=os.environ["L3_COURSE_API_KEY"], max_retries=0)
    parts = [run(name, *email, model, into="traces-failed", make_run=SlowStock) for name, email in EMAILS.items()]
    (HERE / "failed-worker-traces.md").write_text(
        "# Trace khi worker kho bị hỏng\n\nDo `run_failed_worker.py` ghi ra. Worker kho chỉ được 0,5 giây, nên hết giờ. Email giả, mỗi email chạy một lần.\n\n"
        + "\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    say("cyan", "\nĐã ghi traces-failed/ và failed-worker-traces.md")
