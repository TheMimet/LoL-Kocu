import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lolkoc
import serit


def oyuncu(cs, olum=0, rol="JUNGLE"):
    return {"riotId": "Ben#TR1", "position": rol, "scores": {"creepScore": cs, "deaths": olum}}


HAZIR = {"hedef": "Ejder ve Baron'dan önce ölme", "cs": 6.54, "olum": 4.1}


class SeritTesti(unittest.TestCase):
    def test_her_hatanin_hedefi_var(self):
        self.assertEqual(set(serit.HEDEF), set(lolkoc.COZUM))

    def test_cs_hizi_sayacin_degistigi_andan_olculur(self):
        h = serit.CsHizi()
        self.assertIsNone(h.hesapla(10, 120))
        self.assertAlmostEqual(h.hesapla(50, 600), 5)       # 10. dakikada tam 50 oldu
        self.assertAlmostEqual(h.hesapla(50, 660), 5)       # 11. dakika: 50-59 arası, hâlâ 5 olabilir
        self.assertAlmostEqual(h.hesapla(50, 1200), 2.95)   # uzun süre artmadı: en çok 59
        self.assertAlmostEqual(serit.CsHizi().hesapla(100, 1200), 5.225)  # maçın ortasında açıldı

    def test_satirlar(self):
        self.assertEqual(serit.satirlar(oyuncu(0), 60, HAZIR, serit.CsHizi()), ("Ejder ve Baron'dan önce ölme", "Ölüm 0 (kazandığın maçlarda 4,1)"))
        self.assertEqual(serit.satirlar(oyuncu(120, 2), 1200, HAZIR, serit.CsHizi())[1], "CS/dk 6,2 (ortalaman 6,5)   Ölüm 2 (kazandığın maçlarda 4,1)")
        bos = {"hedef": None, "cs": None, "olum": None}
        self.assertEqual(serit.satirlar(oyuncu(30, 1, "UTILITY"), 1200, bos, serit.CsHizi()), (None, "Ölüm 1"))

    def test_benim(self):
        baska = {**oyuncu(0), "riotId": "Baska#TR1"}
        self.assertEqual(serit.benim({"allPlayers": [baska, oyuncu(5)], "activePlayer": {"riotId": "Ben#TR1"}})["scores"]["creepScore"], 5)
        self.assertIsNone(serit.benim({"allPlayers": [baska], "activePlayer": {"riotId": "Ben#TR1"}}))

    def test_hazirlik_az_macta_ortalama_yazmaz(self):
        mac = lambda d, kazandi: {"ben": {"rol": "JUNGLE", "d": d, "kazandi": kazandi}, "cs": 6}
        with mock.patch.object(serit.uygulama, "hedef", return_value={"kod": "bedel"}):
            self.assertEqual(serit.hazirlik([mac(4, True)] * 5 + [mac(9, False)] * 5, "JUNGLE"), {"hedef": "Ejder ve Baron'dan önce ölme", "cs": 6, "olum": 4})
            self.assertEqual(serit.hazirlik([mac(4, True)] * 3, "JUNGLE")["olum"], None)
        with mock.patch.object(serit.uygulama, "hedef", return_value=None):
            self.assertIsNone(serit.hazirlik([], "TOP")["hedef"])

    def test_tam_ekran(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.object(serit.istemci, "kilit_dosyasi", return_value=Path(k) / "lockfile"):
            self.assertFalse(serit.tam_ekran())
            (Path(k) / "Config").mkdir()
            for mod, sonuc in ((0, True), (1, False), (2, False)):
                (Path(k) / "Config" / "game.cfg").write_text(f"[General]\nWindowMode={mod}\nHeight=1080\n", encoding="utf-8")
                self.assertEqual(serit.tam_ekran(), sonuc)


if __name__ == "__main__":
    unittest.main()
