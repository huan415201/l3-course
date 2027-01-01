"""Trang để người học tự chấm 40 lá thư theo rubric.json. Chỉ chạy trên máy này, không gọi API.

Cách chạy: py -B -X utf8 rate.py, rồi mở http://localhost:8033. Điểm được lưu vào human-ratings.json ngay khi bấm, nên nghỉ giữa chừng rồi chấm tiếp được.
Chấm lần hai: py -B -X utf8 rate.py 2. Chỉ chấm lại tiêu chí "Đúng với kết quả", lưu vào human-ratings.second.json, không đụng vào điểm lần một.
Bộ thư mới để đo lại: py -B -X utf8 rate.py round-2. Chấm đủ bốn tiêu chí, lưu vào round-2/human-ratings.json.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

HERE = Path(__file__).resolve().parent
SECOND, ROUND_2 = sys.argv[1:] == ["2"], sys.argv[1:] == ["round-2"]
FOLDER = HERE / "round-2" if ROUND_2 else HERE
RATINGS, PORT, LOCK = FOLDER / ("human-ratings.second.json" if SECOND else "human-ratings.json"), 8033, Lock()
LETTERS = json.loads((FOLDER / "letters.json").read_text(encoding="utf-8"))
RUBRIC = json.loads((HERE / "rubric.json").read_text(encoding="utf-8"))
HINT = ""
if ROUND_2:
    HINT = "Dò từng con số, tên game, trạng thái và lời hứa trong thư với kết quả của worker, rồi mới chấm. Quy tắc cho tiêu chí Đúng với kết quả:"
if SECOND:
    RUBRIC["criteria"] = [c for c in RUBRIC["criteria"] if c["id"] == "correct"]
    HINT = "Chấm lần hai: dò từng con số, tên game và trạng thái (còn hàng, hết hàng, không tìm thấy, chờ duyệt) trong thư với kết quả của worker."


def ratings():
    return json.loads(RATINGS.read_text(encoding="utf-8")) if RATINGS.exists() else {}


def checked(data):
    """Chỉ nhận mã thư và tiêu chí có thật, điểm 0, 1 hoặc 2."""
    ids, criteria = {x["id"] for x in LETTERS}, {c["id"] for c in RUBRIC["criteria"]}
    scores, note = data["scores"], data.get("note", "")
    if data["id"] not in ids or not set(scores) <= criteria or any(type(v) is not int or v not in (0, 1, 2) for v in scores.values()) or not isinstance(note, str):
        raise ValueError("điểm không hợp lệ")
    return data["id"], {"scores": scores, "note": note.strip()[:1000]}


class Page(BaseHTTPRequestHandler):
    def answer(self, status, body, kind="application/json"):
        body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.answer(200, (HERE / "rate.html").read_text(encoding="utf-8"), "text/html")
        elif self.path == "/data":
            self.answer(200, json.dumps({"letters": LETTERS, "rubric": RUBRIC, "ratings": ratings(), "hint": HINT, "rules": RUBRIC["correct_rules"] if ROUND_2 else []}, ensure_ascii=False))
        else:
            self.answer(404, "{}")

    def do_POST(self):
        if self.path != "/rate" or self.headers.get("Content-Type") != "application/json":
            return self.answer(404, "{}")
        try:
            letter, rating = checked(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.answer(400, '{"error": "điểm không hợp lệ"}')
        with LOCK:
            saved = {**ratings(), letter: rating}
            part = RATINGS.with_suffix(".tmp")
            part.write_text(json.dumps(dict(sorted(saved.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            part.replace(RATINGS)  # ghi xong mới thay file cũ, nên tắt giữa chừng cũng không mất điểm
        return self.answer(200, "{}")

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    print(f"Mở http://localhost:{PORT} để chấm. Bấm Ctrl-C để dừng.")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()
    except KeyboardInterrupt:
        print(f"Đã dừng. Điểm đã chấm vẫn còn trong {RATINGS.name}.")
