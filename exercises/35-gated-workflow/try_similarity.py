"""In độ giống của vài tên khách có thể viết, để người học chọn ngưỡng. Không gọi API. Chạy: py -B -X utf8 try_similarity.py"""
import sys

from find_game import similarity
from tools import load_store

COLORS = {"green": 92, "yellow": 93}

TYPOS = ["Hadess", "Hade", "Haeds", "Stardew Valey", "Stadew Valley", "Star dew Valley", "Zelad", "Zenda", "Eldn Ring", "Elden Rin",
         "Dom Eternal", "Doom Etenal", "Mairo Kart 8", "Super Maro Odyssey"]
OTHERS = ["Sky Garden", "Hollow Knight", "Final Fantasy", "Dark Souls", "Minecraft", "Mario Golf", "Mario Tennis", "Super Metroid",
          "Lords of the Fallen", "Golden Ring", "Star Wars", "Harvest Moon", "Shades", "Room"]


def main():
    products = load_store()["products"]
    for title, names, color in (("KHÁCH GÕ SAI TÊN GAME CÓ BÁN", TYPOS, "green"), ("GAME CỬA HÀNG KHÔNG CÓ", OTHERS, "yellow")):
        print("\n" + title)
        rows = [(*max((similarity(n, p["name"]), p["name"]) for p in products), n) for n in names]
        for score, best, name in sorted(rows, reverse=True):
            print(f"\033[{COLORS[color]}m  {score:.2f}  {name}  ->  {best}\033[0m" if sys.stdout.isatty() else f"  {score:.2f}  {name}  ->  {best}")


if __name__ == "__main__":
    main()
