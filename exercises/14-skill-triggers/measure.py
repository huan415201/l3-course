"""Đo agent chọn skill nào cho từng tin nhắn. Mỗi lượt là một phiên mới, ghi skill đầu tiên được gọi.

Cách chạy: py -B -X utf8 measure.py dev|holdout TÊN_PHIÊN_BẢN [SỐ_LẦN]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = "refund-proposal"
TARGET_DIR = HERE.parent / "11-refund-skill" / TARGET
MODEL = "claude-haiku-5-5"
SKILLS = [TARGET, *sorted(p.name for p in (HERE / "siblings").iterdir())]


def install(folder, version):
    """Cài 4 skill, dùng description của phiên bản cần đo trong versions.json."""
    skills = folder / ".claude" / "skills"
    shutil.copytree(TARGET_DIR, skills / TARGET, ignore=shutil.ignore_patterns("__pycache__"))
    for sibling in (HERE / "siblings").iterdir():
        shutil.copytree(sibling, skills / sibling.name)
    for name, text in json.loads((HERE / "versions.json").read_text(encoding="utf-8"))[version].items():
        path = skills / name / "SKILL.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines[2] = f"description: {text}"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_one(job):
    case, number, folder = job
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    process = subprocess.Popen(
        [claude, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose", "--max-turns", "3",
         "--setting-sources", "project"],
        cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8")
    timer = threading.Timer(120, process.kill)
    timer.start()
    chosen, error, missing = None, "no result", []
    try:
        process.stdin.write(f"Xử lý tin nhắn này của khách hàng:\n\n{case['text']}")
        process.stdin.close()
        for line in process.stdout:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "system" and event.get("subtype") == "init":
                missing = [s for s in SKILLS if s not in event.get("skills", [])]
            elif event.get("type") == "assistant":
                calls = [b for b in event["message"]["content"] if b.get("type") == "tool_use" and b.get("name") == "Skill"]
                if calls:
                    chosen, error = calls[0]["input"].get("skill", "?"), None
                    break
            elif event.get("type") == "result":
                failed = event.get("is_error") and event.get("subtype") != "error_max_turns"
                chosen, error = "none", str(event.get("subtype")) if failed else None
                break
    finally:
        timer.cancel()
        process.kill()
        process.wait()
    if missing:
        error = f"missing skills: {missing}"
    return {"id": case["id"], "run": number, "expected": case["skill"], "chosen": chosen, "error": error}


def main():
    name, version = sys.argv[1], sys.argv[2]
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    cases = json.loads((HERE / f"messages.{name}.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        install(Path(temp), version)
        with ThreadPoolExecutor(9) as pool:
            rows = list(pool.map(run_one, [(c, n, temp) for n in range(1, runs + 1) for c in cases]))
    good = [r for r in rows if not r["error"]]
    tp = sum(r["expected"] == TARGET == r["chosen"] for r in good)
    called = sum(r["chosen"] == TARGET for r in good)
    wanted = sum(r["expected"] == TARGET for r in good)
    summary = {"version": version, "runs_scored": len(good), "errors": len(rows) - len(good),
               "precision": f"{tp}/{called}", "recall": f"{tp}/{wanted}",
               "routing_correct": f"{sum(r['expected'] == r['chosen'] for r in good)}/{len(good)}"}
    (HERE / f"results.{name}.{version}.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(summary)
    matrix = Counter((r["expected"], r["chosen"]) for r in good)
    columns = [*SKILLS, "none", *sorted({r["chosen"] for r in good} - {*SKILLS, "none"})]
    print("expected \\ chosen |", " | ".join(columns))
    for expected in [*SKILLS, "none"]:
        print(expected, "|", " | ".join(str(matrix[expected, c]) for c in columns))
    texts = {c["id"]: c["text"] for c in cases}
    for (key, expected, chosen), count in sorted(Counter((r["id"], r["expected"], r["chosen"]) for r in good).items()):
        if expected != chosen:
            print(f"sai {count}/{runs} | câu {key} | cần {expected}, chọn {chosen} | {texts[key]}")
    print("lỗi kỹ thuật:", [r for r in rows if r["error"]])


if __name__ == "__main__":
    main()
