"""Ghi lại ba tầng nạp của skill (S02): metadata, body, script.

Cách chạy: py -B -X utf8 run_loading_trace.py
Mong đợi: hỏi thử = chỉ tầng 1; email 1 = cả ba tầng; email 3 (thiếu mã đơn) = tầng 1 và 2.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from run_eval import HERE, PROMPT, SOURCE
from run_traces import ALLOWED, MODEL, SKILL, clean

PROBE = f"""Không dùng tool nào. Trả lời hai câu về skill {SKILL}:
1. Chép nguyên văn description của skill.
2. Bước 4 trong body của SKILL.md yêu cầu chạy lệnh gì? Nếu chưa đọc được body thì trả lời "chưa thấy body", không đoán."""


def run_one(job):
    label, prompt = job
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name).resolve()
        target = folder / ".claude" / "skills" / SKILL
        shutil.copytree(SOURCE / SKILL, target, ignore=shutil.ignore_patterns("__pycache__"))
        for place in (folder, target / "assets"):
            shutil.copy(HERE / "orders.json", place)
        done = subprocess.run(
            [claude, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose", "--max-turns", "10",
             "--setting-sources", "project", "--allowedTools", *ALLOWED],
            input=prompt, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=240)
        steps = []
        for line in done.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            if kind == "system" and event.get("subtype") == "init":
                steps.append({"tier": 1, "event": "session start", "skill_listed": SKILL in event.get("skills", [])})
            elif kind == "result":
                steps.append({"event": "end", "subtype": event.get("subtype"), "answer": clean(event.get("result") or "", folder)})
            elif kind in ("assistant", "user"):
                content = event["message"]["content"]
                blocks = content if isinstance(content, list) else [{"type": "text", "text": content}]
                for block in blocks:
                    if block.get("type") == "tool_use":
                        text = clean(block["input"], folder)
                        tier = 2 if block["name"] == "Skill" else 3 if "check_refund.py" in text else None
                        steps.append({"tier": tier, "event": "tool call", "tool": block["name"], "input": text})
                    elif block.get("type") == "tool_result":
                        steps.append({"event": "tool result", "text": clean(block.get("content"), folder)[:400]})
                    elif kind == "user" and "Mẫu kết quả" in block.get("text", ""):
                        text = clean(block["text"], folder)
                        steps.append({"tier": 2, "event": "SKILL.md body added", "characters": len(text), "starts_with": text[:160]})
    return {"case": label, "tiers": sorted({s["tier"] for s in steps if s.get("tier")}), "steps": steps}


def main():
    cases = {c["id"]: c["email"] for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8"))}
    jobs = [("probe", PROBE), ("email 1", PROMPT.format(email=cases[1])), ("email 3", PROMPT.format(email=cases[3]))]
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(run_one, jobs))
    lines = (SOURCE / SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines()
    text = json.dumps({"skill_md_lines": len(lines), "recommended_max_lines": 500, "sessions": rows}, ensure_ascii=False, indent=2)
    text = re.sub(rf"\b{re.escape(Path.home().name)}\b", "<user>", text, flags=re.I)
    (HERE / "loading-trace.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
