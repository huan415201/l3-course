"""Test phần tìm tên game. Không gọi API. Chạy: py -B -X utf8 test_find_game.py"""
import unittest

from find_game import find_game
from tools import load_store

PRODUCTS = load_store()["products"]


class FindGame(unittest.TestCase):
    def check(self, text, match, names):
        how, found = find_game(text, PRODUCTS, 0.8)
        self.assertEqual((how, [p["name"] for p in found]), (match, names))

    def test_dung_ten_hoac_dung_ma(self):
        self.check("hades", "exact", ["Hades"])
        self.check("game-101", "exact", ["Hades"])

    def test_mot_phan_ten_thi_tra_ve_tat_ca(self):
        self.check("Zelda", "partial", ["Zelda: Breath of the Wild", "Zelda: Tears of the Kingdom"])

    def test_go_sai_thi_la_guess(self):
        self.check("Hadess", "guess", ["Hades"])
        self.check("Stardew Valey", "guess", ["Stardew Valley"])

    def test_go_sai_mot_phan_ten_thi_dua_moi_game_giong_bang_nhau(self):
        self.check("Zelad", "guess", ["Zelda: Breath of the Wild", "Zelda: Tears of the Kingdom"])

    def test_khong_co_game_nao_giong(self):
        self.check("Sky Garden", "not_found", [])
        self.check("???", "not_found", [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
