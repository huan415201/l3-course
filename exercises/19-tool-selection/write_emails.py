"""Cho model viết email holdout. Mỗi bộ chỉ chạy một lần, vì chạy lại sẽ ra bộ email khác.

Cách chạy: py -B -X utf8 write_emails.py <file prompt> <file kết quả> <chữ đầu của id>
Bộ một: email-prompt.md holdout-emails.json h. Bộ hai: email-prompt.2.md holdout-emails.2.json k.
Bộ ba: email-prompt.3.md holdout-emails.3.json m.
"""
import json
import os
import sys
from pathlib import Path

import anthropic

PROMPT, OUT, PREFIX = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
GROUPS = ["stock", "sale", "order_info", "staff_order", "staff_other", "refund_clear", "refund_vague", "already_refunded", "no_tool", "multi"]
EMAIL = {"type": "object", "properties": {"group": {"type": "string", "enum": GROUPS}, "email": {"type": "string"}},
         "required": ["group", "email"], "additionalProperties": False}
SCHEMA = {"type": "object", "properties": {"emails": {"type": "array", "items": EMAIL}}, "required": ["emails"], "additionalProperties": False}

if OUT.exists():
    sys.exit(f"Đã có {OUT.name}, không viết đè.")
client = anthropic.Anthropic(api_key=os.environ["L3_COURSE_API_KEY"], timeout=120)
response = client.messages.create(model="claude-haiku-5-5", max_tokens=16000, output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
                                  messages=[{"role": "user", "content": PROMPT.read_text(encoding="utf-8")}])
if response.stop_reason != "end_turn":
    sys.exit(f"Model dừng vì {response.stop_reason}")
emails = json.loads([b.text for b in response.content if b.type == "text"][-1])["emails"]
OUT.write_text(json.dumps([{"id": f"{PREFIX}{i:02d}", **e} for i, e in enumerate(emails, 1)], ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
print(len(emails), "email")
