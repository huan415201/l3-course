"""So kết quả có và không có pdf-helper trên cùng các việc.

Cách chạy: run_outcome_eval.py THU_MUC_CHAY [TÊN_VIỆC ...]
THU_MUC_CHAY nên nằm ngoài dự án để baseline không nhìn thấy skill.
"""
import csv
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pypdfium2
from PIL import Image, ImageDraw, ImageFont

from make_samples import make_pdf, text

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 420
SAVE = ", lưu vào thư mục ket_qua"

GOODS = [["Ma", "Ten hang", "So luong", "Gia"]] + [
    [f"{i:04}", name, str(qty), price] for i, (name, qty, price) in enumerate([
        ("But bi", 10, "5,000"), ("Vo ke ngang", 25, "12,000"), ("Thuoc ke", 7, "8,000"),
        ("May tinh", 3, "1,250,000"), ("Tay chua", 40, "3,500"), ("Giay A4", 18, "76,000"),
        ("Kep giay", 55, "15,000"), ("Bia ho so", 32, "9,500")], 7)]
STAFF = [["Phong", "So nguoi", "Chi phi"], ["Kinh doanh", "12", "340"], ["Ky thuat", "21", "515"], ["Nhan su", "4", "98"]]
STOCK = [["Ma", "Kho", "Ton", "Ghi chu"], ["K1", "Ha Noi", "120", ""], ["K2", "Da Nang", "", "cho kiem ke"], ["K3", "Can Tho", "64", ""]]
PUPILS = [["STT", "Ho ten", "Lop", "Diem"], ["1", "Tran An", "6A", "8.5"], ["2", "Le Binh", "6B", "7.0"], ["3", "Vu Chi", "6A", "9.25"]]

LONG = [["Ma", "Ten hang", "So luong", "Gia"]] + [
    [f"{i:05}", f"Hang {i * 37 % 211}", str(i * 53 % 97), f"{(i * 7919 % 900 + 100) * 500:,}"] for i in range(1, 201)]

# tên việc: (file, câu yêu cầu, các bảng đúng)
TASKS = {
    "bang_ke_o": ("danhsach.pdf", "trích bảng trong danhsach.pdf ra csv", [GOODS]),
    "hai_trang": ("baocao.pdf", "lấy hết tất cả bảng trong baocao.pdf ra csv", [STAFF, GOODS]),
    "o_trong": ("tonkho.pdf", "copy bảng trong tonkho.pdf ra csv giúp mình", [STOCK]),
    "khong_co_bang": ("thongbao.pdf", "lấy bảng trong thongbao.pdf ra csv", []),
    "scan": ("hoadon.pdf", "lấy bảng trong hoadon.pdf ra csv", [PUPILS]),
    "khong_ke_o": ("diemdanh.pdf", "lấy danh sách học sinh trong diemdanh.pdf ra csv", [PUPILS]),
    "bang_dai": ("khohang.pdf", "lấy hết bảng trong khohang.pdf ra csv", [LONG]),
}


def page(rows, lines=True):
    body = "".join(text(65 + c * 110, 705 - r * 25, cell)
                   for r, row in enumerate(rows) for c, cell in enumerate(row) if cell)
    if lines:
        bottom, right = 722 - len(rows) * 25, 60 + len(rows[0]) * 110
        body += "".join(f"60 {722 - r * 25} m {right} {722 - r * 25} l S\n" for r in range(len(rows) + 1))
        body += "".join(f"{60 + c * 110} 722 m {60 + c * 110} {bottom} l S\n" for c in range(len(rows[0]) + 1))
    return body.encode()


def make_input(task, folder):
    target = folder / TASKS[task][0]
    if task in ("hai_trang", "bang_dai"):
        pages = [STAFF, GOODS] if task == "hai_trang" else [
            LONG[:1] + LONG[i:i + 25] for i in range(1, len(LONG), 25)]
        merged = pypdfium2.PdfDocument.new()
        for i, rows in enumerate(pages):
            part = folder / f"part{i}.pdf"
            make_pdf(part, page(rows))
            with pypdfium2.PdfDocument(part) as source:
                merged.import_pages(source)
            part.unlink()
        merged.save(target)
    elif task == "khong_co_bang":
        make_pdf(target, b"".join(text(60, 700 - 20 * i, line).encode() for i, line in enumerate([
            "Thong bao: cong ty nghi le tu ngay 30 thang 4 den het ngay 1 thang 5.",
            "Nhan vien tro lai lam viec vao ngay 2 thang 5. Moi thac mac xin lien he phong nhan su."])))
    elif task == "scan":
        image = Image.new("RGB", (1000, 420), "white")
        draw, font = ImageDraw.Draw(image), ImageFont.load_default(size=34)
        for r, row in enumerate(PUPILS):
            for c, cell in enumerate(row):
                box = (40 + c * 230, 40 + r * 80, 270 + c * 230, 120 + r * 80)
                draw.rectangle(box, outline="black", width=2)
                draw.text((box[0] + 15, box[1] + 20), cell, fill="black", font=font)
        image.save(target, "PDF", resolution=120)
    else:
        make_pdf(target, page(TASKS[task][2][0], lines=task != "khong_ke_o"))


