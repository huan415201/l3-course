"""Cho model viết email holdout từ email-prompt.md. Chỉ chạy một lần, vì chạy lại sẽ ra bộ email khác."""
import json
import os
import sys
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
OUT = HERE / "holdout-emails.json"
GROUPS = ["stock", "sale", "order_info", "refund_clear", "refund_vague", "already_refunded", "no_tool", "multi"]
EMAIL = {"type": "object", "properties": {"group": {"type": "string", "enum": GROUPS}, "email": {"type": "string"}},
         "required": ["group", "email"], "additionalProperties": False}
SCHEMA = {"type": "object", "properties": {"emails": {"type": "array", "items": EMAIL}}, "required": ["emails"], "additionalProperties": False}

if OUT.exists():
    sys.exit("Đã có holdout-emails.json, không viết đè.")
client = anthropic.Anthropic(api_key=os.environ["L3_COURSE_API_KEY"], timeout=120)
response = client.messages.create(model="claude-haiku-5-5", max_tokens=16000, output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
                                  messages=[{"role": "user", "content": (HERE / "email-prompt.md").read_text(encoding="utf-8")}])
if response.stop_reason != "end_turn":
    sys.exit(f"Model dừng vì {response.stop_reason}")
emails = json.loads([b.text for b in response.content if b.type == "text"][-1])["emails"]
OUT.write_text(json.dumps([{"id": f"h{i:02d}", **e} for i, e in enumerate(emails, 1)], ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
print(len(emails), "email")
