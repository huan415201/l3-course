"""Nạp, kiểm tra và điền prompt template.

Thêm phiên bản mới: tạo file prompts/<id>.v<số>.md rồi chạy: py prompts.py lock
"""
import hashlib
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from string import Template

FOLDER = Path(__file__).resolve().parent / "prompts"


class PromptError(Exception):
    """Prompt không dùng được. Không được gọi model."""


@dataclass(frozen=True)
class Prompt:
    id: str
    version: int
    hash: str
    text: str

    def render(self, **values):
        """Điền mẫu. Thiếu, thừa hoặc trống ô nào thì báo lỗi."""
        template = Template(self.text)
        if not template.is_valid():
            raise PromptError(f"{self.id} v{self.version}: bad $ in the template")
        names = set(template.get_identifiers())
        if names != set(values):
            raise PromptError(f"{self.id} v{self.version}: missing {sorted(names - set(values))}, unknown {sorted(set(values) - names)}")
        empty = sorted(k for k, v in values.items() if v is None or not str(v).strip())
        if empty:
            raise PromptError(f"{self.id} v{self.version}: empty {empty}")
        return template.substitute({k: html.escape(str(v), quote=False) for k, v in values.items()})


def read(path):
    # read_text đổi CRLF thành LF, nên Windows và Linux ra cùng một hash
    text = path.read_text(encoding="utf-8")
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_lock(folder):
    path = folder / "lock.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load(prompt_id, version, folder=FOLDER):
    """Trả về Prompt, hoặc báo lỗi khi nội dung file khác với lúc khóa."""
    name = f"{prompt_id}.v{version}"
    path = folder / f"{name}.md"
    if not path.exists():
        raise PromptError(f"{name}: file not found")
    text, digest = read(path)
    locked = read_lock(folder).get(name)
    if locked is None:
        raise PromptError(f"{name}: not locked yet, run: py prompts.py lock")
    if digest != locked:
        raise PromptError(f"{name}: content changed but the version did not, make v{version + 1} instead")
    return Prompt(prompt_id, version, digest, text)


def lock(folder=FOLDER):
    """Khóa hash của các phiên bản mới. Không bao giờ ghi đè hash đã khóa."""
    locked = read_lock(folder)
    added = []
    for path in sorted(folder.glob("*.md")):
        name = path.stem
        if not re.fullmatch(r"[a-z_]+\.v[0-9]+", name):
            raise PromptError(f"{path.name}: name must look like thank_you.v1.md")
        digest = read(path)[1]
        if name not in locked:
            locked[name] = digest
            added.append(name)
        elif locked[name] != digest:
            raise PromptError(f"{name}: content changed but the version did not, make a new version instead")
    (folder / "lock.json").write_text(json.dumps(locked, indent=2) + "\n", encoding="utf-8", newline="\n")
    return added


if __name__ == "__main__":
    if sys.argv[1:] != ["lock"]:
        sys.exit("usage: py prompts.py lock")
    print("locked:", lock() or "nothing new")
