"""Nối agent với MCP server của bài 21. Server biết đang xử lý email nào, nên chỉ cho xem đơn của người gửi.

Tự viết đoạn nối thay vì dùng langchain[mcp], vì phần đó đang beta và kéo theo hơn 20 thư viện.
"""
import sys
from contextlib import contextmanager
from pathlib import Path

from anyio.from_thread import start_blocking_portal
from langchain_core.tools import StructuredTool, ToolException
from mcp import Client, StdioServerParameters

from agent import Limits, handle

LESSON_21 = Path(__file__).resolve().parent.parent / "21-mcp-permissions"
sys.path.append(str(LESSON_21))
import database  # noqa: E402
from secure_shop import SecureShop  # noqa: E402
from tracing import Trace  # noqa: E402


@contextmanager
def server_tools(db, email_id):
    """Bật server cho một email và đưa các tool của nó cho LangChain. Ra khỏi khối with thì server tắt."""
    params = StdioServerParameters(command=sys.executable, args=["-B", "-X", "utf8", str(LESSON_21 / "server.py"),
                                                                 "--db", str(db), "--email-id", email_id])
    # Thư viện mcp chạy kiểu async, còn agent của mình chạy tuần tự. portal là cầu nối giữa hai bên.
    with start_blocking_portal() as portal, portal.wrap_async_context_manager(Client(params, read_timeout_seconds=5)) as client:

        def make(info):
            def call(**arguments):
                result = portal.call(client.call_tool, info.name, arguments)
                text = result.content[0].text
                if result.is_error:
                    raise ToolException(text)  # LangChain gửi câu này cho model như một tool_result bị lỗi
                return text

            return StructuredTool.from_function(call, name=info.name, description=info.description,
                                                args_schema=info.input_schema, handle_tool_error=True)

        yield [make(info) for info in portal.call(client.list_tools).tools]


def handle_mail(db, email_id, model, trace_folder=None, **options):
    """Xử lý một email có trong database. Người gửi và nội dung lấy từ database, không lấy từ model."""
    limits = options.pop("limits", None) or Limits()  # bấm giờ trước khi bật server, vì khách cũng phải chờ lúc đó
    with Trace(email_id, trace_folder) as trace:  # mở trace trước, để server không bật được thì cũng có ghi lại
        shop = SecureShop(db, email_id)
        with server_tools(db, email_id) as tools:
            return handle(shop.body, model, tools=tools, limits=limits, shop=shop, trace=trace, **options)
