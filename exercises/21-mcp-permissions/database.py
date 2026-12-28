"""Dữ liệu của cửa hàng trong SQLite. Tạo database mới từ dữ liệu giả: py -B -X utf8 database.py"""
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = HERE / "shop.db"
TABLES = """
CREATE TABLE products (id TEXT PRIMARY KEY, name TEXT NOT NULL, price_cents INTEGER NOT NULL, sale_price_cents INTEGER, stock INTEGER NOT NULL);
CREATE TABLE orders (number TEXT PRIMARY KEY, customer_email TEXT NOT NULL, refunded_cents INTEGER NOT NULL);
CREATE TABLE order_items (order_number TEXT NOT NULL REFERENCES orders, product_id TEXT NOT NULL REFERENCES products, paid_cents INTEGER NOT NULL);
CREATE TABLE emails (id TEXT PRIMARY KEY, sender TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE proposals (order_number TEXT PRIMARY KEY REFERENCES orders, proposal_id TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
    amount_cents INTEGER NOT NULL, products TEXT NOT NULL, customer_quotes TEXT NOT NULL, warnings TEXT NOT NULL);
CREATE TABLE staff_tasks (time TEXT NOT NULL, email_id TEXT NOT NULL, order_number TEXT NOT NULL);
CREATE TABLE denied_calls (time TEXT NOT NULL, email_id TEXT NOT NULL, tool TEXT NOT NULL, order_number TEXT, reason TEXT NOT NULL);
"""


def cents(usd):
    return None if usd is None else int(usd * 100)


def usd(amount):
    return None if amount is None else Decimal(amount) / 100


def create(path=DB):
    """Tạo file mới. Không ghi đè file đã có, vì trong đó có log."""
    if Path(path).exists():
        raise FileExistsError(f"{path} đã có. Hãy tự xóa nếu muốn tạo lại.")
    store = json.loads((HERE.parent / "18-tool-schemas" / "store.json").read_text(encoding="utf-8"), parse_float=Decimal)
    seed = json.loads((HERE / "seed.json").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(TABLES)
        db.executemany("INSERT INTO products VALUES (?,?,?,?,?)",
                       [(p["id"], p["name"], cents(p["price_usd"]), cents(p["sale_price_usd"]), p["stock"]) for p in store["products"]])
        for number, order in store["orders"].items():
            db.execute("INSERT INTO orders VALUES (?,?,?)", (number, seed["owners"][number], cents(order["refunded_usd"])))
            db.executemany("INSERT INTO order_items VALUES (?,?,?)", [(number, i["id"], cents(i["paid_usd"])) for i in order["items"]])
        db.executemany("INSERT INTO emails VALUES (?,?,?)", [(k, e["sender"], e["body"]) for k, e in seed["emails"].items()])


def connect(path):
    """mode=rw: thiếu file thì báo lỗi, không tự tạo database rỗng."""
    return closing(sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=rw", uri=True))


def get_email(path, email_id):
    with connect(path) as db:
        return db.execute("SELECT sender, body FROM emails WHERE id = ?", (email_id,)).fetchone()


def load_store(path, sender):
    """Dữ liệu đúng khuôn mà Shop cần. Chỉ lấy đơn của người gửi, nên đơn của người khác không vào tới tool."""
    with connect(path) as db:
        products = [{"id": i, "name": n, "price_usd": usd(p), "sale_price_usd": usd(s), "stock": k}
                    for i, n, p, s, k in db.execute("SELECT * FROM products ORDER BY id")]
        orders = {n: {"items": [], "refunded_usd": usd(r)}
                  for n, r in db.execute("SELECT number, refunded_cents FROM orders WHERE customer_email = ?", (sender,))}
        for number, product, paid in db.execute("SELECT * FROM order_items"):
            if number in orders:
                orders[number]["items"].append({"id": product, "paid_usd": usd(paid)})
    return {"products": products, "orders": orders}


def order_exists(path, number):
    """Chỉ dùng để ghi log cho nhân viên, không bao giờ báo cho model."""
    with connect(path) as db:
        return db.execute("SELECT 1 FROM orders WHERE number = ?", (number,)).fetchone() is not None


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_proposals(db):
    rows = db.execute("SELECT order_number, proposal_id, status, amount_cents, products, customer_quotes, warnings FROM proposals")
    return {o: {"proposal_id": i, "status": s, "order_number": o, "products": json.loads(p), "amount_usd": usd(a),
                "customer_quotes": json.loads(q), "warnings": json.loads(w)} for o, i, s, a, p, q, w in rows}


def save_proposal(db, p):
    db.execute("INSERT OR REPLACE INTO proposals VALUES (?,?,?,?,?,?,?)",
               (p["order_number"], p["proposal_id"], p["status"], cents(p["amount_usd"]),
                *(json.dumps(p[k], ensure_ascii=False) for k in ("products", "customer_quotes", "warnings"))))


def save_staff_task(db, email_id, order_number):
    db.execute("INSERT INTO staff_tasks VALUES (?,?,?)", (now(), email_id, order_number))


def log_denied(path, email_id, tool, order_number, reason):
    with connect(path) as db, db:
        db.execute("INSERT INTO denied_calls (time, email_id, tool, order_number, reason) VALUES (?,?,?,?,?)",
                   (now(), email_id, tool, order_number, reason))


def denied_calls(path=DB):
    with connect(path) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM denied_calls ORDER BY rowid")]


if __name__ == "__main__":
    if sys.argv[1:] == ["log"]:
        for row in denied_calls():
            print(json.dumps(row, ensure_ascii=False))
    else:
        create()
        print("Đã tạo", DB.name)
