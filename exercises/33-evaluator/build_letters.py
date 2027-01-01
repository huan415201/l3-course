"""Đưa lỗi trong flaws.json vào thư, trộn thứ tự, rồi ghi letters.json cho người chấm và evaluator. Không gọi API.

Cách chạy: py -B -X utf8 build_letters.py, hoặc thêm round-2 cho bộ thư của lần đo lại. letters.json không cho biết lá nào bị cố ý làm hỏng. Bảng đối chiếu nằm trong letters-key.json.
Hai lá thư của cùng một email luôn ở cùng một nhóm: dev để chỉnh evaluator, test chỉ dùng để đo một lần. Mọi lá của round-2 đều thuộc nhóm test.
"""
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV_EMAILS = {"": 8, "round-2": 0}
NAMES = {"refund": "Trả game", "order": "Xem đơn", "sale": "Giá", "stock": "Tồn kho", "fix": "Cách sửa lỗi", "other": "Việc khác"}


def load(name, folder=""):
    return json.loads((HERE / folder / name).read_text(encoding="utf-8"))


def save(name, data, folder=""):
    (HERE / folder / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def usd(value):
    return f"{value:g} USD"


def describe(result, show_staff=True):
    """Kết quả của một việc, viết bằng câu đọc được. Người chấm và evaluator thấy cùng một nội dung.

    show_staff: cho thấy lỗi không có cách sửa đã được code chuyển cho nhân viên. Bộ thư đầu chưa có câu này.
    """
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
    if show_staff and result["need"] == "fix" and status == "not_found":
        parts.append("Việc này đã được chuyển cho nhân viên xem.")
    return " ".join([f"{title}.", *([result["note"]] if "note" in result else []), *parts])


def lay_out(letter):
    """Xuống dòng cho mỗi ý và mỗi bước, không đổi chữ nào. Chỉ dùng cho round-2, vì thư được viết trước khi prompt v3 yêu cầu xuống dòng."""
    new = re.sub(r"(?<=[.:]) (?=(?:\d\.|Bước \d:) )", "\n", letter)
    new = re.sub(r"(?<=[.?!]) (?=(?:Về|Đơn ORD|Lưu ý|Bạn lưu ý|Chúng tôi đã|Hiện Hades|Cảm ơn|Rất mong|Trân trọng|Nếu cần|Nếu bạn cần|Bạn cần thêm)\b)", "\n\n", new)
    assert new.split() == letter.split()
    return new


def build(folder=""):
    raw, flaws = load("raw-letters.json", folder), {f["id"]: f for f in load("flaws.json", folder)["flaws"]}
    dice = random.Random(33)
    emails = sorted({r["id"].split("-")[0] for r in raw})
    dev = set(dice.sample(emails, DEV_EMAILS[folder]))
    dice.shuffle(raw)
    letters, key, prefix = [], [], "M" if folder else "L"
    for n, r in enumerate(raw, 1):
        letter, flaw = r["letter"], flaws.get(r["id"])
        for old, new in flaw["edits"] if flaw else []:
            assert letter.count(old) == 1, (r["id"], old)
            letter = letter.replace(old, new)
        letter = lay_out(letter) if folder else letter
        letters.append({"id": f"{prefix}{n:02}", "email": r["email"], "results": [describe(x, show_staff=bool(folder)) for x in r["results"]], "letter": letter})
        key.append({"id": f"{prefix}{n:02}", "from": r["id"], "group": "dev" if r["id"].split("-")[0] in dev else "test", "flaw": flaw and flaw["what"], "aimed_at": flaw and flaw["aimed_at"]})
    return letters, key


if __name__ == "__main__":
    folder = "".join(sys.argv[1:])
    letters, key = build(folder)
    save("letters.json", letters, folder)
    save("letters-key.json", {"note": "ĐỪNG MỞ TRƯỚC KHI CHẤM XONG.", "letters": key}, folder)
    print(len(letters), "lá thư")
