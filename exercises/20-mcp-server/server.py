"""MCP server của cửa hàng, chạy qua stdio. Chỉ có ba tool đọc.

Host chạy file này như một chương trình con và nói chuyện qua stdin, stdout.
Vì vậy không được print ra stdout: chữ lạ sẽ lẫn vào tin nhắn. Ghi lỗi thì dùng stderr.
"""
import asyncio
import json
import sys
from pathlib import Path

import mcp_types as types
from mcp.server.lowlevel.server import Server
from mcp.server.stdio import stdio_server

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "18-tool-schemas"))
from tools import Shop

DEFINITIONS = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
SHOP = Shop(definitions=DEFINITIONS)  # tool không có trong danh sách này thì Shop từ chối


async def list_tools(ctx, params):
    """Client hỏi: server có những tool nào?"""
    return types.ListToolsResult(tools=[
        types.Tool(name=t["name"], description=t["description"], input_schema=t["input_schema"],
                   annotations=types.ToolAnnotations(read_only_hint=True))  # chỉ là lời khai của server, không phải bảo đảm
        for t in DEFINITIONS])


async def call_tool(ctx, params):
    """Client yêu cầu chạy một tool. Mọi kiểm tra vẫn nằm trong Shop.run như ở bài 18."""
    try:
        result = SHOP.run(params.name, params.arguments or {})
        text, is_error = result["content"], result["is_error"]
    except Exception as error:  # lỗi trong code của mình: không đưa chi tiết cho model
        print(f"{params.name}: {type(error).__name__}", file=sys.stderr)
        text, is_error = f"{params.name} bị lỗi, chưa rõ kết quả. Đừng gọi lại.", True
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)


server = Server("game-shop", version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
