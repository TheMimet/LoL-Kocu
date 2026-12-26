"""Tekrar açma: oyun ayarı, istemci ve Replay API taklitleriyle"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import istemci
import lolkoc
import tekrar
from lolkoc import Hata

CFG = b"\r\n\r\n[General]\r\nWindowMode=2\r\nEnableReplayApi=0\r\nx=\xe7\r\n[HUD]\r\ny=1"


class Tekrar(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.kok = Path(k.name)
        (self.kok / "Config").mkdir()
        self.cfg = self.kok / "Config" / "game.cfg"
        self.cfg.write_bytes(CFG)
        self.evre, self.durumlar, self.giden, self.zaman = "None", ["download", "downloading", "watch"], [], None
        tekrar.ACIK[0] = None
        yama = [(lolkoc, "KOK", self.kok), (istemci, "kilit_dosyasi", lambda: self.kok / "lockfile"), (istemci, "evre", lambda: self.evre),
                (istemci, "_istek", self.istek), (tekrar, "_oyun", self.oyun), (tekrar.time, "sleep", lambda s: None),
                (tekrar.threading, "Thread", lambda target, args, daemon: mock.Mock(start=lambda: target(*args)))]
        for yer, ad, deger in yama:
            y = mock.patch.object(yer, ad, deger)
            y.start()
            self.addCleanup(y.stop)

    def istek(self, yontem, yol, govde=None):
        if yontem == "POST":
            self.giden.append(yol.rsplit("/", 1)[1])
            if yol.endswith("/watch"):
                self.evre, self.zaman = "WatchInProgress", 1
        elif "/metadata/" in yol:
            return {"state": self.durumlar.pop(0) if len(self.durumlar) > 1 else self.durumlar[0]}
        else:
            return {"gameVersion": "16.25", "gameType": "MATCHED_GAME", "queueId": 420, "gameCreation": 1, "gameDuration": 2}

    def oyun(self, govde=None):
        if self.zaman is None:
            return None
        if govde:
            self.zaman = govde["time"]
        return {"time": self.zaman, "length": 1800, "paused": False, "seeking": False}

    def test_izinsiz_hicbir_sey_yapmaz(self):
        self.assertEqual(tekrar.ac("EUW1_5", 600), {"izin": True})
        self.assertEqual((self.cfg.read_bytes(), self.giden), (CFG, []))

    def test_ayar_yalniz_kendi_satirini_degistirir(self):
        tekrar.ayar_ac()
        self.assertEqual(self.cfg.read_bytes(), CFG.replace(b"Api=0", b"Api=1"))
        self.assertTrue(tekrar.ayar_acik())
        self.cfg.write_bytes(CFG.replace(b"EnableReplayApi=0\r\n", b""))
        tekrar.ayar_ac()
        self.assertEqual(self.cfg.read_bytes(), CFG.replace(b"EnableReplayApi=0\r\n", b"").replace(b"[General]\r\n", b"[General]\r\nEnableReplayApi=1\r\n"))
        self.cfg.write_bytes(b"bos")
        with self.assertRaises(Hata):
            tekrar.ayar_ac()
        self.assertEqual(self.cfg.read_bytes(), b"bos")

    def test_indirir_acar_ve_sarar(self):
        self.assertEqual(tekrar.ac("EUW1_5", 600, izin=True), {})
        self.assertEqual((self.giden, self.zaman), (["create", "download", "watch"], 580))
        self.assertEqual((tekrar.DURUM["hata"], tekrar.DURUM["suruyor"], tekrar.DURUM["adim"]), ("", False, "Tekrar 9:40 anından oynuyor."))
        tekrar.ac("EUW1_5", 10)  # aynı maçın başka anı: yeniden açılmaz, yalnız sarılır
        self.assertEqual((self.giden[3:], self.zaman), ([], 0))
        with self.assertRaisesRegex(Hata, "Açık bir tekrar var"):
            tekrar.ac("EUW1_6", 10)

    def test_izin_bir_kez_sorulur(self):
        tekrar.ac("EUW1_5", 600, izin=True)
        self.cfg.write_bytes(CFG)  # oyun güncellendi, satır sıfırlandı
        self.evre, self.zaman = "None", None
        self.assertEqual(tekrar.ac("EUW1_5", 600), {})
        self.assertTrue(tekrar.ayar_acik())

    def test_acilamayan_durumlar(self):
        for evre, metin in (("", "istemcisi açık değil"), ("ChampSelect", "seçiminde"), ("InProgress", "maçtayken"), ("WatchInProgress", "Açık bir tekrar")):
            self.evre = evre
            with self.assertRaisesRegex(Hata, metin):
                tekrar.ac("EUW1_5", 600, izin=True)
        self.assertEqual(self.cfg.read_bytes(), CFG)
        for durum, metin in (("incompatible", "eski yamada"), ("lost", "artık yok")):
            self.evre, self.durumlar = "None", [durum]
            tekrar.ac("EUW1_5", 600, izin=True)
            self.assertIn(metin, tekrar.DURUM["hata"])
            self.assertFalse(tekrar.KILIT.locked())
        self.assertNotIn("watch", self.giden)


if __name__ == "__main__":
    unittest.main()
