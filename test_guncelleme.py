import hashlib
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

import guncelleme
import lolkoc
import uygulama

EXE = b"MZ kurulum"


class Sahte(BaseHTTPRequestHandler):
    cevap = {}
    basliklar = []

    def log_message(self, *_):
        pass

    def do_GET(self):
        Sahte.basliklar.append(dict(self.headers))
        kod, govde = self.cevap.get(self.path, (404, b""))
        self.send_response(kod)
        self.end_headers()
        self.wfile.write(govde)


class Guncelleme(unittest.TestCase):
    def setUp(self):
        g = tempfile.TemporaryDirectory()
        self.addCleanup(g.cleanup)
        self.kok = Path(g.name)
        s = HTTPServer(("127.0.0.1", 0), Sahte)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.adres = f"http://127.0.0.1:{s.server_port}"
        Sahte.cevap, Sahte.basliklar = {"/exe": (200, EXE)}, []
        for n, ad, d in ((lolkoc, "KOK", self.kok), (lolkoc, "ARACI", self.adres), (guncelleme, "SON", self.adres + "/son"),
                         (guncelleme, "SURUM", "1.9.0"), (guncelleme, "HAZIR", {})):
            y = mock.patch.object(n, ad, d)
            y.start()
            self.addCleanup(y.stop)

    def yayin(self, surum, ozet=hashlib.sha256(EXE).hexdigest()):
        Sahte.cevap["/son"] = (200, json.dumps({"tag_name": "v" + surum, "assets": [
            {"name": "k.exe", "digest": "sha256:" + ozet, "browser_download_url": self.adres + "/exe"}]}).encode())

    def test_yalnizca_yeni_surum_iner(self):
        for surum in ("1.9.0", "1.8.9"):
            self.yayin(surum)
            guncelleme.denetle()
            self.assertEqual(guncelleme.HAZIR, {})
        self.yayin("1.10.0")  # metin olarak küçük, sayı olarak büyük
        guncelleme.denetle()
        self.assertEqual(guncelleme.HAZIR["dosya"].read_bytes(), EXE)

    def test_bozuk_dosya_calistirilmaz(self):
        self.yayin("2.0.0", "0" * 64)
        with self.assertRaises(OSError):
            guncelleme.denetle()
        self.assertEqual((guncelleme.HAZIR, list((self.kok / "guncelleme").iterdir())), ({}, []))
        self.yayin("2.0.0")
        guncelleme.denetle()
        guncelleme.HAZIR["dosya"].write_bytes(b"degisti")
        with mock.patch("subprocess.Popen") as p, self.assertRaises(lolkoc.Hata):
            guncelleme.kur(True)
        p.assert_not_called()

    def test_kendiliginden_bir_kez_denenir(self):
        self.yayin("2.0.0")
        guncelleme.denetle()
        with mock.patch("subprocess.Popen") as p:
            self.assertEqual([guncelleme.kendiliginden(), guncelleme.kendiliginden()], [True, False])
        self.assertEqual(p.call_count, 1)
        self.assertIn("/AC=0", p.call_args[0][0])

    def test_acik_pencere_mac_sirasinda_kurmaz(self):
        self.yayin("2.0.0")
        guncelleme.denetle()
        with mock.patch("subprocess.Popen") as p, mock.patch.object(uygulama.istemci, "evre") as evre:
            for evre.return_value in ("ChampSelect", "InProgress"):
                self.assertFalse(uygulama.guncelle_ve_ac(True))
            p.assert_not_called()
            evre.return_value = "Lobby"
            self.assertTrue(uygulama.guncelle_ve_ac(True))
        self.assertIn("/AC=1", p.call_args[0][0])  # pencere yeniden bağlanabilsin

    def test_ortak_sunucu(self):
        Sahte.cevap.update({"/tr1/a": (200, b"[1]"), "/tr1/b": (401, '{"hata": "Kod yanlış"}'.encode()), "/tr1/c": (502, b"<html>")})
        self.assertEqual(lolkoc.istek("/a", "davet-kodu", "tr1"), [1])
        self.assertEqual(Sahte.basliklar[-1].get("X-Davet"), "davet-kodu")
        self.assertNotIn("X-riot-token", {k.capitalize() for k in Sahte.basliklar[-1]})
        for yol, metin in (("/b", "Kod yanlış"), ("/c", "ulaşılamadı")):
            with self.assertRaisesRegex(lolkoc.Hata, metin):
                lolkoc.istek(yol, "davet-kodu", "tr1")

    def test_herkese_acik_mi(self):
        for cevap, beklenen in (((200, b'{"acik": true}'), True), ((200, b'{"acik": false}'), False), ((401, b"{}"), False), ((200, b"[]"), False)):
            Sahte.cevap["/durum"] = cevap  # 401: bu özelliği bilmeyen eski sunucu
            self.assertIs(lolkoc.herkese_acik(), beklenen)


if __name__ == "__main__":
    unittest.main()
