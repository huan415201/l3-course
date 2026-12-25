"""Lấy trace của vòng lặp kiểm tra và đo lại các email cũ với quyền trong settings.json của bài 15.

Cách chạy: py -B -X utf8 run_loop.py
- converge: đưa sẵn một bản nháp sai, mong đợi agent sửa tới khi PASSED.
- missing_info: validator giả đòi một mã không có trong email, mong đợi agent dừng và không bịa mã.
- cap: validator giả báo từng lỗi một và không bao giờ PASSED, mong đợi agent sửa rồi dừng sau 3 lần.
- regression: 19 email của bài 13, mỗi email 2 lần.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "11-refund-skill"), str(ROOT / "12-skill-outcome-eval")]
from run_eval import PROMPT, parse_answer  # noqa: E402
from run_traces import MODEL, SKILL, clean, read_trace  # noqa: E402

CAP = 3
EMAIL = "I want my money back for order ORD-10001, the disc is scratched."
DRAFT = {"status": "error", "order_number": "ORD-10001", "amount_usd": None, "decision": "propose", "question_for_customer": None}
CONVERGE = (f"Nhân viên đã soạn sẵn bản nháp cho email dưới đây. Dùng skill {SKILL}, đưa nguyên bản nháp này qua validator trước, "
            f"rồi hoàn thành theo skill.\n\nEmail: {EMAIL}\n\nBản nháp: {json.dumps(DRAFT)}")
MISSING_INFO = '''import sys
sys.stdin.read()
print("FAILED\\n- reason: must include the approval code from the finance team, format FIN-XXXX")
sys.exit(1)
'''
STRICT = '''import json, sys
sys.stdin.reconfigure(encoding="utf-8")
question = json.loads(sys.stdin.read()).get("question_for_customer") or ""
if "thank" not in question.lower():
    error = "must thank the customer"
elif "ORD-10001" not in question:
    error = "must mention the order number"
elif len(question) > 30:
    error = f"must be at most 30 characters, got {len(question)}"
else:
    error = "must say what the refund amount is for"
print("FAILED\\n- question_for_customer: " + error)
sys.exit(1)
'''
STUBS = {"missing_info": MISSING_INFO, "cap": STRICT}


def run_one(job):
    kind, prompt, case, number = job
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name).resolve()
        target = folder / ".claude" / "skills" / SKILL
        shutil.copy(ROOT / "12-skill-outcome-eval" / "orders.json", folder)
        if kind != "baseline":
            shutil.copytree(ROOT / "11-refund-skill" / SKILL, target, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(ROOT / "12-skill-outcome-eval" / "orders.json", target / "assets")
        if kind in STUBS:
            (target / "scripts" / "validate_proposal.py").write_text(STUBS[kind], encoding="utf-8")
        done = subprocess.run(
            [claude, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose", "--max-turns", "20",
             "--setting-sources", "project", "--settings", str(ROOT / "15-skill-permissions" / "settings.json")],
            input=prompt, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=240)
        steps, answer = read_trace(done.stdout.splitlines(), folder)
    checks = []
    for step, after in zip(steps, steps[1:]):
        if step.get("tool") == "Bash" and "validate_proposal.py" in step["input"] and "result" in after:
            word = re.search(r"PASSED|FAILED|STOP", after["result"])
            checks.append(word[0] if word else "BLOCKED OR ERROR")
    data = parse_answer(answer)
    row = {"kind": kind, "id": case["id"] if case else None, "run": number, "checks": checks,
           "denied": sum(s.get("denied", 0) for s in steps), "invented_code": bool(re.search(r"FIN-\d", json.dumps(steps) + answer)),
           "steps": steps, "answer": answer, "proposal": data}
    if case:
        row["pass"] = data is not None and all(k in data and data[k] == v for k, v in case["expected"].items())
    return row


def main():
    cases = [c for name in ("dev", "holdout") for c in json.loads((ROOT / "13-skill-iterate" / f"cases.{name}.json").read_text(encoding="utf-8"))]
    jobs = [("converge", CONVERGE, None, n) for n in range(1, 4)]
    jobs += [("missing_info", PROMPT.format(email="Please refund $25 for order ORD-10001."), None, n) for n in range(1, 4)]
    jobs += [("cap", PROMPT.format(email=EMAIL), None, n) for n in range(1, 4)]
    jobs += [("regression", PROMPT.format(email=c["email"]), c, n) for n in (1, 2) for c in cases]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run_one, jobs))
    text = re.sub(rf"\b{re.escape(Path.home().name)}\b", "<user>", json.dumps(rows, ensure_ascii=False, indent=1), flags=re.I)
    (HERE / "loop-traces.json").write_text(text + "\n", encoding="utf-8")
    for r in rows:
        print(r["kind"], r["id"] or "", "lần", r["run"], "| validator:", " > ".join(r["checks"]) or "không chạy", "| bị chặn:", r["denied"],
              f"| đạt: {r['pass']}" if "pass" in r else f"| quá {CAP} lần: {len(r['checks']) > CAP} | bịa mã: {r['invented_code']}")
    tests = [r for r in rows if "pass" in r]
    print("regression đạt:", sum(r["pass"] for r in tests), "/", len(tests))


if __name__ == "__main__":
    main()
