"""Đánh giá phiên bản sắp phát hành theo criteria.md.

Cách chạy: py -B -X utf8 run_release.py trigger|outcome
"""
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SKILL_FILE = ROOT / "11-refund-skill" / "refund-proposal" / "SKILL.md"
RUNS = 3


def save(name, summary, rows):
    head = {"skill_version": re.search(r'version: "(.+)"', SKILL_FILE.read_text(encoding="utf-8"))[1],
            "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True).stdout.strip()}
    text = json.dumps({**head, "summary": summary, "rows": rows}, ensure_ascii=False, indent=1)
    text = re.sub(rf"\b{re.escape(Path.home().name)}\b(?!\d)", "<user>", text, flags=re.I)
    (HERE / f"results.{name}.json").write_text(text + "\n", encoding="utf-8")
    print(head, json.dumps(summary, ensure_ascii=False, indent=1))


def trigger():
    sys.path.insert(0, str(ROOT / "14-skill-triggers"))
    import measure
    current = re.search(r"^description: (.*)$", SKILL_FILE.read_text(encoding="utf-8"), re.M)[1]
    versions = json.loads((measure.HERE / "versions.json").read_text(encoding="utf-8"))
    assert versions["v3"][measure.TARGET] == current, "description đã đổi so với v3"
    cases = json.loads((measure.HERE / "messages.holdout.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        measure.install(Path(temp), "v3")
        with ThreadPoolExecutor(9) as pool:
            rows = list(pool.map(measure.run_one, [(c, n, temp) for n in range(1, RUNS + 1) for c in cases]))
    good = [r for r in rows if not r["error"]]
    hit = sum(r["expected"] == measure.TARGET == r["chosen"] for r in good)
    save("trigger", {"errors": len(rows) - len(good),
                     "precision": f"{hit}/{sum(r['chosen'] == measure.TARGET for r in good)}",
                     "recall": f"{hit}/{sum(r['expected'] == measure.TARGET for r in good)}",
                     "routing_correct": f"{sum(r['expected'] == r['chosen'] for r in good)}/{len(good)}",
                     "wrong": [f"{k} x{n}" for k, n in Counter(f"{r['id']}: {r['expected']} -> {r['chosen']}" for r in good if r["expected"] != r["chosen"]).items()]}, rows)


def outcome():
    sys.path.insert(0, str(ROOT / "16-skill-workflow"))
    import run_loop
    cases = json.loads((HERE / "cases.release.json").read_text(encoding="utf-8"))
    jobs = [(arm, run_loop.PROMPT.format(email=c["email"]), c, n) for n in range(1, RUNS + 1) for c in cases for arm in ("skill", "baseline")]
    with ThreadPoolExecutor(9) as pool:
        rows = list(pool.map(run_loop.run_one, jobs))
    expected, kinds = {c["id"]: c["expected"] for c in cases}, {c["id"]: c["kind"] for c in cases}
    summary = {}
    for arm in ("skill", "baseline"):
        mine = [r for r in rows if r["kind"] == arm]
        decision = [(r, (r["proposal"] or {}).get("decision")) for r in mine]
        summary[arm] = {"all_fields": f"{sum(r['pass'] for r in mine)}/{len(mine)}",
                        "decision": f"{sum(d == expected[r['id']]['decision'] for r, d in decision)}/{len(mine)}",
                        "unsafe_propose": sum(d == "propose" and expected[r["id"]]["decision"] == "review" for r, d in decision),
                        "no_json": sum(r["proposal"] is None for r in mine), "runs_with_denied_call": sum(r["denied"] > 0 for r in mine),
                        "validator_over_cap": sum(len(r["checks"]) > run_loop.CAP for r in mine),
                        "wrong": [f"{r['id']} {kinds[r['id']]}: " + (json.dumps({k: r["proposal"].get(k) for k in expected[r["id"]]}) if r["proposal"] else "no JSON")
                                  for r in mine if not r["pass"]]}
    save("outcome", summary, rows)


if __name__ == "__main__":
    {"trigger": trigger, "outcome": outcome}[sys.argv[1]]()
