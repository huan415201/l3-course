"""Kiểm tra hình dạng file CSV: có dữ liệu, các dòng đủ số cột, không có dòng trống.

Script này KHÔNG so nội dung với PDF gốc.
Cách chạy: validate.py FILE.csv [FILE2.csv ...]
Mã kết thúc: 0 = đạt, 1 = có lỗi.
"""
import csv
import sys
from pathlib import Path


def check(path):
    if not path.is_file():
        return ["không tìm thấy file"], []
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    if len(rows) < 2:
        return ["cần ít nhất 1 dòng tiêu đề và 1 dòng dữ liệu"], []

    errors, warnings = [], []
    width = len(rows[0])
    for number, row in enumerate(rows, 1):
        if not any(cell.strip() for cell in row):
            errors.append(f"dòng {number} trống")
        elif len(row) != width:
            errors.append(f"dòng {number} có {len(row)} cột, cần {width}")
        elif not all(cell.strip() for cell in row):
            warnings.append(f"dòng {number} có ô trống, nên xem lại trong PDF")
    return errors, warnings


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit("Cách chạy: validate.py FILE.csv [FILE2.csv ...]")
    failed = False
    for name in sys.argv[1:]:
        errors, warnings = check(Path(name))
        failed = failed or bool(errors)
        print(f"{'LỖI' if errors else 'ĐẠT'}: {name}")
        for text in errors:
            print(f"  lỗi: {text}")
        for text in warnings:
            print(f"  cảnh báo: {text}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
