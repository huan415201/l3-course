"""So evaluator với điểm của người học. Có tốn tiền API.

Cách chạy:
  py -B -X utf8 calibrate.py dev v1    chấm 16 lá dev bằng hai model, mỗi lá 3 lần, để chỉnh prompt và chọn model
  py -B -X utf8 calibrate.py test v1 claude-sonnet-5-6    đo MỘT LẦN trên 24 lá test. Đã có kết quả thì không chạy lại
  py -B -X utf8 calibrate.py seen v2 claude-sonnet-5-6    thử prompt mới trên cả 40 lá đã xem, không phải phép đo
  py -B -X utf8 calibrate.py round-2 v2 claude-sonnet-5-6    đo MỘT LẦN trên 24 lá thư mới
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import anthropic
from langchain_anthropic import ChatAnthropic

from evaluator import CRITERIA, HERE, evaluate, passed

PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2, 10)}  # USD cho một triệu token vào và ra
TARGETS = json.loads((HERE / "targets.json").read_text(encoding="utf-8"))


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def human_scores(group=""):
    """Điểm chuẩn: "Đúng với kết quả" lấy từ lần chấm thứ hai, ba tiêu chí còn lại lấy từ lần đầu. Bộ round-2 chỉ chấm một lần."""
    if group == "round-2":
        return {name: rating["scores"] for name, rating in load("round-2/human-ratings.json").items()}
    first, second = load("human-ratings.json"), load("human-ratings.second.json")
    return {name: {**first[name]["scores"], "correct": second[name]["scores"]["correct"]} for name in first}


def letters(group):
    if group in ("seen", "round-2"):
        return load("letters.json" if group == "seen" else "round-2/letters.json")
    wanted = {x["id"] for x in load("letters-key.json")["letters"] if x["group"] == group}
    return [x for x in load("letters.json") if x["id"] in wanted]


def compare(rows, human):
    """rows: [{"id", "scores" hoặc None, "passed"}], mỗi lá một dòng. Lá không chấm được thì tính là khác điểm."""
    same = {name: sum(bool(r["scores"]) and r["scores"][name] == human[r["id"]][name] for r in rows) for name in CRITERIA}
    return {"letters": len(rows), "same_verdict": sum(r["passed"] == passed(human[r["id"]]) for r in rows), "same_score": same,
            "passed_but_wrong": [r["id"] for r in rows if r["passed"] and human[r["id"]]["correct"] == TARGETS["never_pass_when_human_correct_is"]],
            "passed_but_human_failed": [r["id"] for r in rows if r["passed"] and not passed(human[r["id"]])],
            "failed_but_human_passed": [r["id"] for r in rows if not r["passed"] and passed(human[r["id"]])]}


def meets_targets(result):
    return (not result["passed_but_wrong"] and result["same_verdict"] >= TARGETS["same_verdict_at_least"]
            and result["same_score"]["correct"] >= TARGETS["same_correct_score_at_least"])


def run_one(job):
    name, version, turn, item = job
    model = ChatAnthropic(model=name, api_key=os.environ["L3_COURSE_API_KEY"], max_retries=3)
    started = time.perf_counter()
    result, usage = evaluate(model, item["email"], item["results"], item["letter"], version=version)
    price_in, price_out = PRICES[name]
    usd = (usage.get("input_tokens", 0) * price_in + usage.get("output_tokens", 0) * price_out) / 1e6
    return {"model": name, "turn": turn, "id": item["id"], **result, "usd": round(usd, 6), "seconds": round(time.perf_counter() - started, 2)}


def show(rows, human):
    for r in rows:
        h = human[r["id"]]
        if not r["ok"] or r["scores"] != h:
            print(f"  {r['id']} lần {r['turn']}: người học {list(h.values())} {'đạt' if passed(h) else 'trượt'} | evaluator "
                  f"{list(r['scores'].values()) if r['ok'] else r['why']} {'đạt' if r['passed'] else 'trượt'}")
            for x in r["reasons"]:
                if not isinstance(x, dict) or x["criterion"] == "correct" or r["scores"][x["criterion"]] != h[x["criterion"]]:
                    print("     ", x if not isinstance(x, dict) else f"{x['criterion']} {x.get('kind', '')} {x.get('quote', '')!r}: {x['reason']}")


def main(group, version, *names):
    path, once = HERE / f"calibration-{group}.{version}.json", group in ("test", "round-2")
    if once and list(HERE.glob(f"calibration-{group}.*.json")):
        sys.exit("Nhóm này chỉ được đo một lần, và đã đo rồi.")
    names, turns = names or tuple(PRICES), 3 if group == "dev" else 1
    if once and len(names) != 1:
        sys.exit("Mỗi phép đo chỉ dùng một model, chọn từ trước.")
    human = human_scores(group)
    with ThreadPoolExecutor(9) as pool:
        jobs = [pool.submit(run_one, (name, version, turn, item)) for name in names for turn in range(1, turns + 1) for item in letters(group)]
        try:
            rows = [job.result() for job in jobs]
        except anthropic.APIError as error:  # API hỏng không phải là evaluator chấm sai, nên không ghi kết quả và không mất lượt đo
            pool.shutdown(cancel_futures=True)
            sys.exit(f"Dừng, chưa ghi kết quả nào, vì API lỗi: {error}")
    summary = []
    for name in names:
        for turn in range(1, turns + 1):
            part = [r for r in rows if r["model"] == name and r["turn"] == turn]
            result = {"model": name, "turn": turn, **compare(part, human), "usd": round(sum(r["usd"] for r in part), 6),
                      "seconds_mean": round(sum(r["seconds"] for r in part) / len(part), 2), "seconds_max": max(r["seconds"] for r in part)}
            if once:
                result["meets_targets"] = meets_targets(result)
            summary.append(result)
            print(json.dumps(result, ensure_ascii=False))
    path.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name in names:
        print("\n=====", name)
        show([r for r in rows if r["model"] == name and (r["turn"] == 1)], human)


if __name__ == "__main__":
    main(*sys.argv[1:])
