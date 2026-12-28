"""Prompt cache cho agent chính: lần gọi sau đọc lại phần đầu giống hệt lần trước với giá rẻ hơn.

Đã bật cho agent chính trong progress.py. Bước lập plan và subagent chưa dùng. Kết quả đo: cache-results.json.
"""
import sys
from pathlib import Path

from langchain_anthropic.middleware import AnthropicPromptCachingMiddleware

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
from tracing import cache_tokens  # noqa: E402


class PromptCache(AnthropicPromptCachingMiddleware):
    """Middleware của LangChain, thêm danh sách số token của từng lần gọi để đo."""

    def __init__(self):
        super().__init__(ttl="5m", unsupported_model_behavior="ignore")  # model giả trong test không có cache
        self.calls = []

    def wrap_model_call(self, request, handler):
        response = super().wrap_model_call(request, handler)
        usage = response.result[-1].usage_metadata or {}
        read, *written = cache_tokens(usage)
        self.calls.append({"input": usage.get("input_tokens", 0), "read": read, "write": sum(written)})
        return response

    def staff_notes(self, state):
        return []