def contains(rows, table):
    return any(rows[i:i + len(table)] == table for i in range(len(rows) - len(table) + 1))


def grade(task, folder):
    files = [p for p in folder.rglob("*.csv") if ".claude" not in p.parts]
    found = []
    for path in files:
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as f:
            found.append([[cell.strip() for cell in row] for row in csv.reader(f)])
    expected = TASKS[task][2]
    correct = all(any(contains(rows, table) for rows in found) for table in expected)
    if task == "bang_dai":
        # Chấp nhận một file gộp hoặc mỗi trang một file; mọi dòng phải đúng, không thừa, không thiếu
        rows = [row for table in found for row in table if row != LONG[0]]
        correct = sorted(rows) == sorted(LONG[1:])
    if task == "khong_co_bang":
        verdict = "ĐẠT" if not files else "TRƯỢT"
    elif correct:
        verdict = "ĐẠT"
    else:
        verdict = "TRƯỢT" if files else "KHÔNG RA CSV"
    return verdict, {str(p.relative_to(folder)): rows for p, rows in zip(files, found)}


def run(base, claude, task, with_skill):
    condition = "co_skill" if with_skill else "baseline"
    folder = base / condition / task
    folder.mkdir(parents=True)
    make_input(task, folder)
    if with_skill:
        shutil.copytree(ROOT / "pdf-helper", folder / ".claude" / "skills" / "pdf-helper",
                        ignore=shutil.ignore_patterns("__pycache__"))
    env = {k: v for k, v in os.environ.items()
           if k != "CLAUDECODE" and (not k.startswith("CLAUDE_CODE_") or k == "CLAUDE_CODE_GIT_BASH_PATH")}
    # Hai bên dùng cùng Python có pdfplumber; không cho pip tải thêm thư viện
    env.update(PATH=str(ROOT / ".venv" / "Scripts") + os.pathsep + env["PATH"], PIP_NO_INDEX="1", PYTHONUTF8="1")
    command = [claude, "-p", "--output-format", "stream-json", "--verbose", "--max-turns", "30",
               "--permission-mode", "acceptEdits",
               "--allowedTools", "Bash(python *)", "Bash(PYTHONIOENCODING=utf-8 python *)", "PowerShell(python *)", "Read", "Glob", "Grep", "Skill",
               "--disallowedTools", "Bash(pip *)", "Bash(python -m pip *)", "PowerShell(python -m pip *)",
               "WebFetch", "WebSearch", "Agent"]
    out = {"task": task, "condition": condition, "skills": [], "error": None}
    try:
        done = subprocess.run(command, cwd=folder, env=env, input=TASKS[task][1] + SAVE,
                              capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return out | {"error": "quá thời gian", "verdict": "LỖI CHẠY"}
    (folder.parent / f"{task}.jsonl").write_text(done.stdout, encoding="utf-8")
    result = {}
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            out["skills"] += [b["input"].get("skill") for b in event["message"]["content"]
                              if b.get("type") == "tool_use" and b["name"] == "Skill"]
        elif event.get("type") == "result":
            result = event
    if not result or result.get("is_error"):
        out["error"] = str(result.get("result") or result.get("subtype") or done.stderr[-300:])
    out["verdict"], out["files"] = grade(task, folder)
    if out["error"]:
        out["verdict"] = "LỖI CHẠY"
    return out | {"answer": result.get("result"), "turns": result.get("num_turns"),
                  "seconds": round(result.get("duration_ms", 0) / 1000), "cost_usd": result.get("total_cost_usd"),
                  "denied": len(result.get("permission_denials", []))}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    claude = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    base = Path(sys.argv[1]).resolve()
    tasks = sys.argv[2:] or list(TASKS)
    jobs = [(task, skill) for task in tasks for skill in (False, True)]
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda job: run(base, claude, *job), jobs))
    for r in results:
        print(f"{r['task']:14} {r['condition']:9} {r['verdict']:13} skill={r['skills']} lượt={r.get('turns')} "
              f"giây={r.get('seconds')} bị chặn={r.get('denied')} lỗi={r['error']}")
        print("   ", (r.get("answer") or "").replace("\n", "\n    "))
    (base / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
