"""Gọi model và ghi log mỗi lần gọi. Log không chứa dữ liệu của khách."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from prompts import load

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
LOG = HERE / "calls.jsonl"
_write = threading.Lock()


def ask_cli(text):
    """Trả về (câu trả lời, số output token)."""
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", MODEL, "--effort", "low", "--output-format", "json", "--tools", "",
                               "--system-prompt", "Follow the instructions in the user message."],
                              input=text, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    result = json.loads(done.stdout)
    if result.get("is_error"):
        raise RuntimeError(str(result.get("result")))
    return result["result"], result["usage"]["output_tokens"]


def call(prompt_id, version, values, ask=ask_cli, log=LOG):
    prompt = load(prompt_id, version)
    text = prompt.render(**values)  # lỗi ở hai dòng này thì model không được gọi
    entry = {"call_id": uuid.uuid4().hex, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "template_id": prompt.id, "version": prompt.version, "hash": prompt.hash, "model": MODEL,
             "status": "ok", "output_tokens": None}
    try:
        answer, entry["output_tokens"] = ask(text)
        return answer
    except Exception as error:
        entry["status"] = type(error).__name__  # chỉ ghi loại lỗi, vì nội dung lỗi có thể chứa dữ liệu khách
        raise
    finally:
        with _write, log.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(entry) + "\n")
