"""Workflow của bài 35: đọc email -> Gate 1 -> router -> tra cứu -> Gate 2 -> viết thư -> Gate 3 -> chờ nhân viên duyệt.

Kết quả của từng bước nằm trong state, được lưu sau mỗi bước, nên bật lại thì không phải trả tiền lần nữa cho bước đã xong.
Trace không có email, thư hay tên game khách viết. File state thì có, nên phải giữ kín như database.
"""
import json
import sys
import time
from pathlib import Path

from letter import write_letter  # thêm đường dẫn tới các bài trước, nên đứng đầu
from lookup import look_up
from read_email import HERE, NeedsStaff, read_email

sys.path += [str(HERE.parent / "27-guardrails"), str(HERE.parent / "30-parallel-sessions")]
from agent import MAX_EMAIL_CHARS, Limits  # noqa: E402
from comparison import GuideReaderWithNote  # noqa: E402
from guardrails import attack_signs, hand_over, handle_guarded  # noqa: E402
from memory import CustomerMemory  # noqa: E402
from progress import hide_cards  # noqa: E402
from shop_server import SecureShop  # noqa: E402
from tracing import Trace  # noqa: E402

SETTINGS = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
MAX_STARTS = 3  # số lần được bật lại cho một email


def current_agent(db, email_id, model, saves, folder, trace_folder, limits):
    """Agent đang dùng, chạy tiếp với phần thời gian và tiền còn lại của email."""
    return handle_guarded(db, email_id, model, saves, folder, trace_folder=trace_folder, guards=[GuideReaderWithNote(), CustomerMemory()],
                          limit_options={"seconds": limits.time_left(), "usd": limits.max_usd - limits.spent})


def handle_workflow(db, email_id, model, folder, trace_folder=None, limits=None, agent=current_agent, sleep=time.sleep, read_step=read_email):
    """Trả về {"route", "answer", "needs_staff", "usd"}. answer luôn phải chờ nhân viên duyệt. Lỗi bất ngờ thì chuyển cho nhân viên.

    read_step là bước đọc email. Bài 36 thay nó bằng bản đọc 3 lần."""
    folder, limits = Path(folder), limits or Limits()
    folder.mkdir(parents=True, exist_ok=True)
    body, path = SecureShop(db, email_id).body, folder / f"{email_id}.state.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"starts": 0, "usd": 0, "reading": None, "lookup": None, "letter": None}
    limits.spent = state["usd"]
    state["starts"] += 1

    def save(**changes):
        state.update(changes, usd=limits.spent)
        draft = path.with_suffix(".tmp")  # ghi ra file tạm rồi đổi tên, để mất điện giữa chừng không để lại file hỏng
        draft.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        draft.replace(path)

    with Trace(email_id, trace_folder) as trace:
        def step(name, started, **fields):
            trace.add(name, **fields, usd_total=round(limits.spent, 6), seconds=round(time.monotonic() - started, 2))

        def to_staff(reason):
            save()
            trace.end("needs_staff", [reason], usd=round(limits.spent, 6))
            return {"route": "staff", **hand_over(db, email_id, folder, [hide_cards(reason)]), "usd": limits.spent}

        try:
            save()
            if state["starts"] > MAX_STARTS:
                return to_staff(f"đã bật lại quá {MAX_STARTS} lần mà vẫn chưa xong")
            signs = attack_signs(body)
            trace.add("input_gate", signs=signs, chars=len(body))
            if signs:
                return to_staff(f"email có dấu hiệu tấn công: {', '.join(signs)}")
            if len(body) > MAX_EMAIL_CHARS:
                return to_staff(f"email dài {len(body)} ký tự, vượt giới hạn {MAX_EMAIL_CHARS}")

            started, resumed = time.monotonic(), state["reading"] is not None
            read = state["reading"] or read_step(model, body, limits, SETTINGS["min_confidence"], sleep)
            reading = read["reading"] or {}
            save(reading=read if read["route"] != "staff" else None)
            step("reading_gate", started, route=read["route"], label=reading.get("label"), confidence=reading.get("confidence"),
                 redone=read["redone"], resumed=resumed, **({"votes": read["votes"]} if "votes" in read else {}))
            if read["route"] == "staff":
                return to_staff("bước đọc email: " + "; ".join(read["reasons"]))

            route = read["route"]
            if route == "workflow":
                started = time.monotonic()
                found = look_up(reading, db, email_id, SETTINGS["min_similarity"], limits.time_left, sleep)
                step("lookup_gate", started, status=found["status"], match=found["match"])
                if found["status"] == "staff":
                    return to_staff("bước tra cứu: " + found["note"])
                route = "agent" if found["status"] == "agent" else route
            if route == "agent":
                trace.end("agent", usd=round(limits.spent, 6))  # agent ghi trace riêng của nó
                result = agent(db, email_id, model, folder / "saves.db", folder, trace_folder, limits)
                return {"route": "agent", **result, "usd": limits.spent}

            started = time.monotonic()
            resumed = state["letter"] is not None and state["lookup"] == found  # dữ liệu đã đổi thì thư cũ không còn đúng
            if not resumed:
                letter, problems = write_letter(model, body, found, limits, sleep)
                save(lookup=found, letter=letter)
            step("letter_gate", started, first_draft_errors=0 if resumed else len(problems), resumed=resumed)
            trace.end("waiting_for_approval", usd=round(limits.spent, 6))
            notes = [f"Khách viết tên game không khớp hẳn, thư đang hỏi lại: {', '.join(found['suggestions'])}"] if found.get("match") == "guess" else []
            return {"route": "workflow", "answer": hide_cards(state["letter"]), "needs_staff": notes, "usd": limits.spent}
        except Exception as error:
            return to_staff(str(error) if isinstance(error, NeedsStaff) else f"hệ thống lỗi: {type(error).__name__}")
