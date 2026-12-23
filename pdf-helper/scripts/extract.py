"""Trích các bảng có đường kẻ trong một file PDF ra CSV, mỗi bảng một file.

Cách chạy: extract.py FILE.pdf THU_MUC_KET_QUA [--overwrite]

Mã kết thúc: 0 = có bảng, 2 = đầu vào sai, 3 = không tìm thấy bảng,
4 = PDF scan (chỉ có ảnh), 5 = file kết quả đã tồn tại.
"""
import argparse
import csv
import sys
from pathlib import Path

import pdfplumber


def stop(code, message):
    print(f"LỖI: {message}", file=sys.stderr)
    sys.exit(code)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    # 1. Kiểm tra đầu vào
    if not args.pdf.is_file():
        stop(2, f"Không tìm thấy file {args.pdf}")
    with args.pdf.open("rb") as f:
        if b"%PDF-" not in f.read(1024):
            stop(2, f"{args.pdf.name} không phải file PDF. Skill này chỉ nhận PDF.")

    # 2. Tìm bảng trên từng trang
    tables, scanned = [], []
    try:
        with pdfplumber.open(args.pdf) as pdf:
            for page_no, page in enumerate(pdf.pages, 1):
                if page.images and not page.chars:
                    scanned.append(page_no)
                for table_no, rows in enumerate(page.extract_tables(), 1):
                    tables.append((page_no, table_no, rows))
    except Exception as error:
        stop(2, f"Không đọc được {args.pdf.name} (file hỏng hoặc có mật khẩu?): {error!r}")

    if not tables and scanned:
        stop(4, f"Trang {scanned} chỉ có ảnh (PDF scan), không đọc được chữ. "
                "Chưa thể kết luận là không có bảng.")
    if not tables:
        stop(3, f"Không tìm thấy bảng có đường kẻ trong {args.pdf.name}.")

    # 3. Lưu ra CSV, không tự ghi đè file cũ
    outputs = [(args.out_dir / f"{args.pdf.stem}_trang{p}_bang{t}.csv", rows)
               for p, t, rows in tables]
    existing = [str(path) for path, _ in outputs if path.exists()]
    if existing and not args.overwrite:
        stop(5, f"File đã tồn tại: {', '.join(existing)}. Hỏi người dùng trước khi ghi đè.")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path, rows in outputs:
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerows([[cell or "" for cell in row] for row in rows])
        print(f"Đã lưu {path} ({len(rows)} dòng, {len(rows[0])} cột)")
    if scanned:
        print(f"CẢNH BÁO: trang {scanned} chỉ có ảnh nên chưa được đọc.")


if __name__ == "__main__":
    main()
