"""Cho agent xử lý từng email trong một phiên mới, ghi lại trace và so với đáp án.

Cách chạy: py -B -X utf8 run_traces.py
Trace đã bỏ đường dẫn riêng của máy trước khi lưu, vì repo đang Public.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = "refund-proposal"
MODEL = "claude-haiku-5-5"
RULE = "(py *check_refund.py *)"
ALLOWED = [f"Skill({SKILL})", "Read", f"Bash{RULE}", f"PowerShell{RULE}"]


def clean(value, folder):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    for root, label in ((str(folder), "<project>"), (str(Path.home()), "<home>")):
        # Khớp cả C:\\x, C:\\\\x (trong JSON), C:/x và /c/x
        parts = [re.escape(p) for p in re.split(r"[\\/]+", root)]
        drive = parts[0][0]
        text = re.sub(rf"(?:{drive}:|/{drive})[\\/]+" + r"[\\/]+".join(parts[1:]), label, text, flags=re.I)
    return text


def read_trace(lines, folder):
    steps, answer = [], None
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            answer = event.get("result")
            steps.append({"end": event.get("subtype"), "turns": event.get("num_turns"),
                          "denied": len(event.get("permission_denials") or [])})
        elif event.get("type") in ("assistant", "user"):
            content = event["message"]["content"]
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_use":
                    steps.append({"tool": block["name"], "input": clean(block["input"], folder)})
                elif block.get("type") == "tool_result":
                    steps.append({"result": clean(block.get("content"), folder)[:400],
                                  "error": bool(block.get("is_error"))})
    return steps, clean(answer or "", folder)


def parse_answer(text):
    """Lấy khối JSON đề xuất trong câu trả lời, hoặc None."""
    start, end = text.find("{"), text.rfind("}")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def run_case(case):
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name).resolve()
        shutil.copytree(HERE / SKILL, folder / ".claude" / "skills" / SKILL,
                        ignore=shutil.ignore_patterns("__pycache__"))
        done = subprocess.run(
            [claude, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose", "--max-turns", "10",
             "--setting-sources", "project", "--allowedTools", *ALLOWED],
            input=f"Xử lý email này của khách:\n\n<email>\n{case['email']}\n</email>",
            cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=240)
        steps, answer = read_trace(done.stdout.splitlines(), folder)
    data = parse_answer(answer)
    used = any(s.get("tool") == "Skill" and SKILL in s["input"] for s in steps)
    ran = any("check_refund.py" in s.get("input", "") and s.get("tool") in ("Bash", "PowerShell") for s in steps)
    match = isinstance(data, dict) and all(data.get(k) == v for k, v in case["expected"].items())
    return {**case, "skill_used": used, "script_called": ran, "match": match, "proposal": data,
            "answer": answer, "steps": steps, "stderr": clean(done.stderr, folder)[:400]}


def main():
    cases = json.loads((HERE / "trace-cases.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(run_case, cases))
    for r in results:
        print(f"Email {r['id']}: {'đúng' if r['match'] else 'SAI'} | gọi skill: {r['skill_used']} | gọi script: {r['script_called']}")
    (HERE / "traces.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
