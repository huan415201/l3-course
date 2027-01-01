"""In kết quả theo code, rồi theo người đọc (reading.json), với ba điều kiện của criteria.md. Không gọi API."""
import copy
import json

from compare import CASES, HERE, RESULTS, show


def read_by_hand(rows, reading):
    """Điểm sau khi đọc mù. Chỉ thư của A và B được đọc, nên bỏ C."""
    rows = copy.deepcopy(rows)
    for key, value in (("done", True), ("not_done", False)):
        for n, tasks in reading[key].items():
            for t in tasks:
                marks = rows[int(n)]["score"]["tasks"]
                assert marks[t - 1] is not value, (n, t)
                marks[t - 1] = value
    return [r for r in rows if r["arm"] != "C"]


if __name__ == "__main__":
    rows = json.loads(RESULTS.read_text(encoding="utf-8"))["rows"]
    print("=== Code chấm")
    show(CASES, rows)
    print("\n=== Người đọc chấm")
    show(CASES, read_by_hand(rows, json.loads((HERE / "reading.json").read_text(encoding="utf-8"))))
