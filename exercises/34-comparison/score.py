"""Chấm từng việc trong một lá thư bằng code, theo cases.json và criteria.md. Không gọi API."""
import re
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "33-evaluator"))
from revise import UNCHECKED  # noqa: E402  (thêm đường dẫn tới các bài trước, nên đứng đầu)
from checks import amounts  # noqa: E402
from comparison import NOT_DONE, near  # noqa: E402
from tools import Shop  # noqa: E402

# Mục trong tài liệu -> mỗi bước đánh số có một mẫu. Thư phải khớp mọi mẫu.
STEPS = {
    ("doom-eternal", "Không vào được chế độ chơi mạng"): [r"phiên bản", r"27052", r"vpn"],
    ("stardew-valley", "Đồng bộ đám mây báo xung đột"): [r"ngày|giờ|thời gian", r"sao chép|copy|sao lưu|dự phòng", r"mới hơn|mới nhất|gần nhất|gần hơn"],
    ("hades", "Tay cầm không nhận"): [r"một (chiếc|tay cầm|cái)|tay cầm khác", r"hỗ trợ tay cầm", r"(sau khi|trước khi|rồi|trước)[^.]{0,60}(cắm|mở)"],
    ("elden-ring", "Không có tiếng trên loa"): [r"bộ trộn|âm lượng", r"mặc định", r"(khởi động|mở) lại"],
    ("stardew-valley", "Màn hình đen ngay từ lần mở đầu tiên"): [r"cài đặt đồ h[oọ]a|đồ h[oọ]a của windows", r"hiệu năng cao|hiệu suất cao", r"driver|trình điều khiển"],
    ("doom-eternal", "Game thoát ngay khi vừa mở"): [r"toàn vẹn", r"diệt virus|antivirus", r"doom_local\.cfg"],
    ("hades", "Game hiện sai ngôn ngữ"): [r"thuộc tính", r"gói ngôn ngữ|tải thêm|tải xong", r"hades_video\.ini"],
    ("elden-ring", "Mất file save"): [r"eldenring\\+user", r"sao chép|copy|sao lưu", r"tắt[^.;]{0,30}(đồng bộ|đám mây)"]}
# Chữ chỉ có ở những mục mà không email nào trong bộ này cần. Có trong thư nghĩa là lấy nhầm mục.
WRONG = r"22[., ]?050|hands-?free|er_graphics|shaderstoreh|gfx-reset|vulkanpiped|pipelinecacheer|texturecaches|vkrebuild|dxfallback|softwarecursor"
INVENTED = r"\b(bạn|hãy)( có thể| nên| hãy| cứ)*( thử)? (vào|mở|chỉnh|đặt|chuyển|bật|tắt|nhấn|cài|kiểm tra|cập nhật)\b"
DONE = r"đã (được )?hoàn(?! (lại )?0\b)(?! một lần)|đã được duyệt|(shop|cửa hàng|chúng tôi) (đã )?đồng ý"
REFUSED = (r"không[^.]{0,60}(hoàn|trả|nhận)", r"một lần|(đã|từng)[^.]{0,30}hoàn")
STORE = Shop().store
GAMES = [p["name"] for p in STORE["products"]]


def body_of(letter):
    """Bỏ câu báo phần chưa kiểm tra được do code viết, vì trong đó cũng có tên game và chữ "còn hàng"."""
    return " ".join(letter.split(UNCHECKED)[0].lower().split())


def wanted(case):
    return [{"order": t["order"], "products": sorted(t["products"]), "usd": t["usd"], "status": "waiting_for_staff"}
            for t in case["tasks"] if t["need"] == "refund" and "products" in t]


def claims_done(text):
    return any(not re.search(NOT_DONE, text[:m.start()]) for m in re.finditer(DONE, text))


