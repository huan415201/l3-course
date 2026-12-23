"""Đo trigger thật: mỗi prompt chạy trong một phiên Claude Code mới, ghi skill đầu tiên được gọi.

Cách chạy: run_trigger_eval.py [SỐ_CÂU]   (bỏ trống = chạy hết)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT / "tests" / "eval-project"
TARGET = "pdf-helper"
TIMEOUT = 180


def load_prompts():
    prompts, label = [], None
    for line in (ROOT / "trigger-prompts.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            label = line.startswith("## Nên gọi")
        elif match := re.match(r"\d+\. (.+)", line):
            # Bỏ ghi chú về nhãn để agent không nhìn thấy
            prompts.append((re.sub(r" \(chỉ cần câu trả lời.*\)$", "", match[1]), label))
    return prompts


def prepare_project():
    skill = PROJECT / ".claude" / "skills" / TARGET
    shutil.copytree(ROOT / "pdf-helper", skill, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    samples = ROOT / "tests" / "samples"
    for name in ("report", "report1", "report2", "diemdanh", "sale", "hoadon", "baocao", "luong"):
        shutil.copy(samples / "co_bang.pdf", PROJECT / f"{name}.pdf")
    shutil.copy(samples / "gia_docx.docx", PROJECT / "report.docx")
    (PROJECT / "data.csv").write_text("Ma,Ten\nA01,But\n", encoding="utf-8")


def read_events(lines):
    """Trả về (skill đầu tiên hoặc None, lỗi hoặc None, danh sách skill có sẵn)."""
    available = []
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            available = event.get("skills", [])
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use" and block.get("name") == "Skill":
                    return block["input"].get("skill", "?"), None, available
        elif event.get("type") == "result":
            if event.get("is_error") and event.get("subtype") != "error_max_turns":
                return None, str(event.get("result") or event.get("subtype")), available
            return None, None, available
    return None, "phiên dừng giữa chừng hoặc quá thời gian", available


def run_prompt(claude, prompt):
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    process = subprocess.Popen(
        [claude, "-p", "--output-format", "stream-json", "--verbose", "--max-turns", "5"],
        cwd=PROJECT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    timer = threading.Timer(TIMEOUT, process.kill)
    timer.start()
    try:
        process.stdin.write(prompt)
        process.stdin.close()
        return read_events(process.stdout)
    finally:
        timer.cancel()
        process.kill()
        process.wait()


def score(results):
    tp = sum(r["expected"] and r["skill"] == TARGET for r in results)
    fp = sum(not r["expected"] and r["skill"] == TARGET for r in results)
    fn = sum(r["expected"] and r["skill"] != TARGET for r in results)
    tn = len(results) - tp - fp - fn
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    local = Path.home() / ".local" / "bin" / "claude.exe"
    claude = shutil.which("claude") or (str(local) if local.exists() else None)
    if not claude:
        sys.exit("Chưa tìm thấy Claude Code.")
    prepare_project()
    prompts = load_prompts()[:int(sys.argv[1]) if len(sys.argv) > 1 else None]
    results = []
    for number, (prompt, expected) in enumerate(prompts, 1):
        skill, error, available = run_prompt(claude, prompt)
        if number == 1:
            print("Skill có sẵn:", ", ".join(available) or "(không rõ)")
        if error:
            sys.exit(f"Dừng ở câu {number}: {error}. Không tính điểm.")
        ok = (skill == TARGET) == expected
        results.append({"prompt": prompt, "expected": expected, "skill": skill, "ok": ok})
        print(f"{number:2} {'đúng' if ok else 'SAI '} | chọn: {skill or '-'} | {prompt}", flush=True)
    summary = score(results)
    print(summary)
    (ROOT / "tests" / "trigger-results.json").write_text(
        json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
