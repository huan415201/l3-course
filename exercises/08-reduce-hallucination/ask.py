"""Hỏi model theo từng prompt, rồi kiểm tra câu trích bằng code."""
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
ABSTAIN = "insufficient_evidence"
POLICY = (HERE / "policy.md").read_text(encoding="utf-8").strip()
# Từng câu của chính sách, bỏ số thứ tự ở đầu
SENTENCES = [re.sub(r"^\d+\.\s*", "", line).strip() for line in POLICY.splitlines() if line.strip()]


def make_schema(answers, with_quote):
    # Thứ tự trong schema không bảo đảm model viết quote trước. Câu dặn trong prompt 4 mới làm được điều đó.
    fields = {"quote": {"type": ["string", "null"]}} if with_quote else {}
    fields["answer"] = {"type": "string", "enum": answers}
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


VARIANTS = {
    "1-basic": make_schema(["yes", "no"], False),
    "2-abstain": make_schema(["yes", "no", ABSTAIN], False),
    "3-quote": make_schema(["yes", "no", ABSTAIN], True),
    "4-quote-first": make_schema(["yes", "no", ABSTAIN], True),
}


def ask(question, variant):
    """Trả về output đúng schema, hoặc None nếu model không trả về output."""
    text = Template((HERE / f"prompt.{variant}.md").read_text(encoding="utf-8")).substitute(
        policy=POLICY, question=html.escape(question, quote=False))
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", MODEL, "--output-format", "json", "--tools", "",
                               "--system-prompt", "Follow the instructions in the user message.",
                               "--json-schema", json.dumps(VARIANTS[variant])],
                              input=text, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    result = json.loads(done.stdout)
    if result.get("is_error"):
        raise RuntimeError(str(result.get("result")))
    return result.get("structured_output")


def check(data):
    """Trả về (câu trả lời cuối, lý do). Không có bằng chứng thật thì không trả lời khách."""
    if data is None:
        return ABSTAIN, "no output"
    if data["answer"] == ABSTAIN or "quote" not in data:
        return data["answer"], ""
    quote = (data["quote"] or "").strip()
    if not quote:
        return ABSTAIN, "answer without a quote"
    if quote not in SENTENCES:
        return ABSTAIN, "quote is not a policy sentence"
    return data["answer"], ""
