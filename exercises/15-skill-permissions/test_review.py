"""Kiểm tra script vẫn là bản đã review và settings.json không bị nới quyền. Chạy: py -B -X utf8 test_review.py"""
import ast
import hashlib
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "11-refund-skill" / "refund-proposal" / "scripts"
REVIEWED_IMPORTS = {"argparse", "json", "re", "decimal", "pathlib", "sys", "check_refund"}


def digest(path):
    # Git trên Windows có thể đổi kiểu xuống dòng, nên chuẩn hóa trước khi tính hash
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class Review(unittest.TestCase):
    def test_scripts_match_reviewed_hash(self):
        record = (HERE / "script-review.md").read_text(encoding="utf-8")
        reviewed = dict(re.findall(r"\| `([\w.]+)` \| `([0-9a-f]{64})` \|", record))
        self.assertEqual({p.name: digest(p) for p in SCRIPTS.glob("*.py")}, reviewed, "script đã đổi, cần review lại")

    def test_only_reviewed_imports(self):
        for path in SCRIPTS.glob("*.py"):
            found = set()
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    found |= {name.name.split(".")[0] for name in node.names}
                elif isinstance(node, ast.ImportFrom):
                    found.add((node.module or "").split(".")[0])
            self.assertLessEqual(found, REVIEWED_IMPORTS)

    def test_settings_stay_narrow(self):
        rules = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))["permissions"]
        self.assertEqual(rules["defaultMode"], "dontAsk")
        self.assertLessEqual({"Edit", "Write", "WebFetch", "WebSearch", "PowerShell"}, set(rules["deny"]))
        for rule in rules["allow"]:
            if rule.startswith("Bash"):
                self.assertRegex(rule, r'^Bash\(py "?[\w./-]*scripts/(check_refund|validate_proposal)\.py"? \*\)$')


if __name__ == "__main__":
    unittest.main()
