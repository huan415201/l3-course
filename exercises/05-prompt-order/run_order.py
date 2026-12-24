"""So hai thứ tự prompt: số token đọc từ cache và số câu đúng.

Mỗi cấu hình là "file:vị trí". Vị trí "system": mọi thứ trước <email> là system prompt, phần còn lại là user message.
Vị trí "user": cả prompt nằm trong user message, giống bài 1 và 2.
Cách chạy: py run_order.py probe <cấu hình...> | py run_order.py eval <cấu hình...>
"""
import html
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("runner", HERE.parent / "02-p02-few-shot" / "run.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)
REPEATS = 3
MARK = "<email>\n$email"


def call(config, email):
    name, place = config.split(":")
    text = (HERE / name).read_text(encoding="utf-8")
    assert text.count(MARK) == 1
    stable, rest = text.split(MARK)
    message = Template(MARK + rest).substitute(email=html.escape(email, quote=False))
    system = stable.strip()
    if place == "user":
        message, system = stable + message, "Follow the instructions in the user message."
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", runner.MODEL, "--output-format", "json", "--tools", "",
                               "--system-prompt", system],
                              input=message, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    result = json.loads(done.stdout)
    if result.get("is_error"):
        sys.exit(f"Model báo lỗi: {result.get('result')}")
    u = result["usage"]
    return result["result"], {"cache_read": u.get("cache_read_input_tokens", 0),
                              "cache_write": u.get("cache_creation_input_tokens", 0), "uncached": u.get("input_tokens", 0)}


def cases():
    root = HERE.parent / "02-p02-few-shot"
    return [c for f in ("cases_dev2.json", "cases_holdout3.json") for c in json.loads((root / f).read_text(encoding="utf-8"))]


def score(job):
    name, case = job
    raw, usage = call(name, case["email"])
    data, errors = runner.schema_errors(raw)
    ok = not errors and all(data[k] == case[k] for k in ("request_type", "order_number"))
    return {"prompt": name, "email": case["email"], "expected": case["request_type"], "raw": raw,
            "schema_ok": not errors, "correct": ok, "usage": usage}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] not in ("probe", "eval"):
        sys.exit(__doc__)
    configs = sys.argv[2:]
    if sys.argv[1] == "probe":
        for name in configs:
            for case in cases()[:3]:
                print(name, call(name, case["email"])[1], flush=True)
        return
    jobs = [(n, c) for n in configs for c in cases() for _ in range(REPEATS)]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(score, jobs))
    for name in configs:
        g = [r for r in rows if r["prompt"] == name]
        mean = {k: round(sum(r["usage"][k] for r in g) / len(g)) for k in g[0]["usage"]}
        print(name, f"đúng {sum(r['correct'] for r in g)}/{len(g)}, schema {sum(r['schema_ok'] for r in g)}/{len(g)}, token trung bình {mean}")
        for i in range(0, len(g), REPEATS):
            n = sum(r["correct"] for r in g[i:i + REPEATS])
            if n < REPEATS:
                print(f"   {n}/{REPEATS} {g[i]['expected']:12} {g[i]['email'][:70]}")
        (HERE / f"order-results.{name.replace(':', '.').replace('.md', '')}.json").write_text(
            json.dumps({"config": name, "model": runner.MODEL, "repeats": REPEATS, "results": g}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
