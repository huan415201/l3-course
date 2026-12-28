"""Gọi model một lần và nhận câu trả lời đúng cấu trúc, với giới hạn token và thời gian thật sự được gửi đi.

Không dùng with_structured_output(include_raw=True).invoke(..., max_tokens=...), vì LangChain bỏ các tham số này mà không báo lỗi.
Xem exercises/29-observability/root-cause.md.
"""
from anthropic import transform_schema
from pydantic import ValidationError


def ask_structured(model, schema, messages, timeout, max_tokens):
    """Trả về (kết quả, message). Kết quả là None nếu câu trả lời không đúng cấu trúc hoặc chưa viết xong."""
    config = {"format": {"type": "json_schema", "schema": transform_schema(schema)}}
    raw = model.invoke(messages, output_config=config, timeout=timeout, max_tokens=max_tokens)
    if raw.response_metadata.get("stop_reason") != "end_turn":
        return None, raw
    try:
        return schema.model_validate_json(raw.text), raw
    except ValidationError:
        return None, raw
