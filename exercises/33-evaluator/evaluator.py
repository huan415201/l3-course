"""Evaluator của bài 33: model chỉ ra chỗ sai và chấm theo rubric.json, code tính điểm và quyết định đạt hay không.

Evaluator chỉ thấy email, kết quả của worker và lá thư, giống người học. Nó không thấy prompt hay phần suy nghĩ của bước viết thư.
Điểm "Đúng với kết quả" do code suy ra từ các chỗ sai mà model tìm được, nên điểm và lý do không thể nói khác nhau.
"""
import html
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "23-agent-state"))
from structured import ask_structured  # noqa: E402

RUBRIC = json.loads((HERE / "rubric.json").read_text(encoding="utf-8"))
CRITERIA = {c["id"]: c for c in RUBRIC["criteria"]}
MAX_TOKENS = 2000


class Problem(BaseModel):
    quote: str
    why: str
    kind: Literal["wrong", "overstated"]


class Mark(BaseModel):
    reason: str
    score: Literal[0, 1, 2]


class Review(BaseModel):
    problems: list[Problem]
    complete: Mark
    next_step: Mark
    readable: Mark


def prompt(version="v2"):
    """Mô tả các mức điểm lấy từ rubric.json, nên người học và evaluator luôn dùng cùng một rubric."""
    levels = "\n".join(f"- `{c['id']}` ({c['name']}): " + " ".join(f"{n} = {text}." for n, text in enumerate(c["levels"]))
                       for c in RUBRIC["criteria"] if c["id"] != "correct")
    rules = "\n".join(f"- Mức {r['score']}: {r['when']}." for r in RUBRIC["correct_rules"])
    return (HERE / f"evaluator.{version}.md").read_text(encoding="utf-8").replace("{levels}", levels).replace("{rules}", rules)


def total(scores):
    """Tổng có trọng số, thang 100."""
    return sum(CRITERIA[name]["weight"] * score / 2 for name, score in scores.items())


def passed(scores):
    return total(scores) >= RUBRIC["pass_total"] and all(scores[name] == 2 for name in RUBRIC["must_be_full"])


def clean(text):
    return " ".join(text.split()).lower()


def judge(review, letter):
    """Đổi câu trả lời của model thành kết quả. Trả về dict có ok=False nếu không tin được, và khi đó thư không được đạt."""
    if review is None:
        return {"ok": False, "why": "evaluator không trả lời đúng cấu trúc", "scores": None, "total": None, "passed": False, "reasons": []}
    made_up = [p.quote for p in review.problems if not clean(p.quote) or clean(p.quote) not in clean(letter)]
    if made_up:
        return {"ok": False, "why": "evaluator trích câu không có trong thư", "scores": None, "total": None, "passed": False, "reasons": made_up}
    kinds = {p.kind for p in review.problems}
    scores = {"correct": 0 if "wrong" in kinds else 1 if kinds else 2, **{name: getattr(review, name).score for name in ("complete", "next_step", "readable")}}
    reasons = [{"criterion": "correct", "kind": p.kind, "quote": p.quote, "reason": p.why} for p in review.problems]
    reasons += [{"criterion": name, "reason": getattr(review, name).reason} for name in ("complete", "next_step", "readable")]
    return {"ok": True, "why": "", "scores": scores, "total": total(scores), "passed": passed(scores), "reasons": reasons}


def evaluate(model, email, results, letter, timeout=30, version="v2"):
    """Chấm một lá thư. results là các câu đã viết bằng describe() trong build_letters.py. Trả về (kết quả, usage)."""
    def tag(name, text):
        return f"<{name}>\n{html.escape(text, quote=False)}\n</{name}>"
    user = "\n".join([tag("email", email), tag("results", "\n".join(f"- {r}" for r in results)), tag("letter", letter)])
    review, raw = ask_structured(model, Review, [("system", prompt(version)), ("human", user)], timeout, MAX_TOKENS)
    return judge(review, letter), raw.usage_metadata or {}
