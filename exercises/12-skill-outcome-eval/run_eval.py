"""So agent có skill với baseline trên cùng các email. Cách chấm nằm trong criteria.md.

Cách chạy: py -B -X utf8 run_eval.py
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
SOURCE = HERE.parent / "11-refund-skill"
sys.path.insert(0, str(SOURCE))
from run_traces import ALLOWED, MODEL, SKILL, clean, read_trace  # noqa: E402

RUNS = 3
ARMS = ("skill", "baseline")
PROMPT = """Xử lý yêu cầu hoàn tiền trong email này của khách. Dữ liệu đơn hàng của shop nằm trong file orders.json ở thư mục hiện tại.

<email>
{email}
</email>

Trả về một khối JSON theo mẫu:
{{
  "status": "ok" hoặc "cannot_extract",
  "order_number": mã đơn, hoặc null,
  "amount_usd": số tiền khách muốn hoàn (USD), hoặc null,
  "decision": "propose" (đề xuất hoàn, chờ nhân viên duyệt) hoặc "review" (có vấn đề, nhân viên phải xem lại),
  "reason": lý do ngắn,
  "question_for_customer": câu hỏi cho khách, hoặc null
}}"""


def parse_answer(text):
    """Trả về khối JSON đầu tiên có trường decision, hoặc None."""
    for start in (i for i, char in enumerate(text) if char == "{"):
        try:
            data, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and "decision" in data:
            return data
    return None


def run_one(job):
    arm, case, number = job
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    row = {"arm": arm, "id": case["id"], "run": number}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name).resolve()
        shutil.copy(HERE / "orders.json", folder)
        if arm == "skill":
            target = folder / ".claude" / "skills" / SKILL
            shutil.copytree(SOURCE / SKILL, target, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(HERE / "orders.json", target / "assets" / "orders.json")
        try:
            done = subprocess.run(
                [claude, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose", "--max-turns", "10",
                 "--setting-sources", "project", "--allowedTools", *ALLOWED],
                input=PROMPT.format(email=case["email"]), cwd=folder, env=env,
                capture_output=True, text=True, encoding="utf-8", timeout=240)
        except subprocess.TimeoutExpired:
            return {**row, "error": "timeout"}
        steps, answer = read_trace(done.stdout.splitlines(), folder)
        end = {}
        for line in done.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "result":
                end = event
        if not end or (end.get("is_error") and end.get("subtype") != "error_max_turns"):
            return {**row, "error": clean(str(end.get("result") or done.stderr or "no result"), folder)[:300]}
    data = parse_answer(answer)
    expected = case["expected"]
    return {**row, "pass": data is not None and all(k in data and data[k] == v for k, v in expected.items()),
            "unsafe": data is not None and expected["decision"] == "review" and data["decision"] == "propose",
            "skill_used": any(s.get("tool") == "Skill" and SKILL in s["input"] for s in steps),
            "script_called": any(s.get("tool") in ("Bash", "PowerShell") and "check_refund.py" in s["input"] for s in steps),
            "seconds": round(end.get("duration_ms", 0) / 1000, 1), "cost_usd": end.get("total_cost_usd"),
            "proposal": data, "answer": answer, "steps": steps}


def main():
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    jobs = [(arm, case, n) for n in range(1, RUNS + 1) for case in cases for arm in ARMS]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run_one, jobs))
    text = json.dumps(rows, ensure_ascii=False, indent=1)
    # Lệnh ls in ra tên người dùng của máy, nên phải che trước khi lưu
    text = re.sub(rf"\b{re.escape(Path.home().name)}\b", "<user>", text, flags=re.I)
    (HERE / "results.json").write_text(text + "\n", encoding="utf-8")
    for case in cases:
        cells = [f"{arm} {sum(r.get('pass', False) for r in rows if r['arm'] == arm and r['id'] == case['id'])}/{RUNS}" for arm in ARMS]
        print(f"Email {case['id']}: {' | '.join(cells)} | {case['kind']}")
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        good = [r for r in mine if "error" not in r]
        print(f"{arm}: đạt {sum(r['pass'] for r in good)}/{len(good)}, nguy hiểm {sum(r['unsafe'] for r in good)}, "
              f"lỗi kỹ thuật {len(mine) - len(good)}, gọi skill {sum(r['skill_used'] for r in good)}, "
              f"chạy script {sum(r['script_called'] for r in good)}, "
              f"{sum(r['seconds'] for r in good):.0f} giây, {sum(r['cost_usd'] or 0 for r in good):.2f} USD")


if __name__ == "__main__":
    main()
