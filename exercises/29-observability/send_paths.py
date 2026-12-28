"""Thêm đường dẫn tới các bài trước, để các file trong bài này import được."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXERCISES = HERE.parent
sys.path.append(str(EXERCISES / "28-subagents"))
import subagents  # noqa: E402, F401  (file này thêm nốt đường dẫn tới bài 18 đến 27)
