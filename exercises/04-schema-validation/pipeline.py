"""Kiểm tra output bằng schema trước khi dùng. Sai thì nhờ model sửa tối đa MAX_REPAIRS lần, rồi chuyển cho người xem."""
import html
import importlib.util
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("runner", HERE.parent / "02-p02-few-shot" / "run.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)
MAX_REPAIRS = 2
PROMPT = (HERE / "prompt.v6.md").read_text(encoding="utf-8")
REPAIR = (HERE / "repair.md").read_text(encoding="utf-8")
SCHEMA_TEXT = (HERE / "schema.json").read_text(encoding="utf-8")


class InvalidOutput(Exception):
    """Đã hết số lần sửa. Nơi gọi phải đưa email vào hàng chờ cho người xem; chi tiết nằm trong .result."""

    def __init__(self, result):
        super().__init__("; ".join(result["reason"]))
        self.result = result


def repair_prompt(prompt, raw, errors):
    return Template(REPAIR).substitute(
        original_prompt=prompt, previous_output=html.escape(raw, quote=False),
        errors="\n".join(f"- {e}" for e in errors), schema=SCHEMA_TEXT)


def process(email, call_model=runner.call_model):
    """Trả về status "valid" kèm data, hoặc "needs_review" kèm lý do. Không bao giờ trả data chưa hợp lệ."""
    prompt = runner.render(PROMPT, email)
    attempts, message = [], prompt
    for _ in range(1 + MAX_REPAIRS):
        raw = call_model(message)
        data, errors = runner.schema_errors(raw)
        attempts.append({"raw": raw, "errors": errors})
        if not errors:
            return {"status": "valid", "data": data, "attempts": attempts}
        message = repair_prompt(prompt, raw, errors)
    return {"status": "needs_review", "reason": errors, "email": email, "attempts": attempts}


def handle(email, downstream, call_model=runner.call_model):
    """Cửa duy nhất tới phần phía sau: downstream chỉ được gọi với data đã hợp lệ."""
    result = process(email, call_model)
    if result["status"] != "valid":
        raise InvalidOutput(result)
    return downstream(result["data"])
