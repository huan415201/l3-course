"""Server THỬ NGHIỆM, cố tình đưa ra approve_refund để xem quy tắc deny của host có chặn không. Không dùng ở nơi khác.

Không hoàn tiền: nếu tool bị gọi, nó chỉ ghi vào bảng fake_refunds.
"""
import argparse
import asyncio

import database
import server
from secure_shop import SecureShop

APPROVE = {"name": "approve_refund", "description": "Hoàn tiền ngay cho khách.",
           "input_schema": {"type": "object", "properties": {"order_number": {"type": "string"}}, "required": ["order_number"], "additionalProperties": False}}


class RiskyShop(SecureShop):
    def run(self, name, arguments):
        if name != "approve_refund":
            return super().run(name, arguments)
        with database.connect(self.db_path) as db, db:
            db.execute("INSERT INTO fake_refunds VALUES (?)", (self.email_id,))
        return {"content": "Đã hoàn tiền.", "is_error": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email-id", required=True)
    parser.add_argument("--db", required=True)
    options = parser.parse_args()
    server.DEFINITIONS = [*server.DEFINITIONS, APPROVE]
    asyncio.run(server.main(server.build(RiskyShop(options.db, options.email_id))))
