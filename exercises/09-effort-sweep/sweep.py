"""Đo ba route ở từng mức effort. Chạy: py sweep.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from string import Template

from refund import refund

HERE = Path(__file__).resolve().parent
EX = HERE.parent
sys.path.insert(0, str(EX / "05-prompt-order"))
import run_order

MODEL = "claude-haiku-5-5"
EFFORTS = ["low", "medium", "high"]
# Chốt trước khi đo: chọn mức thấp nhất có tỉ lệ đúng kém mức tốt nhất không quá số này.
# Tính tiền và lấy mã đơn không được kém chút nào. Phân loại cho lệch 3 điểm %, vì bài 6 thấy cùng một prompt cũng lệch cỡ đó.
TOLERANCE = {"classify": 0.03, "refund": 0, "order": 0}
REPEATS = {"classify": 1, "refund": 3, "order": 2}


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def simple_schema(field, kind):
    return {"type": "object", "properties": {field: {"type": kind}}, "required": [field], "additionalProperties": False}


def routes():
    ex6 = EX / "06-clear-constraints"
    return {
        "classify": (ex6 / "prompt.v8.md", json.loads((ex6 / "schema.json").read_text(encoding="utf-8")),
                     [(c["email"], {"request_type": c["request_type"], "order_number": c["order_number"]}) for c in run_order.cases()]),
        "refund": (HERE / "prompt.refund.md", simple_schema("refund_usd", "number"),
                   [(c["email"], {"refund_usd": str(refund(c["prices"], c["back"], c["code"], c["opened"]))}) for c in load("cases_refund.json")]),
        "order": (HERE / "prompt.order.md", simple_schema("order_number", ["string", "null"]),
                  [(c["email"], {"order_number": c["order_number"]}) for c in load("cases_order.json")]),
    }


def is_correct(data, expected):
    if data is None:
        return False
    if "refund_usd" in expected:
        return Decimal(str(data["refund_usd"])) == Decimal(expected["refund_usd"])
    return all(data[k] == v for k, v in expected.items())


def call(prompt, schema, email, effort):
    text = Template(prompt.read_text(encoding="utf-8")).substitute(email=run_order.runner.html.escape(email, quote=False))
    schema = json.loads(json.dumps(schema))
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", MODEL, "--effort", effort, "--output-format", "json", "--tools", "",
                               "--system-prompt", "Follow the instructions in the user message.", "--json-schema", json.dumps(schema)],
                              input=text, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
    result = json.loads(done.stdout)
    if result.get("is_error"):
        raise RuntimeError(str(result.get("result")))
    return result


def run(job):
    route, prompt, schema, email, expected, effort = job
    r = call(prompt, schema, email, effort)
    data = r.get("structured_output")
    return {"route": route, "effort": effort, "email": email, "expected": expected, "data": data, "correct": is_correct(data, expected),
            "output_tokens": r["usage"]["output_tokens"], "api_ms": r["duration_api_ms"], "cost_usd": r["total_cost_usd"]}


def report(rows):
    for route in TOLERANCE:
        print(f"\n{route}")
        rate = {}
        for e in EFFORTS:
            g = [r for r in rows if r["route"] == route and r["effort"] == e]
            rate[e] = sum(r["correct"] for r in g) / len(g)
            print(f"   {e:7} đúng {sum(r['correct'] for r in g)}/{len(g)} | output token TB {sum(r['output_tokens'] for r in g) / len(g):.0f}"
                  f" | giây TB {sum(r['api_ms'] for r in g) / len(g) / 1000:.1f} | USD/1000 lần {sum(r['cost_usd'] for r in g) / len(g) * 1000:.2f}")
        pick = next(e for e in EFFORTS if rate[e] >= max(rate.values()) - TOLERANCE[route])
        print(f"   -> chọn {pick}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    jobs = [(name, p, s, email, expected, e) for name, (p, s, cases) in routes().items()
            for email, expected in cases for _ in range(REPEATS[name]) for e in EFFORTS]
    start = time.time()
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, jobs))
    (HERE / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} lần gọi, {time.time() - start:.0f} giây")
    report(rows)
    regex = [(re.findall(r"\bORD-\d{5}\b", c["email"]) or [None])[0] == c["order_number"] for c in load("cases_order.json")]
    print(f"\norder bằng regex, không gọi model: đúng {sum(regex)}/{len(regex)}")


if __name__ == "__main__":
    main()
