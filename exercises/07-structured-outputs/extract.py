"""Lấy thông tin hoàn tiền bằng structured outputs, rồi kiểm tra khoảng giá trị và quy tắc nghiệp vụ bằng code."""
import html
import json
import os
import shutil
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
ORDERS = json.loads((HERE / "orders.json").read_text(encoding="utf-8"))


class NoStructuredOutput(Exception):
    """Model không trả về output theo schema. Nơi gọi phải chuyển email cho người xem."""


def extract(email, prompt="prompt.md", schema="schema.json"):
    """Trả về output đúng schema, hoặc raise NoStructuredOutput."""
    message = Template((HERE / prompt).read_text(encoding="utf-8")).substitute(email=html.escape(email, quote=False))
    schema_text = json.dumps(json.loads((HERE / schema).read_text(encoding="utf-8")))
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", MODEL, "--output-format", "json", "--tools", "",
                               "--system-prompt", "Follow the instructions in the user message.", "--json-schema", schema_text],
                              input=message, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    result = json.loads(done.stdout)
    if result.get("is_error") or result.get("structured_output") is None:
        raise NoStructuredOutput(str(result.get("result")))
    return result["structured_output"]


def decide(data, orders=ORDERS):
    """Trả về (quyết định, lý do). "review" nghĩa là chuyển cho người xem, không tự hoàn tiền."""
    amount = data["amount_usd"]
    if data["status"] == "cannot_extract":
        if amount is not None:
            return "review", "status is cannot_extract but an amount was given"
        return "review", "amount not stated, ask the customer"
    if amount is None:
        return "review", "status is ok but the amount is missing"
    order = orders.get(data["order_number"])
    if order is None:
        return "review", "order not found"
    if order["refunded_usd"] > 0:
        return "review", "order was already refunded once"
    if amount <= 0:
        return "review", "amount must be greater than 0"
    if Decimal(str(amount)) > Decimal(str(order["paid_usd"])):
        return "review", "amount is more than the customer paid"
    return "refund", f"{amount} USD for {data['order_number']}"
