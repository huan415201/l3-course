"""MCP server có kiểm tra chủ đơn, chạy qua stdio. Host phải báo đang xử lý email nào.

Cách chạy: py -B -X utf8 server.py --email-id MAIL-1
"""
import argparse
import asyncio
import sys

import mcp_types as types
from mcp.server.lowlevel.server import Server
from mcp.server.stdio import stdio_server

import database
from secure_shop import DEFINITIONS, SecureShop


def build(shop):
    async def list_tools(ctx, params):
        return types.ListToolsResult(tools=[
            types.Tool(name=t["name"], description=t["description"], input_schema=t["input_schema"],
                       annotations=types.ToolAnnotations(read_only_hint=t["name"] != "propose_refund", destructive_hint=False))
            for t in DEFINITIONS])

    async def call_tool(ctx, params):
        try:
            result = shop.run(params.name, params.arguments or {})
            text, is_error = result["content"], result["is_error"]
        except Exception as error:  # không đưa chi tiết lỗi của code cho model
            print(f"Lỗi khi chạy tool: {type(error).__name__}", file=sys.stderr)
            text, is_error = "Tool bị lỗi, chưa rõ kết quả. Đừng gọi lại.", True
        return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)

    return Server("game-shop", version="0.3.0", on_list_tools=list_tools, on_call_tool=call_tool)


async def main(server):
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--email-id", required=True)
    parser.add_argument("--db", default=str(database.DB))
    options = parser.parse_args()
    asyncio.run(main(build(SecureShop(options.db, options.email_id))))
