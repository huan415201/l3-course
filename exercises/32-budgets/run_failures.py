"""Cố ý tạo ra vài lỗi trong failures.md khi chạy với Claude thật. Có tốn tiền API, khoảng 0,01 USD. Mất khoảng 80 giây.

Cách chạy: py -B -X utf8 run_failures.py. Mỗi trường hợp chạy một lần, trên một email đã dùng ở các bài trước. Đây không phải phép đo.
Mất kết nối ở worker là lỗi do code tạo ra. Key sai và API hỏng hẳn là lỗi thật: gọi bằng key sai, và gọi tới một địa chỉ không có server.
Ghi ra traces-failures/*.jsonl và failure-traces.md.
"""
import functools
import os
import shutil
import time

import anthropic
import httpx
from langchain_anthropic import ChatAnthropic

from budget import HERE, handle_with_budget  # thêm đường dẫn tới các bài trước, nên đứng đầu
from failures import RULES, Breaker
from first_try import say
from run_traces import OLD, run

FOLDER = "traces-failures"


class LosesConnection(ChatAnthropic):
    """Claude thật, nhưng worker tra cách sửa lỗi bị mất kết nối trong vài lần gọi đầu."""
    times: int = 0

    def _generate(self, messages, *args, **kwargs):
        if self.times > 0 and len(messages) > 1 and '"need": "fix"' in messages[1].text and "<brief>" in messages[1].text:
            self.times -= 1
            raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
        return super()._generate(messages, *args, **kwargs)


def claude(kind=ChatAnthropic, **options):
    return kind(**{"model": "claude-haiku-5-5", "api_key": os.environ["L3_COURSE_API_KEY"], "max_retries": 0, **options})


if __name__ == "__main__":
    shutil.rmtree(HERE / FOLDER, ignore_errors=True)
    (HERE / FOLDER).mkdir()
    email, parts = OLD["3a"], []

    def send(name, title, model, breaker):
        parts.append(run(name, title, email["sender"], email["body"], model, into=FOLDER, save_in=HERE,
                         handle=functools.partial(handle_with_budget, breaker=breaker)))

    send("1-once", "Lỗi 1: một worker mất kết nối một lần", claude(LosesConnection, times=1), Breaker())
    send("2-forever", "Lỗi 2: một worker mất kết nối mãi", claude(LosesConnection, times=99), Breaker())
    send("4-bad-key", "Lỗi 4: key không hợp lệ", claude(api_key="key-sai"), Breaker())
    breaker, dead = Breaker(), claude(base_url="http://127.0.0.1:9")
    for n in (1, 2, 3):
        send(f"7-api-down-{n}", f"Lỗi 7: API hỏng hẳn, email thứ {n}", dead, breaker)
    say("cyan", f"\nChờ {RULES['breaker']['rest_seconds']} giây, rồi cho API chạy lại")
    time.sleep(RULES["breaker"]["rest_seconds"])
    send("8-api-back", "Lỗi 8: API chạy lại sau thời gian nghỉ", claude(), breaker)
    (HERE / "failure-traces.md").write_text(
        "# Trace khi cố ý tạo ra lỗi\n\nDo `run_failures.py` ghi ra. Cùng một email giả, mỗi trường hợp chạy một lần.\n\n"
        + "\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    say("cyan", "\nĐã ghi traces-failures/ và failure-traces.md")
