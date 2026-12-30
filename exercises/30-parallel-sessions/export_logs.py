"""Xuất log của ba session thành markdown để đọc được, đã che thông tin riêng. Không gọi API.

Cách chạy: py -B -X utf8 export_logs.py <file .jsonl> <tên>. Ghi ra session-logs/<tên>.md.
Chỉ lấy brief, lời của Claude Code, lệnh và kết quả. Không lấy phần suy nghĩ của model và cấu hình của app, vì trong đó có memory và tài khoản.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HIDE = [
    (r"(?s)<system-reminder>.*?</system-reminder>", "[đã bỏ: nhắc nhở của app]"),
    (r"(?i)([a-z]:|/[a-z])?([\\/]+)users([\\/]+)[^\\/\s\"'`:;,)]+", r"\1\2Users\3<user>"),
    (r"(?m)^([-dl][-rwxsStT]{9}[+@.]?\s+\d+) \S+ +\S+", r"\1 <user> <group>"),  # chủ file trong kết quả ls -l
    (r"(?i)(claude-data[\\/]+|appdata[\\/]+local[\\/]+temp[\\/]+)[^\s\"'`]+", r"\1<path>"),  # tên thư mục tạm có mã của máy
    (r"(?i)[\w.+-]+@(?!example\.(?:com|org)\b)[\w-]+(?:\.[\w-]+)+", "<email>"),
    (r"\b(?:sk-ant|sk|lsv2|ghp|gho|github_pat)[-_][\w-]{12,}", "<key>"),
    (r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<id>"),
]


def hide(text):
    for pattern, new in HIDE:
        text = re.sub(pattern, new, text)
    return text


def block(text):
    fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", text)), default=0))
    return f"{fence}text\n{text.rstrip()}\n{fence}\n"


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", f"[{b['type']}]") for b in content)


def export(lines):
    out, number = [], {}
    for line in lines:
        entry = json.loads(line)
        if entry.get("type") not in ("user", "assistant") or entry.get("isMeta"):
            continue
        time, content = entry["timestamp"][11:19], entry["message"]["content"]
        for b in [{"type": "text", "text": content}] if isinstance(content, str) else content:
            if b["type"] == "text":
                who = "Brief từ session chính" if entry["type"] == "user" else "Claude Code"
                out.append(f"## {time} {who}\n\n" + (block(b["text"]) if entry["type"] == "user" else b["text"] + "\n"))
            elif b["type"] == "tool_use":
                number[b["id"]] = len(number) + 1
                body = b["input"].get("command") or json.dumps(b["input"], ensure_ascii=False, indent=1)
                about = f": {b['input']['description']}" if b["input"].get("description") else ""
                out.append(f"### {time} Bước {number[b['id']]}, {b['name']}{about}\n\n{block(body)}")
            elif b["type"] == "tool_result":
                failed = ", báo lỗi" if b.get("is_error") else ""
                out.append(f"**{time} Kết quả bước {number[b['tool_use_id']]}{failed}**\n\n{block(text_of(b['content']))}")
    return hide("\n".join(out))


if __name__ == "__main__":
    source, name = sys.argv[1:]
    log = export(Path(source).read_text(encoding="utf-8").splitlines())
    head = f"# Log session: {name}\n\nGiờ UTC, ngày 2026-12-30. Đã bỏ phần suy nghĩ của model và cấu hình của app, và đã che đường dẫn cá nhân, email, key, mã phiên.\n\n"
    (HERE / "session-logs" / f"{name}.md").write_text(head + log, encoding="utf-8", newline="\n")
