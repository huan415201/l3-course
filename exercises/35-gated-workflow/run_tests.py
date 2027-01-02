"""Chạy mọi test của bài 35 cùng lúc và in kết quả. Không gọi API. Chạy: py -B -X utf8 run_tests.py"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def run(path):
    return path.name, subprocess.run([sys.executable, "-B", "-X", "utf8", path.name], cwd=path.parent, capture_output=True, text=True, encoding="utf-8")


with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(run, sorted(Path(__file__).resolve().parent.glob("test_*.py"))))
for name, done in results:
    print("ĐẠT " if done.returncode == 0 else "HỎNG", name, "-", next((line for line in done.stderr.splitlines() if line.startswith("Ran")), ""))
    if done.returncode:
        print(done.stderr)
sys.exit(any(done.returncode for _, done in results))
