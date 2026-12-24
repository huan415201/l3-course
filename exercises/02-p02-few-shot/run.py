"""Đo điểm prompt trên nhóm dev hoặc holdout.

Cách chạy: py run.py dev prompt.v2.md [prompt.v3.md ...]
           py run.py holdout prompt.v2.md [prompt.v3.md ...]
           py run.py holdout2 prompt.v2.md [prompt.v3.md ...]
           Các bộ khác: dev2, holdout3

Dev in ra từng lỗi để sửa prompt. Holdout chỉ in điểm; chi tiết nằm trong file kết quả,
chỉ mở sau khi đã đo xong phiên bản cuối.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
REPEATS = 5
SCHEMA = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))


def render(template, email):
    # Thiếu biến thì substitute báo lỗi; escape để khách không tự đóng được thẻ </email>
    return Template(template).substitute(email=html.escape(email, quote=False))


def call_model(prompt):
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run(
            [claude, "-p", "--model", MODEL, "--output-format", "json", "--tools", "",
             "--system-prompt", "Follow the instructions in the user message."],
            input=prompt, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    try:
        result = json.loads(done.stdout)
    except json.JSONDecodeError:
        sys.exit(f"Không gọi được model: {(done.stdout or done.stderr)[:300]}")
    if result.get("is_error"):
        sys.exit(f"Model báo lỗi: {result.get('result')}")
    return result["result"]


def schema_errors(raw):
    """Kiểm tra các quy tắc mà schema.json đang dùng. Trả về (dữ liệu, danh sách lỗi)."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        return None, [f"không phải JSON: {error}"]
    if not isinstance(data, dict):
        return None, ["không phải JSON object"]
    fields, errors = SCHEMA["properties"], []
    errors += [f"thiếu {name}" for name in SCHEMA["required"] if name not in data]
    errors += [f"thừa {name}" for name in data if name not in fields]
    for name, rule in fields.items():
        if name not in data:
            continue
        value = data[name]
        if value is None:
            if "null" not in rule["type"]:
                errors.append(f"{name} không được null")
        elif not isinstance(value, str):
            errors.append(f"{name} phải là chữ")
        elif "enum" in rule and value not in rule["enum"]:
            errors.append(f"{name}={value!r} không nằm trong danh sách")
        elif "pattern" in rule and not re.search(rule["pattern"], value):
            errors.append(f"{name}={value!r} sai dạng")
        elif len(value) < rule.get("minLength", 0):
            errors.append(f"{name} bị trống")
    return data, errors


def check(job):
    template, case, source = job
    raw = call_model(render(template, case["email"]))
    data, errors = schema_errors(raw)
    expected = {k: case[k] for k in ("request_type", "order_number")}
    correct = not errors and all(data[k] == v for k, v in expected.items())
    return {"source": source, "email": case["email"], "expected": expected,
            "raw": raw, "schema_errors": errors, "correct": correct}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] not in ("dev", "holdout", "holdout2", "dev2", "holdout3"):
        sys.exit(__doc__)
    group_name = sys.argv[1]
    cases_text = (HERE / f"cases_{group_name}.json").read_text(encoding="utf-8")
    cases = json.loads(cases_text)
    for name in sys.argv[2:]:
        path = HERE / name
        template = path.read_text(encoding="utf-8")
        jobs = [(template, case, group_name) for case in cases for _ in range(REPEATS)]
        with ThreadPoolExecutor(9) as pool:
            rows = list(pool.map(check, jobs))
        print(f"== {name} | {group_name}")
        if group_name.startswith("dev"):
            for i in range(0, len(rows), REPEATS):
                group = rows[i:i + REPEATS]
                print(f"đúng {sum(r['correct'] for r in group)}/{REPEATS} | {group[0]['email'][:70]}")
                for raw in sorted({r["raw"] for r in group if not r["correct"]}):
                    print(f"   đáp án {group[0]['expected']}\n   model  {raw}")
        summary = {"prompt": name, "prompt_sha256": hashlib.sha256(template.encode()).hexdigest()[:12],
                   "cases": group_name, "cases_sha256": hashlib.sha256(cases_text.encode()).hexdigest()[:12],
                   "model": MODEL, "repeats": REPEATS, "schema_valid": sum(not r["schema_errors"] for r in rows),
                   "correct": sum(r["correct"] for r in rows), "total": len(rows)}
        print(summary, flush=True)
        (HERE / f"results.{group_name}.{path.stem}.json").write_text(
            json.dumps({"summary": summary, "results": rows}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