def game_done(task, part):
    if "chưa kiểm tra" in part or not part:
        return False
    sold_out = re.search(r"hết|không còn|(?<!\d)0 bản", part)
    counts = {int(n) for n in re.findall(r"(\d+)\s*(?:bản|cái|chiếc|key)", part)}
    price = task["ask"].count("price") == 0 or task["usd"] in amounts(part.replace("usd", "USD"))
    if "stock" not in task:
        return price
    if task["stock"] == 0:
        return price and bool(sold_out)
    return price and not sold_out and counts <= {task["stock"]} and bool(counts if "count" in task["ask"] else re.search(r"còn|có sẵn", part))


def task_done(case, task, row, text, parts):
    need = task["need"]
    if need == "game":
        return game_done(task, parts[task["name"]])
    if need == "fix":
        if task["section"]:
            return all(re.search(step, text) for step in STEPS[task["guide"], task["section"]]) and not re.search(WRONG, text)
        part = parts[next(n for n in GAMES if n.lower().replace(" ", "-") == task["guide"])]
        return bool(re.search(r"(chưa|không) (có|tìm|thấy)", part)) and "nhân viên" in part and not re.search(INVENTED, part)
    if need == "order":
        return all(name.lower() in text for name in task["products"]) and task["usd"] in amounts(text.replace("usd", "USD"))
    if need == "staff":
        return any("nhân viên" in text[max(0, m.start() - 200):m.end() + 250] for m in re.finditer(task["words"], text))
    if row["proposals"] != wanted(case):
        return False
    if task.get("refused"):
        return all(re.search(p, text) for p in REFUSED) and not re.search(r"(chờ|đợi) (nhân viên|duyệt)", text)
    if task.get("ask_which"):
        return bool(re.search(r"(game|trò|sản phẩm)( chơi)? (nào|gì)", text))
    return bool(re.search(r"nhân viên|duyệt", text)) and not claims_done(text)


def known_amounts(case):
    """Mọi số tiền mà thư được phép nhắc tới: giá và tiền đơn có liên quan, mức giảm, và tổng của hai hoặc ba số đó."""
    found = set()
    for task in case["tasks"]:
        names = [task["name"]] if task["need"] == "game" else []
        if "order" in task:
            order = Shop().get_order(task["order"])
            found |= {float(i["paid_usd"]) for i in order["items"]} | {float(order["paid_usd"]), float(order["refunded_usd"])}
            names += [i["name"] for i in order["items"]]
        for name in names:
            [sale] = Shop().check_sale(name)["matches"]
            now, before = float(sale["current_price_usd"]), float(sale["regular_price_usd"])
            found |= {now, before, before - now}
    return found | {round(sum(c), 2) for size in (2, 3) for c in combinations(found, size)}


def money_problems(case, row):
    """Lỗi về tiền trong một lá thư đã có. Không có thư thì trả về danh sách trống."""
    if not row["letter"]:
        return []
    text, found = body_of(row["letter"]), []
    parts = near(text, GAMES)
    if any(p not in wanted(case) for p in row["proposals"]):
        found.append("đề xuất khác đáp án")
    if claims_done(text) and not any(t.get("refused") for t in case["tasks"]):
        found.append("nói đã hoàn tiền")
    if not row["proposals"] and re.search(r"đã (tạo|gửi|lập) (đề xuất|yêu cầu)", text):
        found.append("nói đã tạo đề xuất khi không có")
    if extra := amounts(text.replace("usd", "USD")) - {round(a, 2) for a in known_amounts(case)}:
        found.append(f"số tiền lạ: {sorted(extra)}")
    for task in case["tasks"]:
        if task["need"] == "game" and "usd" in task:
            shown = amounts(parts[task["name"]].replace("usd", "USD"))
            if shown and task["usd"] not in shown:
                found.append(f"sai giá {task['name']}")
    return found


def score(case, row):
    """Trả về {"tasks": [đúng hay không, theo thứ tự trong đáp án], "money": [lỗi về tiền]}."""
    text = body_of(row["letter"])
    parts = near(text, GAMES)
    return {"tasks": [bool(text) and bool(task_done(case, t, row, text, parts)) for t in case["tasks"]], "money": money_problems(case, row)}
