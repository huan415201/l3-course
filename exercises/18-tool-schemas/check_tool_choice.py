"""Xem model nào cho ép gọi tool, và host có chạy được với model không cho ép không. Có tốn tiền API.

Cách chạy: py -B -X utf8 check_tool_choice.py
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

import host
from run import run

HERE = Path(__file__).resolve().parent
TOOLS = json.loads((HERE.parent / "19-tool-selection" / "tools.v6.json").read_text(encoding="utf-8"))
CHOICES = [{"type": "auto"}, {"type": "none"}, {"type": "any"}, {"type": "tool", "name": "check_stock"}]
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5"]


def try_choice(client, model, choice):
    try:
        response = client.messages.create(model=model, max_tokens=2000, tools=TOOLS, tool_choice=choice, output_config={"effort": "low"},
                                          messages=[{"role": "user", "content": "Shop còn Hades không?"}])
    except anthropic.BadRequestError as error:
        return {"model": model, "tool_choice": choice["type"], "status": 400, "message": error.body["error"]["message"]}
    return {"model": model, "tool_choice": choice["type"], "status": 200, "stop_reason": response.stop_reason,
            "tool_uses": [{"name": b.name, "input": b.input} for b in response.content if b.type == "tool_use"]}


def main():
    client = anthropic.Anthropic(api_key=os.environ["L3_COURSE_API_KEY"], max_retries=host.MAX_RETRIES, timeout=60)
    cases = json.loads((HERE / "emails.json").read_text(encoding="utf-8"))
    host.MODEL = "claude-sonnet-5-5"
    with ThreadPoolExecutor(9) as pool:
        choices = list(pool.map(lambda job: try_choice(client, *job), [(m, c) for m in MODELS for c in CHOICES]))
        emails = [r for _, r in pool.map(lambda case: run(case, 1, client, TOOLS), cases)]
    for c in choices:
        print(c)
    for r in emails:
        print(r["id"], "| tool đúng:", r["tools_ok"], "| đề xuất đúng:", r["proposal_ok"], "|", r["tools"])
    print("Token Sonnet qua host:", sum(r["input_tokens"] for r in emails), "vào,", sum(r["output_tokens"] for r in emails), "ra")
    (HERE / "tool-choice.json").write_text(json.dumps({"choices": choices, "sonnet_emails": emails}, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
