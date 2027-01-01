"""Chọn những việc cần đọc mù theo criteria.md, từ results.json. Ghi ra reading.md, không ghi cách nào viết thư. Không gọi API."""
import json
import random

from score import HERE

CASES = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]}
ROWS = json.loads((HERE / "results.json").read_text(encoding="utf-8"))["rows"]


def chosen():
    """{số thứ tự thư trong results.json: [(số thứ tự việc, code chấm)]}. Chỉ thư của A và B."""
    marks = [(n, t, ok) for n, r in enumerate(ROWS) if r["arm"] in "AB" and r["letter"] for t, ok in enumerate(r["score"]["tasks"])]
    picked = [m for m in marks if not m[2]] + random.Random(34).sample([m for m in marks if m[2]], 30)
    letters = {n: [] for n, r in enumerate(ROWS) if r["arm"] in "AB" and r["score"]["money"]}
    for n, t, ok in picked:
        letters.setdefault(n, []).append((t, ok))
    return letters


if __name__ == "__main__":
    letters = chosen()
    order = sorted(letters)
    random.Random(7).shuffle(order)
    lines = ["# Thư để đọc mù", "", "Không ghi cách nào viết. Số là vị trí trong `results.json`."]
    for n in sorted(order, key=lambda n: ROWS[n]["case"]):  # gom theo email, trong mỗi email vẫn xáo trộn
        row = ROWS[n]
        tasks = CASES[row["case"]]["tasks"]
        lines += ["", f"## {n} ({row['case']})", "", " ".join(row["letter"].split()), ""]
        lines += [f"- việc {t + 1}, code chấm {'đúng' if ok else 'CHƯA'}: {json.dumps(tasks[t], ensure_ascii=False)}" for t, ok in sorted(letters[n])]
        lines += [f"- code báo sai về tiền: {row['score']['money']}"] if row["score"]["money"] else []
    (HERE / "reading.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(len(letters), "lá thư")
