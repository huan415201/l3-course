"""Test phần che thông tin riêng của export_logs.py, và quét lại các log đã xuất. Không gọi API."""
import json
import re
import unittest

from export_logs import HERE, export, hide


class Hide(unittest.TestCase):
    def test_private_parts_are_hidden(self):
        for text in (r"C:\Users\Minh\a.txt", "C:/Users/Minh/a.txt", "/c/Users/Minh/a.txt", r'"C:\\Users\\Minh\\a.txt"', "minh.le@shop.vn", "sk-ant-api03-abcdefghijklmnop",
                     "lsv2_pt_0123456789abcdef", "-rw-r--r-- 1 Minh 197121 3915 Dec 30 10:17 a.md", "<system-reminder>\nMinh\n</system-reminder>"):
            with self.subTest(text):
                self.assertNotRegex(hide(text), r"(?i)minh|api03|0123456789")

    def test_fake_customers_stay(self):
        self.assertEqual(hide("binh@example.com hỏi đơn ORD-10003"), "binh@example.com hỏi đơn ORD-10003")

    def test_only_messages_and_tools_are_exported(self):
        def line(type, content):
            return json.dumps({"type": type, "timestamp": "2026-12-30T03:17:34.839Z", "message": {"content": content}})
        log = export([line("user", "Brief"), json.dumps({"type": "attachment", "attachment": {"type": "instructions", "text": "riêng"}}),
                      line("assistant", [{"type": "thinking", "thinking": "nghĩ"}, {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "ls"}}]),
                      line("user", [{"type": "tool_result", "tool_use_id": "a", "content": "```x```"}])])
        self.assertNotRegex(log, "riêng|nghĩ")
        self.assertIn("### 03:17:34 Bước 1, Bash", log)
        self.assertIn("````text\n```x```\n````", log)  # nội dung có ``` thì khung phải dài hơn

    def test_exported_logs_are_clean(self):
        logs = sorted((HERE / "session-logs").glob("*.md"))
        self.assertEqual(len(logs), 3)
        for path in logs:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path.name):
                self.assertEqual(hide(text), text)  # che thêm lần nữa không đổi gì
                self.assertEqual(set(re.findall(r"[\w.+-]+@([\w-]+\.[\w.-]+)", text)) - {"example.com"}, set())


if __name__ == "__main__":
    unittest.main()
