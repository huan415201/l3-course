"""Interface chung giữa agent chính và các agent con. File này không gọi model.

Agent con chỉ trả về số thứ tự, status và chỗ lấy thông tin. Code tự chép nội dung từ evidence log,
nên câu chữ do agent con viết không đi vào context của agent chính.
"""
import re
import sys
from pathlib import Path
from typing import Literal, NamedTuple

from pydantic import BaseModel, ConfigDict

sys.path.append(str(Path(__file__).resolve().parent.parent / "18-tool-schemas"))
from tools import find, normalize  # noqa: E402

MAX_LINES = 12  # một mục trong tài liệu sửa lỗi dài khoảng 8 dòng
READS_DOCUMENT = ("read_guide",)  # tool trả về cả tài liệu, nên phải chỉ rõ dòng
# Agent chính cần biết gì -> tool phải làm bằng chứng cho điều đó
TOOL_FOR = {"order": "get_order", "stock": "check_stock", "sale": "check_sale", "fix": "read_guide"}
ORDER = re.compile(r"ORD-[0-9]{5}")  # agent chính phải giao mã đủ dạng, code của agent đơn hàng lo việc thêm phần chữ
NOTHING_FOUND = ("Không tìm thấy đơn", "Không có sản phẩm nào khớp")  # tool đã trả lời: không có


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Strict):
    """Chỗ lấy thông tin. first_line và last_line chỉ dùng khi nguồn là tài liệu."""
    call_id: str
    first_line: int | None
    last_line: int | None


class Item(Strict):
    """Câu trả lời cho một mục trong brief. Mỗi mục là một câu hỏi về một thứ."""
    item: int
    status: Literal["found", "not_found", "failed"]
    evidence: list[Source]


class Report(Strict):
    items: list[Item]


class Ask(NamedTuple):
    """Một mục agent chính giao. subject: mã đơn, hoặc tên hay mã game chép như khách viết. need: một khóa của TOOL_FOR."""
    subject: str
    need: str


class EvidenceLog:
    """Mọi lời gọi tool của agent con trong một email. Chỉ code được ghi. Có dữ liệu khách nên giữ kín như checkpoint."""

    def __init__(self):
        self.calls = []

    def add(self, agent, tool, input, content, is_error):
        """Ghi một lời gọi và trả về mã của nó. Mã này được đưa cho agent con kèm kết quả tool."""
        nothing = is_error and content.startswith(NOTHING_FOUND)
        outcome = "nothing" if nothing else "error" if is_error else "answered"
        call = {"call_id": f"E{len(self.calls) + 1}", "agent": agent, "tool": tool, "input": input, "outcome": outcome, "content": content}
        self.calls.append(call)
        return call["call_id"]

    def get(self, call_id, agent):
        """Chỉ nhận lời gọi của chính agent đó."""
        return next((c for c in self.calls if c["call_id"] == call_id and c["agent"] == agent), None)


def accept(report, asked, agent, log, products):
    """Đối chiếu báo cáo với evidence log. Trả về đúng một kết quả cho mỗi mục trong asked, theo thứ tự.

    asked: {số thứ tự: Ask}. products: danh sách sản phẩm của cửa hàng.

    Mục nào thiếu, trùng hoặc không có bằng chứng phù hợp thì thành failed, kèm problem để biết vì sao.
    """
    results = []
    for number, ask in asked.items():
        answers = [i for i in report.items if i.item == number]
        if len(answers) != 1:
            results.append(failed(number, "agent con không trả lời mục này" if not answers else "agent con trả lời mục này nhiều lần"))
        else:
            results.append(check(answers[0], ask, agent, log, products))
    return results


def cited(results, log):
    """Các lời gọi tool đứng sau những kết quả được nhận. Đưa vào artifact để completion gate và bước tra lại đọc.

    Lời gọi không được dùng thì không tính, vì agent chính chưa nhận được thông tin đó.
    """
    ids = {s["call_id"] for r in results for s in r["sources"]}
    return [c for c in log.calls if c["call_id"] in ids]


def failed(number, problem):
    return {"item": number, "status": "failed", "sources": [], "problem": problem}


def same_subject(subject, call, products):
    """Lời gọi tool có đúng là về thứ được hỏi không. So bằng mã sản phẩm, vì tên có thể được viết nhiều kiểu."""
    input = call["input"]
    if "order_number" in input:
        return bool(ORDER.fullmatch(subject)) and subject == input["order_number"]
    used = input.get("product") or input.get("game") or ""
    if not isinstance(used, str):  # model gửi sai kiểu
        return False
    wanted, seen = ({p["id"] for p in find(text, products)} for text in (subject, used))
    if call["tool"] in READS_DOCUMENT and seen:  # tên khách viết có thể khớp nhiều game, còn tài liệu chỉ của một game
        return seen <= wanted
    return seen == wanted if seen or wanted else bool(normalize(used)) and normalize(used) == normalize(subject)


def check(answer, ask, agent, log, products):
    if answer.status == "failed":
        return failed(answer.item, "agent con báo chưa tra được")
    if not answer.evidence:
        return failed(answer.item, "không có bằng chứng")
    sources = []
    for source in answer.evidence:
        call = log.get(source.call_id, agent)
        if call is None:
            return failed(answer.item, "bằng chứng không có trong evidence log")
        if call["tool"] != TOOL_FOR[ask.need]:
            return failed(answer.item, f"cần {ask.need} nhưng bằng chứng lấy từ {call['tool']}")
        if not same_subject(ask.subject, call, products):
            return failed(answer.item, "bằng chứng không nói về thứ được hỏi")
        document = call["tool"] in READS_DOCUMENT
        # Tài liệu mở được mà không có mục phù hợp thì cũng là not_found. Tool khác thì chính tool phải báo không có.
        wanted = "answered" if answer.status == "found" or document else "nothing"
        if call["outcome"] != wanted:
            return failed(answer.item, f"báo {answer.status} nhưng kết quả tool là {call['outcome']}")
        copied = {k: call[k] for k in ("call_id", "tool", "input")}
        if answer.status == "found":
            content = cut(call["content"], source) if document else call["content"]
            if content is None:
                return failed(answer.item, "chỉ sai chỗ trong tài liệu")
            copied["content"] = content
            if document:
                copied["lines"] = f"{source.first_line}-{source.last_line}"
        sources.append(copied)
    return {"item": answer.item, "status": answer.status, "sources": sources, "problem": None}


def cut(text, source):
    """Chép đúng những dòng được chỉ. Chỗ không có thật, trống, quá dài hoặc lấn sang mục sau thì trả về None."""
    first, last, lines = source.first_line, source.last_line, text.splitlines()
    if first is None or last is None or not 1 <= first <= last <= len(lines) or last - first >= MAX_LINES:
        return None
    if any(line.startswith("#") for line in lines[first:last]):  # tiêu đề chỉ được nằm ở dòng đầu
        return None
    return "\n".join(lines[first - 1:last]) if "".join(lines[first - 1:last]).strip() else None
