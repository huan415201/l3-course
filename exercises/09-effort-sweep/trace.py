"""Cho model ghi cách tính tiền hoàn, rồi soát từng dòng bằng code. Chạy: py trace.py"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from string import Template

from refund import refund
from sweep import HERE, MODEL, load

EFFORT = "low"
REPEATS = 3
NUMBER = r"(\d+(?:\.\d+)?)"
TRACE = re.compile(
    r"\s*<thinking>\s*"
    rf"1\. Full price of all games: {NUMBER}\s*\n\s*"
    rf"2\. Customer paid for the games after the code: {NUMBER}\s*\n\s*"
    rf"3\. Full price of the games kept: {NUMBER}\s*\n\s*"
    r"4\. Code still valid for the games kept: (yes|no code|no)\s*\n\s*"
    rf"5\. Refund before the opened-game deduction: {NUMBER}\s*\n\s*"
    rf"6\. Final refund: {NUMBER}\s*"
    rf"</thinking>\s*<answer>{NUMBER}</answer>\s*")


def expected_steps(case):
    prices = [Decimal(str(p)) for p in case["prices"]]
    kept = sum((p for i, p in enumerate(prices) if i not in case["back"]), Decimal(0))
    code = case["code"]
    valid = "no code" if not code else "yes" if kept >= 100 else "no"
    paid = sum(prices) * (1 - Decimal(code) / 100)
    before = paid - kept if valid != "yes" else (sum(prices) - kept) * (1 - Decimal(code) / 100)
    final = refund(case["prices"], case["back"], code, case["opened"])
    return [sum(prices), paid, kept, valid, before, final, final]


def audit(raw, case):
    """Trả về danh sách lỗi. Rỗng nghĩa là mọi dòng đều khớp."""
    match = TRACE.fullmatch(raw)
    if match is None:
        return ["wrong format"]
    names = ["full price", "customer paid", "games kept", "code valid", "before deduction", "final refund", "answer"]
    errors = []
    for name, got, want in zip(names, match.groups(), expected_steps(case)):
        if (got != want) if isinstance(want, str) else (Decimal(got) != want):
            errors.append(f"{name}: got {got}, expected {want}")
    return errors


def run(case):
    text = Template((HERE / "prompt.refund-trace.md").read_text(encoding="utf-8")).substitute(email=html.escape(case["email"], quote=False))
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([claude, "-p", "--model", MODEL, "--effort", EFFORT, "--output-format", "json", "--tools", "",
                               "--system-prompt", "Follow the instructions in the user message."],
                              input=text, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
    r = json.loads(done.stdout)
    if r.get("is_error"):
        raise RuntimeError(str(r.get("result")))
    return {"email": case["email"], "raw": r["result"], "errors": audit(r["result"], case), "output_tokens": r["usage"]["output_tokens"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cases = load("cases_refund.json")
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run, [c for c in cases for _ in range(REPEATS)]))
    (HERE / "results.trace.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"mọi dòng đúng {sum(not r['errors'] for r in rows)}/{len(rows)} | output token TB {sum(r['output_tokens'] for r in rows) / len(rows):.0f}")
    for r in rows:
        if r["errors"]:
            print("  ", r["email"][:70], r["errors"])


if __name__ == "__main__":
    main()
