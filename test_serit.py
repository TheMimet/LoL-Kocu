import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lolkoc
import serit


def oyuncu(cs, olum=0, rol="JUNGLE"):
    return {"riotId": "Ben#TR1", "position": rol, "scores": {"creepScore": cs, "deaths": olum}}


ODAK = """
import ctypes, os, threading, time
from ctypes import wintypes
import serit
u = ctypes.WinDLL('user32'); u.GetForegroundWindow.restype = wintypes.HWND
olay, bitti, n = [], [], wintypes.DWORD()
def izle():
    while not bitti:
        f = u.GetForegroundWindow(); u.GetWindowThreadProcessId(wintypes.HWND(f), ctypes.byref(n))
        if f and n.value == os.getpid(): olay.append('odak bizde')
        time.sleep(.0005)
i = threading.Thread(target=izle); i.start()
p = serit.Pencere()
p.goster((-3000, 0, 1920, 1080), 'hedef', 'satır'); serit.katman.mesajlar(); time.sleep(.3)
gorunur = u.IsWindowVisible(wintypes.HWND(p.serit.no))
p.serit.gizle(); p.goster((-3000, 0, 1920, 1080), None, 'satır'); serit.katman.mesajlar(); time.sleep(.2)
if u.GetActiveWindow(): olay.append('etkin')
bitti.append(1); i.join(); print(gorunur, u.IsWindowVisible(wintypes.HWND(p.serit.no)), olay[:3])
"""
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

    def test_yukleme_ekrani(self):
        lig = {"solo": {"ad": "Altın II", "lp": 45, "g": 60, "m": 40}, "esnek": None}
        k = {"ben": False, "takim": 100, "kimlik": "Ad#TR1", "sampiyon": "Ivern", "rolAd": "Orman", "lig": lig, "ustalik": {"seviye": 7, "puan": 120500}, "tanisik": {"ayni": [3, 5], "karsi": [0, 0]}}
        self.assertEqual(serit.kisi_metni(k), (("Ivern", "Orman"), "Ad, birlikte 3 G 2 M", "Altın II, 45 LP", "%60 galibiyet, 100 maç", "Ustalık 7", "120 bin puan"))
        gizli = {**k, "kimlik": "", "lig": None, "ustalik": None}
        self.assertEqual(serit.kisi_metni(gizli)[1:], ("Adını gizliyor", "", "", "", ""))
        yeni = {**k, "lig": {"solo": None, "esnek": lig["solo"]}, "ustalik": {"seviye": 0, "puan": 0}, "tanisik": {"ayni": [0, 0], "karsi": [1, 2]}}
        self.assertEqual(serit.kisi_metni(yeni)[1:], ("Ad, ona karşı 1 G 1 M", "Altın II, 45 LP", "%60 galibiyet, 100 maç (Esnek)", "İlk maçı", ""))
        self.assertEqual(serit.kisi_metni({**k, "lig": {"solo": None, "esnek": None}})[2:4], ("Derecesiz", ""))
        ben, rakip = {**k, "ben": True, "takim": 200}, {**k, "takim": 100}
        self.assertEqual([len(t) for t in serit.takimlar({"kisiler": [rakip, rakip, ben]})], [1, 2])
        self.assertIsNone(serit.takimlar({"kisiler": [ben, rakip, {**k, "takim": 300}]}))  # Arena

    def test_pencere_odaga_dokunmaz(self):
        # Ayrı süreçte: Windows yeni açılan programın ilk penceresine öne geçme hakkı verir, en zor durum budur
        c = subprocess.run([sys.executable, "-X", "utf8", "-c", ODAK], capture_output=True, text=True, encoding="utf-8", timeout=30, cwd=lolkoc.KOD)
        self.assertEqual((c.returncode, c.stdout.strip()), (0, "1 1 []"), c.stderr)

    def test_tam_ekran(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.object(serit.istemci, "kilit_dosyasi", return_value=Path(k) / "lockfile"):
            self.assertFalse(serit.tam_ekran())
            (Path(k) / "Config").mkdir()
            for mod, sonuc in ((0, True), (1, False), (2, False)):
                (Path(k) / "Config" / "game.cfg").write_text(f"[General]\nWindowMode={mod}\nHeight=1080\n", encoding="utf-8")
                self.assertEqual(serit.tam_ekran(), sonuc)


if __name__ == "__main__":
    unittest.main()
