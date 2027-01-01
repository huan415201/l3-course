"""Đưa lỗi trong flaws.json vào thư, trộn thứ tự, rồi ghi letters.json cho người chấm và evaluator. Không gọi API.

Cách chạy: py -B -X utf8 build_letters.py. letters.json không cho biết lá nào bị cố ý làm hỏng. Bảng đối chiếu nằm trong letters-key.json.
Hai lá thư của cùng một email luôn ở cùng một nhóm: dev để chỉnh evaluator, test chỉ dùng để đo một lần.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV_EMAILS = 8
NAMES = {"refund": "Trả game", "order": "Xem đơn", "sale": "Giá", "stock": "Tồn kho", "fix": "Cách sửa lỗi", "other": "Việc khác"}


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def save(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def usd(value):
    return f"{value:g} USD"


def describe(result):
    """Kết quả của một việc, viết bằng câu đọc được. Người chấm và evaluator thấy cùng một nội dung."""
    title, status = f"{NAMES[result['need']]}: {result['subject']}".rstrip(": "), result["status"]
    if status == "failed":
        return f"{title}. CHƯA KIỂM TRA ĐƯỢC, vì hệ thống lỗi."
    if status == "staff":
        return f"{title}. Việc này cần nhân viên xử lý. {result['note']}"
    parts = []
    for content in result.get("content", []):
        if isinstance(content, str):
            parts.append("\n" + content.replace("## ", "").replace("\n\n", "\n"))
        elif "proposal" in content:
            p = content["proposal"]
            parts.append(f"Đã tạo đề xuất hoàn {usd(p['amount_usd'])} cho {', '.join(p['products'])}. Đề xuất ĐANG CHỜ nhân viên duyệt, chưa hoàn tiền.")
        elif "items" in content:
            items = ", ".join(f"{i['name']} ({usd(i['paid_usd'])})" for i in content["items"])
            parts.append(f"Đơn gồm {items}. Tổng {usd(content['paid_usd'])}. Đã hoàn {usd(content['refunded_usd'])}.")
        else:
            for m in content["matches"]:
                if "stock" in m:
                    parts.append(f"{m['name']}: còn {m['stock']} bản." if m["stock"] else f"{m['name']}: hết hàng.")
                elif m["on_sale"]:
                    parts.append(f"{m['name']}: đang giảm giá, {usd(m['current_price_usd'])}, giá gốc {usd(m['regular_price_usd'])}.")
                else:
                    parts.append(f"{m['name']}: {usd(m['current_price_usd'])}, không giảm giá.")
    if any("matches" in c for c in result.get("content", []) if isinstance(c, dict)):
        title = NAMES[result["need"]]  # tên game đã có trong từng dòng
    return " ".join([f"{title}.", *([result["note"]] if "note" in result else []), *parts])


def build():
    raw, flaws = load("raw-letters.json"), {f["id"]: f for f in load("flaws.json")["flaws"]}
    dice = random.Random(33)
    emails = sorted({r["id"].split("-")[0] for r in raw})
    dev = set(dice.sample(emails, DEV_EMAILS))
    dice.shuffle(raw)
    letters, key = [], []
    for n, r in enumerate(raw, 1):
        letter, flaw = r["letter"], flaws.get(r["id"])
        for old, new in flaw["edits"] if flaw else []:
            letter = letter.replace(old, new)
        letters.append({"id": f"L{n:02}", "email": r["email"], "results": [describe(x) for x in r["results"]], "letter": letter})
        key.append({"id": f"L{n:02}", "from": r["id"], "group": "dev" if r["id"].split("-")[0] in dev else "test", "flaw": flaw and flaw["what"], "aimed_at": flaw and flaw["aimed_at"]})
    return letters, key


if __name__ == "__main__":
    letters, key = build()
    save("letters.json", letters)
    save("letters-key.json", {"note": "ĐỪNG MỞ TRƯỚC KHI CHẤM XONG.", "letters": key})
    print(len(letters), "lá thư")
