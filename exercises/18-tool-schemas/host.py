"""Host: gọi model, nhận tool_use, chạy tool, trả tool_result và ghi log. Các giới hạn nằm trong code ở đây."""
import html
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from tools import DEFINITIONS

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
SYSTEM = (HERE / "system.v1.md").read_text(encoding="utf-8")
MAX_TOOL_USES = 10  # cho mỗi email. Email mẫu ba việc trong design cần 4
MAX_SAME = 2        # cùng tên tool và cùng input
MAX_RETRIES = 3     # chỉ cho lỗi tạm thời
LAST_TURN = ("Đã hết lượt dùng tool. Hãy viết thư trả lời từ những gì đã biết. "
             "Việc nào chưa có kết quả thì nói là chưa kiểm tra được và nhân viên sẽ xem lại.")


class TransientError(Exception):
    """Lỗi tạm thời, ví dụ timeout. Gọi lại y hệt thì có thể thành công."""


class AccessDenied(Exception):
    """Chương trình không có quyền. Gọi lại cũng vô ích, phải báo người phụ trách."""


def hide_quote(arguments):
    """Log không được chứa lời của khách, nên với câu trích và lý do chuyển nhân viên thì chỉ ghi độ dài."""
    if not isinstance(arguments, dict):
        return arguments
    return {k: f"<{len(v)} ký tự>" if k in ("customer_quote", "reason") and isinstance(v, str) else v for k, v in arguments.items()}


def failed(text):
    return {"content": text, "is_error": True}


class Host:
    def __init__(self, shop, create, log=None, sleep=time.sleep, definitions=DEFINITIONS):
        self.shop = shop      # nơi chạy tool
        self.create = create  # hàm gọi model, ví dụ anthropic.Anthropic().messages.create
        self.log = log
        self.sleep = sleep
        self.definitions = definitions  # bài 19 truyền bản mô tả tool khác vào đây

    def write_log(self, **entry):
        """Không ghi nội dung email và thư trả lời."""
        if self.log:
            entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}
            with open(self.log, "a", encoding="utf-8", newline="\n") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def run_tool(self, block, key, email, reasons):
        for attempt in range(MAX_RETRIES + 1):
            try:
                result = self.shop.run(block.name, block.input, key, email)
                if result.pop("needs_staff"):  # dấu hiệu cho host, không gửi cho model
                    reasons.append(f"{block.name}: {result['content']}")
                return result
            except TransientError:
                if attempt < MAX_RETRIES:
                    self.sleep(2 ** attempt + random.random())  # 1, 2, 4 giây cộng một chút ngẫu nhiên
            except AccessDenied:
                reasons.append(f"{block.name}: không có quyền")
                return failed(f"Hiện không dùng được {block.name}. Đừng gọi lại. Hãy báo khách là chưa kiểm tra được.")
            except Exception as error:  # lỗi trong code của mình: chỉ ghi loại lỗi, không đưa chi tiết cho model
                reasons.append(f"{block.name}: {type(error).__name__}")
                return failed(f"{block.name} bị lỗi, chưa rõ kết quả. Đừng gọi lại. Hãy báo khách là nhân viên sẽ xem.")
        reasons.append(f"{block.name}: vẫn lỗi sau {MAX_RETRIES} lần thử lại")
        return failed(f"{block.name} đang quá tải nên chưa có kết quả. Đừng đoán. Hãy báo khách là chưa kiểm tra được.")

    def handle(self, email_id, email):
        """Trả về {"answer", "needs_staff", "tool_uses"}. answer là None nếu model không viết được thư."""
        messages = [{"role": "user", "content": f"<email>\n{html.escape(email, quote=False)}\n</email>"}]
        used, seen, reasons = 0, {}, []
        while True:
            last = used >= MAX_TOOL_USES
            response = self.create(model=MODEL, max_tokens=4096, system=SYSTEM, messages=messages, tools=self.definitions,
                                   tool_choice={"type": "none" if last else "auto"}, output_config={"effort": "medium"})
            self.write_log(email_id=email_id, event="response", stop_reason=response.stop_reason,
                           tool_choice="none" if last else "auto",
                           input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens)
            if response.stop_reason != "tool_use" or last:
                break
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                call = json.dumps([block.name, block.input], sort_keys=True, ensure_ascii=False)
                seen[call] = seen.get(call, 0) + 1
                used += 1
                if used > MAX_TOOL_USES:
                    result = failed("Chưa chạy vì đã hết lượt dùng tool.")
                elif seen[call] > MAX_SAME:
                    result = failed(f"Chưa chạy. Bạn đã gọi {block.name} với input này {MAX_SAME} lần. "
                                    "Hãy dùng kết quả đã có, hoặc báo khách là chưa kiểm tra được.")
                else:
                    result = self.run_tool(block, f"{email_id}:{block.id}", email, reasons)
                results.append({"type": "tool_result", "tool_use_id": block.id, **result})
                self.write_log(email_id=email_id, event="tool", tool_use_id=block.id, name=block.name,
                               input=hide_quote(block.input), **result)
            # Mọi kết quả nằm trong một message. Giữ nguyên content của model, kể cả khối thinking.
            messages.append({"role": "assistant", "content": response.content})
            if used >= MAX_TOOL_USES:
                reasons.append(f"chạm giới hạn {MAX_TOOL_USES} tool_use")
                results.append({"type": "text", "text": LAST_TURN})
            messages.append({"role": "user", "content": results})
        answer = "".join(b.text for b in response.content if b.type == "text").strip()
        if response.stop_reason != "end_turn" or not answer:  # bị cắt giữa chừng hoặc bị từ chối thì không dùng
            reasons.append(f"model dừng vì {response.stop_reason}")
            answer = None
        self.write_log(email_id=email_id, event="end", tool_uses=used, needs_staff=reasons)
        return {"answer": answer, "needs_staff": reasons, "tool_uses": used}
