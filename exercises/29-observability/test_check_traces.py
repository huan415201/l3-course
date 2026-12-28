"""Test phần nhận ra lần gọi model thiếu giới hạn. Không đọc LangSmith."""
import unittest

from check_traces import MOST_TOKENS, problems


def call(**sent):
    return {"invocation_params": sent}


class CheckTraces(unittest.TestCase):
    def test_calls_with_limits_pass(self):
        self.assertEqual(problems(call(max_tokens=2000, timeout=18.6)), [])
        self.assertEqual(problems(call(max_tokens=MOST_TOKENS, timeout=20)), [])  # lần gọi lại khi thư bị cắt

    def test_the_real_failure_is_found(self):
        self.assertEqual(len(problems(call(max_tokens=128000))), 2)

    def test_each_missing_limit_is_found(self):
        self.assertEqual(len(problems(call(max_tokens=2000))), 1)
        self.assertEqual(len(problems(call(timeout=5))), 1)

    def test_a_trace_without_parameters_is_not_called_fine(self):
        for extra in (None, {}, call()):
            self.assertEqual(len(problems(extra)), 1)


if __name__ == "__main__":
    unittest.main(argv=["test_check_traces.py", "-v", "CheckTraces"])
