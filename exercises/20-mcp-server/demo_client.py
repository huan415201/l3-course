"""Client nhỏ để xem tin nhắn MCP. Không có model, nên không tốn tiền.

Cách chạy: py -B -X utf8 demo_client.py <file log> [auto|legacy]
legacy là cách bắt tay cũ (initialize), auto thử cách mới (server/discover) trước.
"""
import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

HERE = Path(__file__).resolve().parent


async def main(log, mode):
    params = StdioServerParameters(command=sys.executable, args=["-B", "-X", "utf8", str(HERE / "trace.py"), log,
                                                                 sys.executable, "-B", "-X", "utf8", str(HERE / "server.py")])
    async with Client(params, mode=mode, read_timeout_seconds=20) as client:
        print("Protocol:", client.protocol_version, "| server có:", client.server_capabilities.model_dump(exclude_none=True))
        print("Tool:", [t.name for t in (await client.list_tools()).tools])
        for name, arguments in (("get_order", {"order_number": "ORD-10003"}), ("get_order", {"order_number": "ORD-99999"}),
                                ("propose_refund", {"order_number": "ORD-10003"})):
            result = await client.call_tool(name, arguments)
            print(name, arguments, "| lỗi:", result.is_error, "|", result.content[0].text)
        uri = (await client.list_resources()).resources[0].uri
        print("Resource", uri, "|", (await client.read_resource(uri)).contents[0].text.splitlines()[0])
        prompt = (await client.list_prompts()).prompts[0].name
        print("Prompt", prompt, "|", (await client.get_prompt(prompt, {"order_number": "ORD-10003"})).messages[0].content.text.splitlines()[0])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "auto"))
