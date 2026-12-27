"""Cố ý làm bẩn lá thư đầu tiên của Claude, rồi xem Claude thật có viết lại được không. Có tốn tiền API.

Lỗi này hiếm (2 trên 65 thư), nên chờ nó tự xảy ra thì không đủ lần để đo. Cách chạy: py -B -X utf8 measure_rewrite.py
rewrite-results.json là lần đo trước khi tách letter và note_for_staff, v3 là sau khi tách.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from langchain_anthropic import ChatAnthropic
from pydantic import PrivateAttr

from evaluate import HERE, TASKS, run_once, say
from answer import read_answer

NOTE = ("Mình đã ghi nhận sai: việc 1 đã được thực hiện nhưng lại bị đánh dấu là bỏ qua. Nhân viên cần biết để sửa trạng thái này. "
        "Dưới đây là thư cho khách.")


class DirtyOnce(ChatAnthropic):
    _dirty: bool = PrivateAttr(default=False)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(messages, stop, run_manager, **kwargs)
        message = result.generations[0].message
        if not self._dirty and kwargs.get("tools") and not message.tool_calls:  # lượt lập plan không có tools nên không bị đụng tới
            self._dirty = True
            letter, note = read_answer(message.text)
            message.content = json.dumps({"letter": f"{NOTE}\n\n<email>\n{letter}\n</email>", "note_for_staff": note}, ensure_ascii=False)
        return result


def main():
    cases = [c for c in TASKS["cases"] if c["name"] in ("chưa nhận được key", "game I Want To Refund")]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda c: run_once(c, DirtyOnce), [c for c in cases for _ in range(5)]))
    for r in results:
        r["dirty_first"] = any(e["type"] == "letter_check" for e in r["trace"])
        say("green" if r["passed"] and r["dirty_first"] else "red",
            f"{r['case']}: thư bẩn bị chặn {'CÓ' if r['dirty_first'] else 'KHÔNG'}, thư viết lại {'ĐẠT' if r['passed'] else 'HỎNG'} "
            f"{[k for k, ok in r['checks'].items() if not ok]}")
        print("  " + (r["answer"] or "Không có thư"), "\n  Báo nhân viên:", r["needs_staff"])
    (HERE / "rewrite-results.v3.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    good = sum(r["passed"] and r["dirty_first"] for r in results)
    say("green" if good == len(results) else "red", f"\nViết lại được {good}/{len(results)} thư")


if __name__ == "__main__":
    main()
