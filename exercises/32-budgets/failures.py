"""Circuit breaker: tạm ngừng gọi API khi API hỏng liên tiếp. Các con số nằm trong failures.json, giải thích trong failures.md."""
import json
import threading
import time
from pathlib import Path

RULES = json.loads((Path(__file__).resolve().parent / "failures.json").read_text(encoding="utf-8"))


class Breaker:
    """Dùng chung cho mọi email, vì nó theo dõi API chứ không theo dõi một email.

    closed: cho gọi. open: không cho gọi. half_open: đã nghỉ đủ, cho đúng một lời gọi đi thử.
    """

    def __init__(self, rules=RULES["breaker"], clock=time.monotonic):
        self.most, self.rest, self.clock = rules["failures_in_a_row"], rules["rest_seconds"], clock
        self.lock, self.failures, self.opened_at, self.trying = threading.Lock(), 0, None, False

    @property
    def state(self):
        if self.opened_at is None:
            return "closed"
        return "half_open" if self.trying or self.clock() - self.opened_at >= self.rest else "open"

    def allow(self):
        with self.lock:
            if self.state == "closed":
                return True
            if self.state == "open" or self.trying:
                return False
            self.trying = True
            return True

    def record(self, result):
        """result: "ok" là API có trả lời, "failed" là lỗi tạm thời, "unknown" là lời gọi bị ngắt nên không biết API có hỏng không."""
        with self.lock:
            if result == "ok":
                self.failures, self.opened_at = 0, None
            elif result == "failed":
                self.failures += 1
                if self.trying or self.failures >= self.most:
                    self.opened_at = self.clock()
            self.trying = False


API = Breaker()  # một cái cho cả chương trình
