"""Nhân viên duyệt hoặc từ chối đề xuất hoàn tiền, và mỗi quyết định được ghi vào sổ. Hoàn tiền ở đây là giả lập.

Đây là phần của nhân viên. Agent và MCP server không có tool nào gọi tới file này.
"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "21-mcp-permissions"))
import database  # noqa: E402

# Hai trigger làm sổ chỉ ghi thêm được, không sửa hay xóa được dòng cũ bằng lệnh SQL thường.
TABLES = """
CREATE TABLE IF NOT EXISTS approvals (id INTEGER PRIMARY KEY, time TEXT NOT NULL, staff_id TEXT NOT NULL, proposal_id TEXT NOT NULL,
    order_number TEXT NOT NULL, products TEXT NOT NULL, amount_cents INTEGER NOT NULL, decision TEXT NOT NULL, reason TEXT NOT NULL,
    corrects INTEGER REFERENCES approvals);
CREATE TABLE IF NOT EXISTS follow_ups (proposal_id TEXT PRIMARY KEY, task TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0);
CREATE TRIGGER IF NOT EXISTS approvals_no_update BEFORE UPDATE ON approvals BEGIN SELECT RAISE(ABORT, 'sổ duyệt không được sửa'); END;
CREATE TRIGGER IF NOT EXISTS approvals_no_delete BEFORE DELETE ON approvals BEGIN SELECT RAISE(ABORT, 'sổ duyệt không được xóa'); END;
"""


class Refused(Exception):
    """Quyết định không hợp lệ nên chưa có gì thay đổi."""


def decide(path, staff_id, proposal_id, decision, reason, seen_products, seen_amount_usd):
    """Ghi một quyết định. seen_* là những gì nhân viên nhìn thấy trên màn hình lúc bấm nút."""
    if decision not in ("approved", "rejected"):
        raise Refused("quyết định phải là approved hoặc rejected")
    if not staff_id.strip() or not reason.strip():
        raise Refused("phải có mã nhân viên và lý do")
    with database.connect(path) as db:
        db.executescript(TABLES)
        db.isolation_level = None
        db.execute("BEGIN IMMEDIATE")  # hai nhân viên bấm cùng lúc thì chỉ một người được
        try:
            p = next((p for p in database.load_proposals(db).values() if p["proposal_id"] == proposal_id), None)
            if p is None or p["status"] in ("approved", "rejected"):
                raise Refused(f"{proposal_id} không có hoặc đã được quyết định rồi")
            if set(p["products"]) != set(seen_products) or p["amount_usd"] != database.usd(database.cents(seen_amount_usd)):
                raise Refused(f"{proposal_id} đã thay đổi sau khi bạn mở ra xem, hãy xem lại")
            amount = database.cents(p["amount_usd"])
            if decision == "approved":
                paid = db.execute("SELECT sum(paid_cents) FROM order_items WHERE order_number = ?", (p["order_number"],)).fetchone()[0]
                [refunded] = db.execute("SELECT refunded_cents FROM orders WHERE number = ?", (p["order_number"],)).fetchone()
                if refunded or not 0 < amount <= paid:
                    raise Refused("đơn đã được hoàn trước đó, hoặc số tiền không hợp lệ")
                db.execute("UPDATE orders SET refunded_cents = ? WHERE number = ?", (amount, p["order_number"]))
            db.execute("UPDATE proposals SET status = ? WHERE proposal_id = ?", (decision, proposal_id))
            db.execute("INSERT INTO approvals (time, staff_id, proposal_id, order_number, products, amount_cents, decision, reason) VALUES (?,?,?,?,?,?,?,?)",
                       (database.now(), staff_id, proposal_id, p["order_number"], json.dumps(p["products"], ensure_ascii=False), amount, decision, reason))
            db.execute("INSERT INTO follow_ups (proposal_id, task) VALUES (?, 'báo kết quả cho khách')", (proposal_id,))
            db.execute("COMMIT")  # tiền, trạng thái, sổ và việc báo khách cùng được lưu, hoặc không có gì được lưu
        except BaseException:
            db.execute("ROLLBACK")
            raise


def correct(path, staff_id, row_id, reason):
    """Đính chính lý do của một dòng bằng cách thêm dòng mới trỏ về dòng đó. Dòng cũ và quyết định giữ nguyên."""
    if not staff_id.strip() or not reason.strip():
        raise Refused("phải có mã nhân viên và lý do")
    with database.connect(path) as db, db:
        done = db.execute("INSERT INTO approvals (time, staff_id, proposal_id, order_number, products, amount_cents, decision, reason, corrects) "
                          "SELECT ?, ?, proposal_id, order_number, products, amount_cents, 'correction', ?, id FROM approvals "
                          "WHERE id = ? AND corrects IS NULL", (database.now(), staff_id, reason, row_id)).rowcount
    if not done:
        raise Refused(f"không có quyết định số {row_id} để đính chính")


def read_log(path):
    with database.connect(path) as db:
        db.row_factory = sqlite3.Row
        return [{**dict(row), "products": json.loads(row["products"])} for row in db.execute("SELECT * FROM approvals ORDER BY id")]


def refunds_without_approval(path):
    """Các đơn được hoàn tiền mà sổ không có quyết định approved. Danh sách này phải luôn rỗng, trừ đơn hoàn từ trước khi có sổ."""
    with database.connect(path) as db:
        return [n for [n] in db.execute("SELECT number FROM orders WHERE refunded_cents > 0 AND number NOT IN "
                                        "(SELECT order_number FROM approvals WHERE decision = 'approved')")]
