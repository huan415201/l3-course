"""Tìm tên game theo thứ tự: chính xác, một phần tên, gần đúng (fuzzy), không tìm thấy. File này không gọi model."""
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "18-tool-schemas"))
from tools import find, no_accents, normalize  # noqa: E402


def similarity(text, name):
    """Độ giống từ 0 tới 1. So với cả tên và với từng cụm có cùng số từ, vì khách hay viết tắt "Zelda" và vẫn gõ sai."""
    text, words = no_accents(normalize(text)), no_accents(normalize(name)).split()
    size = len(text.split())
    parts = {" ".join(words), *(" ".join(words[i:i + size]) for i in range(len(words) - size + 1))}
    return max(SequenceMatcher(None, text, part, autojunk=False).ratio() for part in parts)


def find_game(text, products, min_similarity):
    """Trả về (cách khớp, danh sách game). Cách khớp là exact, partial, guess hoặc not_found."""
    found = find(text, products)
    if found:
        whole = len(found) == 1 and (text.strip().upper() == found[0]["id"] or normalize(text) == normalize(found[0]["name"]))
        return ("exact" if whole else "partial"), found
    if not normalize(text):
        return "not_found", []
    scored = sorted(((similarity(text, p["name"]), p) for p in products), key=lambda pair: -pair[0])
    best = scored[0][0] if scored else 0
    if best < min_similarity:
        return "not_found", []
    return "guess", [p for score, p in scored if score == best]  # nhiều game giống bằng nhau thì đưa hết cho khách chọn
