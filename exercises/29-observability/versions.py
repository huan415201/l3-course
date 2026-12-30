"""Phiên bản của những thứ quyết định cách agent chạy, để ghi vào trace. Đều do code tự lấy, không phải gõ tay."""
import hashlib
import subprocess

import send_paths  # noqa: F401  (thêm đường dẫn tới các bài trước, nên đứng trước ba dòng dưới)
from agent import SYSTEM
from planning import PROMPT as PLAN
from replan import PROMPT as REPLAN
from send_paths import EXERCISES

FILES = {"harness": "25-tool-belt/harness.json", "fix_finder": "28-subagents/agents/fix-finder.md"}


def short_hash(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()[:8]


def prompt_version(text):
    """Tên file có đúng nội dung mà code đang dùng, kèm mã hash. Không tìm thấy thì chỉ có mã hash."""
    for path in sorted(EXERCISES.glob("*/*.v*.md")):
        if path.read_text(encoding="utf-8") == text:
            return f"{path.name.removesuffix('.md')}@{short_hash(text)}"
    return f"không rõ@{short_hash(text)}"


def git(*arguments):
    try:
        return subprocess.run(["git", *arguments], cwd=EXERCISES, capture_output=True, text=True, encoding="utf-8", timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def versions(system=SYSTEM, files=None):
    """Bản nhiều agent (bài 30) có system prompt và file riêng, nên phải truyền vào."""
    commit, changed = git("rev-parse", "--short=8", "HEAD"), git("status", "--porcelain", "--", ".")
    return {"commit": commit or "không rõ",
            "uncommitted": "không rõ" if changed is None else bool(changed),  # True thì mã commit không cho biết đúng code đã chạy
            "system_prompt": prompt_version(SYSTEM), "plan_prompt": prompt_version(PLAN), "replan_prompt": prompt_version(REPLAN),
            **{name: short_hash((EXERCISES / path).read_text(encoding="utf-8")) for name, path in (files or FILES).items()}}
