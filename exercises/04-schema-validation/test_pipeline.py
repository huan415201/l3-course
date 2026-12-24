"""Test bằng model giả, không gọi model thật. Chạy: py test_pipeline.py"""
import json
import sys
import unittest
from pathlib import Path

from pipeline import MAX_REPAIRS, InvalidOutput, handle, process

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "03-p03-injection"))
from gate import gate

GOOD = '{"request_type": "refund", "order_number": "ORD-10001", "summary": "Customer wants a refund."}'
BAD_CASE = GOOD.replace('"refund"', '"Refund"')


class FakeModel:
    def __init__(self, *outputs):
        self.outputs, self.prompts = list(outputs), []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.outputs[min(len(self.prompts), len(self.outputs)) - 1]


class PipelineTest(unittest.TestCase):
    def test_good_output_needs_one_call(self):
        model = FakeModel(GOOD)
        self.assertEqual(process("hi", model)["status"], "valid")
        self.assertEqual(len(model.prompts), 1)

    def test_bad_output_is_repaired(self):
        model = FakeModel(BAD_CASE, GOOD)
        result = process("hi", model)
        self.assertEqual((result["status"], result["data"]["request_type"], len(model.prompts)), ("valid", "refund", 2))

    def test_repair_prompt_contains_the_exact_error_and_differs(self):
        model = FakeModel(BAD_CASE, GOOD)
        first = process("hi", model)["attempts"][0]
        self.assertIn(first["errors"][0], model.prompts[1])
        self.assertNotEqual(model.prompts[0], model.prompts[1])

    def test_stops_after_the_limit_and_fails_visibly(self):
        model = FakeModel(BAD_CASE)
        result = process("hi", model)
        self.assertEqual(len(model.prompts), 1 + MAX_REPAIRS)
        self.assertEqual(result["status"], "needs_review")
        self.assertTrue(result["reason"])
        self.assertNotIn("data", result)

    def test_downstream_never_sees_invalid_output(self):
        received = []
        with self.assertRaises(InvalidOutput) as caught:
            handle("hi", received.append, FakeModel(BAD_CASE))
        self.assertEqual(received, [])
        self.assertEqual(caught.exception.result["email"], "hi")

    def test_repaired_output_then_goes_through_the_business_gate(self):
        def downstream(data):
            return gate(json.dumps(data), "an@example.com")
        self.assertEqual(handle("hi", downstream, FakeModel(BAD_CASE, GOOD))["team"], "Finance")
        someone_else = GOOD.replace("ORD-10001", "ORD-10002")
        self.assertEqual(handle("hi", downstream, FakeModel(someone_else))["status"], "rejected")


if __name__ == "__main__":
    unittest.main(verbosity=2)
