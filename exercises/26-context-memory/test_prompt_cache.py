"""Kiểm tra cách tính tiền khi có cache, và request có thật sự bật cache. Không gọi API."""
import sys
import unittest
from pathlib import Path
from unittest import mock

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain.agents.middleware.types import ModelRequest, ModelResponse

sys.path.append(str(Path(__file__).resolve().parent.parent / "22-agent-loop"))
import progress
from measure_cache import cold_usd
from prompt_cache import PromptCache
from tracing import cost

PRICES = (0.10, 0.50)


def usage(tokens_in, tokens_out=0, **details):
    return {"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": tokens_in + tokens_out, "input_token_details": details}


class Cost(unittest.TestCase):
    def test_without_cache_nothing_changes(self):
        self.assertAlmostEqual(cost({"input_tokens": 1_000_000, "output_tokens": 1_000_000}, PRICES), 0.60)
        self.assertAlmostEqual(cost(usage(1_000_000, cache_read=None, cache_creation=None), PRICES), 0.10)

    def test_cache_prices(self):
        """Đúng bảng giá Haiku 5.5: đọc 0,01, lưu 5 phút 0,125, lưu 1 giờ 0,20 USD mỗi triệu token."""
        self.assertAlmostEqual(cost(usage(1_000_000, cache_read=1_000_000), PRICES), 0.01)
        self.assertAlmostEqual(cost(usage(1_000_000, cache_read=0, cache_creation=0, ephemeral_5m_input_tokens=1_000_000), PRICES), 0.125)
        self.assertAlmostEqual(cost(usage(1_000_000, cache_creation=1_000_000), PRICES), 0.125)
        self.assertAlmostEqual(cost(usage(1_000_000, ephemeral_1h_input_tokens=1_000_000), PRICES), 0.20)

    def test_mixed_call(self):
        """4.000 đọc, 500 lưu, 500 thường: 400 + 625 + 500 token quy đổi."""
        self.assertAlmostEqual(cost(usage(5000, cache_read=4000, ephemeral_5m_input_tokens=500), PRICES), 1525 * 0.10 / 1e6)


class Cache(unittest.TestCase):
    def test_request_asks_for_cache_and_calls_are_recorded(self):
        seen = []

        def handler(request):
            seen.append(request)
            return ModelResponse(result=[AIMessage("thư", usage_metadata=usage(5000, cache_read=4000, ephemeral_5m_input_tokens=1000))])

        cache = PromptCache()
        model = ChatAnthropic(model="claude-haiku-5-5", api_key="không phải key thật")
        cache.wrap_model_call(ModelRequest(model=model, messages=[HumanMessage("email")], system_message=SystemMessage("quy tắc")), handler)
        self.assertEqual(seen[0].model_settings["cache_control"]["type"], "ephemeral")
        self.assertIn("cache_control", seen[0].system_message.content[-1])
        self.assertEqual(cache.calls, [{"input": 5000, "read": 4000, "write": 1000}])

    def test_real_flow_uses_cache_as_the_last_guard(self):
        """Đứng cuối thì mới đánh dấu đúng prompt mà các guard khác đã sửa."""
        for cache in (True, False):
            with mock.patch.object(progress, "handle_saved", side_effect=RuntimeError) as saved, self.assertRaises(RuntimeError):
                progress.handle_with_progress("db", "MAIL-1", None, "saves", "folder", guards=["guard khác"], cache=cache)
            self.assertEqual(isinstance(saved.call_args.kwargs["guards"][-1], PromptCache), cache)

    def test_cold_price_turns_the_first_read_into_a_write(self):
        row = {"usd": 0.002, "calls": [{"input": 5000, "read": 4000, "write": 1000}, {"input": 5500, "read": 5000, "write": 500}]}
        self.assertAlmostEqual(cold_usd(row), 0.002 + 4000 * (0.125 - 0.01) / 1e6)


if __name__ == "__main__":
    unittest.main()
