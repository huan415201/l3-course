"""MCP server của cửa hàng, chạy qua stdio. Có ba tool đọc, một resource và một prompt.

Host chạy file này như một chương trình con và nói chuyện qua stdin, stdout.
Vì vậy không được print ra stdout: chữ lạ sẽ lẫn vào tin nhắn. Ghi lỗi thì dùng stderr.
"""
import asyncio
import json
import re
import sys
from pathlib import Path

import mcp_types as types
from mcp.server.lowlevel.server import Server
from mcp.server.stdio import stdio_server
from mcp.shared.exceptions import MCPError

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "18-tool-schemas"))
from tools import Shop

DEFINITIONS = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
SHOP = Shop(definitions=DEFINITIONS)  # tool không có trong danh sách này thì Shop từ chối
POLICY_URI = "shop://policy/refund"
LETTER = "late_delivery_letter"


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


async def list_resources(ctx, params):
    """Resource là dữ liệu để đọc, do người dùng hoặc ứng dụng chọn đưa vào."""
    return types.ListResourcesResult(resources=[types.Resource(
        uri=POLICY_URI, name="refund-policy", title="Chính sách hoàn tiền", mime_type="text/markdown",
        description="Các quy tắc hoàn tiền, ghi rõ quy tắc nào hệ thống chưa kiểm tra.")])


async def read_resource(ctx, params):
    if str(params.uri) != POLICY_URI:  # chỉ trả đúng một trang, không đọc file theo đường dẫn client gửi
        raise MCPError(types.INVALID_PARAMS, f"Không có resource này. Chỉ có {POLICY_URI}.")
    text = (HERE / "refund-policy.md").read_text(encoding="utf-8")
    return types.ReadResourceResult(contents=[types.TextResourceContents(uri=POLICY_URI, mime_type="text/markdown", text=text)])


async def list_prompts(ctx, params):
    """Prompt là mẫu câu lệnh, do người dùng chọn chạy."""
    return types.ListPromptsResult(prompts=[types.Prompt(
        name=LETTER, title="Thư xin lỗi giao hàng trễ", description="Soạn thư xin lỗi khách vì đơn giao trễ.",
        arguments=[types.PromptArgument(name="order_number", description="Mã đơn, ví dụ ORD-10003", required=True)])])


async def get_prompt(ctx, params):
    if params.name != LETTER:
        raise MCPError(types.INVALID_PARAMS, f"Không có prompt này. Chỉ có {LETTER}.")
    number = (params.arguments or {}).get("order_number", "")
    if not re.fullmatch(r"ORD-[0-9]{5}", number):  # chữ này được ghép vào lời dặn cho model, nên phải kiểm tra
        raise MCPError(types.INVALID_PARAMS, "order_number phải có dạng ORD-10003.")
    text = (HERE / "late-delivery-letter.md").read_text(encoding="utf-8").replace("{order_number}", number)
    return types.GetPromptResult(messages=[types.PromptMessage(role="user", content=types.TextContent(type="text", text=text))])


server = Server("game-shop", version="0.2.0", on_list_tools=list_tools, on_call_tool=call_tool, on_list_resources=list_resources,
                on_read_resource=read_resource, on_list_prompts=list_prompts, on_get_prompt=get_prompt)


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
