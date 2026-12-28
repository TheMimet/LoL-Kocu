import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import lolkoc
import oneri
import uygulama


class SunucuTesti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name)
        (self.kok / ".env").write_text("RIOT_ID=o0#T1\nRIOT_API_KEY=eski\n", encoding="utf-8")
        for ad, deger in (("KOK", self.kok), ("VERI", self.kok / "veri")):
            y = mock.patch.object(lolkoc, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        run = {"Precision": {"ad": "İsabet", "sira": [{}]}}
        veri = {"yama": "1", "run": run, "id": {"Precision": 8000}, "ikon": {}, "esya": {}, "fiyat": {}, "buyu": {}, "no": {"98": "Shen", "54": "Malphite", "106": "Volibear"}, "sampiyon": {a: [a, ["Tank"]] for h in oneri.HAVUZ.values() for a in h}}
        (self.kok / "oyun_verisi.json").write_text(json.dumps(veri), encoding="utf-8")
        self.s = uygulama.Sunucu(("127.0.0.1", 0), uygulama.Istek)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def iste(self, yontem, yol, govde=None, **baslik):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=5)
        c.request(yontem, yol, govde, baslik)
        y = c.getresponse()
        veri = json.loads(y.read())
        c.close()
        return y.status, veri

    def test_bos_veriyle_acilir(self):
        kod, v = self.iste("GET", "/api/durum")
        self.assertEqual((kod, v["maclar"], v["oyuncu"]), (200, [], "o0#T1"))

    def test_yabanci_istekler_reddedilir(self):
        self.assertEqual(self.iste("GET", "/api/durum", Host="kotu.example")[0], 403)
        self.assertEqual(self.iste("POST", "/api/anahtar", "{}")[0], 403)

    def test_gecersiz_run_istemciye_gitmez(self):
        with mock.patch.object(uygulama.istemci, "aktar") as aktar:
            for sayfa in ([8000, 8000, [1] * 9], [8000, 8000, [8000]]):
                kod, v = self.iste("POST", "/api/run", json.dumps({"sayfa": sayfa}), **{"X-Lolkoc": "1"})
                self.assertEqual((kod, v["anahtar"]), (400, False))
            aktar.assert_not_called()

    def test_program_acik_sayfaya_gore_yasar(self):
        with mock.patch.object(uygulama, "BOSTA", 0.3), mock.patch.object(uygulama, "NABIZ", 0.05):
            c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=5)
            c.request("GET", "/api/acik")
            y = c.getresponse()
            self.assertIn(b"retry", y.readline())
            self.assertIn(uygulama.guncelleme.SURUM.encode(), y.readline())
            time.sleep(0.6)
            self.assertFalse(uygulama.bosta())  # sayfa bağlıyken istek gelmese de kapanmaz
            y.close()
            c.close()
            son = time.monotonic() + 4
            while not uygulama.bosta() and time.monotonic() < son:
                time.sleep(0.05)
            self.assertTrue(uygulama.bosta())

    def test_istemcide_sec_her_sampiyonda_calisir(self):
        for no, ad in ((98, "Shen"), (54, "Malphite"), (106, "Volibear")):  # yalnız listenin ilki çalışıyordu
            with mock.patch.object(uygulama.istemci, "goster") as g:
                self.assertEqual(self.iste("POST", "/api/sec", json.dumps({"sampiyon": ad}), **{"X-Lolkoc": "1"}), (200, {}))
                g.assert_called_once_with(no)

    def test_iki_hesap(self):
        post = lambda k, benim: self.iste("POST", "/api/hesap", json.dumps({"kimlik": k, "benim": benim}), **{"X-Lolkoc": "1"})[0]
        durum = lambda: self.iste("GET", "/api/hesap")[1]["durum"]
        for acik, beklenen in (("", "yok"), ("O0#t1", "benim"), ("İkinci#TR1", "sor")):
            with mock.patch.object(uygulama.istemci, "hesap", return_value=acik):
                self.assertEqual(durum(), beklenen)
        for acik, tam, beklenen in ((True, True, True), (True, False, False), (False, True, False)):
            with mock.patch.object(uygulama, "serit_durumu", return_value={"acik": acik, "tamEkran": tam}):
                self.assertIs(self.iste("GET", "/api/hesap")[1]["gorunmez"], beklenen)
        with mock.patch.object(uygulama.istemci, "hesap", return_value="İkinci#TR1"):
            self.assertEqual(post("Yabancı#TR1", True), 400)  # istemcide açık olmayan hesap eklenemez
            self.assertEqual((post("İkinci#TR1", False), durum()), (200, "yok"))  # bir daha sorulmaz
            self.assertEqual((post("İkinci#TR1", True), durum()), (200, "benim"))
        v = self.iste("GET", "/api/durum")[1]
        self.assertEqual((v["sahip"], v["hesaplar"]), ("İkinci#TR1", ["İkinci#TR1", "o0#T1"]))
        with mock.patch.object(uygulama.istemci, "hesap", return_value="o0#T1"):
            uygulama.istemci.hesap_esle()
        self.assertEqual(lolkoc.hesaplar(), ["o0#T1", "İkinci#TR1"])
        with mock.patch.object(uygulama.istemci, "hesap", return_value="Yeni#TR1"):
            uygulama.istemci.hesap_esle()
        self.assertEqual(lolkoc.ayarlar()["RIOT_ID"], "o0#T1")  # tanımadığı hesaba geçmez
        with mock.patch.object(lolkoc, "oyuncu_bul", return_value=("Baska#TR1", "", "", "")):
            uygulama.kurulum("Baska#TR1", "dogru-kod")
        self.assertEqual(lolkoc.hesaplar(), ["Baska#TR1"])

    def test_serit_ayari(self):
        with mock.patch("serit.tam_ekran", return_value=True):
            for deger, acik in ((True, True), (False, False), ("evet", False)):
                self.assertEqual(self.iste("POST", "/api/serit", json.dumps({"acik": deger}), **{"X-Lolkoc": "1"}), (200, {"acik": acik, "tamEkran": True, "secim": True}))
            self.assertEqual(self.iste("POST", "/api/serit", json.dumps({"secim": False}), **{"X-Lolkoc": "1"})[1], {"acik": False, "tamEkran": True, "secim": False})
            self.assertEqual(self.iste("GET", "/api/oneri?rol=TOP")[1]["serit"], {"acik": False, "tamEkran": True, "secim": False})
        self.assertEqual(lolkoc.ayarlar()["RIOT_API_KEY"], "eski")  # öbür ayarlar korunur

    def test_secim_ucu(self):
        with mock.patch.object(uygulama.istemci, "secim", return_value=None):
            self.assertEqual(self.iste("GET", "/api/secim"), (200, None))
        s = {"rol": "TOP", "ben": 54, "rakipler": [98], "kapali": [106, 999999], "sende": [], "takim": [], "niyet": [54], "secebilir": True, "yasakta": True, "sira": "yasak",
             "yasaklanan": 106, "yasakVar": True, "buyuler": [4, 12], "aram": 0, "yedek": []}
        with mock.patch.object(uygulama.istemci, "secim", return_value=s):
            self.assertEqual(self.iste("GET", "/api/secim")[1],
                             {"rol": "TOP", "ben": "Malphite", "rakipler": ["Shen"], "rakip": "Shen", "kapali": ["Volibear"], "secebilir": True, "takim": [], "yasakta": True, "niyet": ["Malphite"],
                              "sira": "yasak", "yasaklanan": "Volibear", "yasakVar": True, "buyuler": [4, 12], "aram": 0, "yedek": []})
        with mock.patch.object(uygulama.istemci, "secim", return_value={**s, "rol": "", "kapali": [], "aram": 2400, "yedek": [98]}):
            v = self.iste("GET", "/api/secim")[1]
        self.assertEqual((v["sira"], v["denge"], {x["anahtar"] for x in v["adaylar"]}), ("ARAM: Kargaşa", None, {"Malphite", "Shen"}))
        with mock.patch.object(uygulama.istemci, "secim", return_value={**s, "sende": [54, 106]}):  # Shen (98) onda yok
            self.assertEqual(self.iste("GET", "/api/secim")[1]["kapali"], ["Shen", "Volibear"])
        v = self.iste("GET", "/api/oneri?rol=TOP&rakip=Shen&kapali=Volibear&ben=Teemo")[1]
        adlar = [x["anahtar"] for x in v["secenekler"]]
        self.assertEqual(adlar[0], "Teemo")
        self.assertNotIn("Volibear", adlar)

    def test_oneri_ucu(self):
        kod, v = self.iste("GET", "/api/oneri?rol=TOP&rakip=Shen")
        self.assertEqual((kod, len(v["secenekler"]) > 3), (200, True))
        self.assertNotIn("Shen", [s["ad"] for s in v["secenekler"]])
        self.assertEqual(self.iste("GET", "/api/oneri?rol=TOP&rakip=Yok")[0], 400)
        self.assertEqual(self.iste("GET", "/api/oneri?rol=YOK")[0], 400)

    def test_not_ve_gecmis(self):
        yaz = lambda rol, rakip, m: self.iste("POST", "/api/not", json.dumps({"rol": rol, "rakip": rakip, "metin": m}), **{"X-Lolkoc": "1"})[0]
        oku = lambda rol: self.iste("GET", f"/api/oneri?rol={rol}&rakip=Shen")[1]
        self.assertEqual(yaz("TOP", "Shen", " 6'dan sonra ğüş "), 200)
        self.assertEqual((oku("TOP")["not"], oku("JUNGLE")["not"], oku("TOP")["gecmis"]), ("6'dan sonra ğüş", "", []))
        self.assertEqual([yaz("YOK", "Shen", "x"), yaz("TOP", "Yok", "x"), yaz("TOP", "Shen", "x" * 1001)], [400] * 3)
        self.assertEqual(yaz("TOP", "Shen", "ş" * 1000), 200)
        yaz("TOP", "Shen", "")
        self.assertEqual(uygulama.notlar(), {})

    def test_eski_surum_anlasilir(self):
        self.assertFalse(self.iste("GET", "/api/durum")[1]["eski"])
        with mock.patch.object(uygulama, "SURUM", 0):
            self.assertTrue(self.iste("GET", "/api/durum")[1]["eski"])

    def test_anahtar(self):
        yaz = lambda a: self.iste("POST", "/api/anahtar", json.dumps({"anahtar": a}), **{"X-Lolkoc": "1"})[0]
        self.assertEqual(yaz("RGAPI-x\nRIOT_ID=baska"), 400)
        self.assertEqual(lolkoc.ayarlar()["RIOT_API_KEY"], "eski")
        yeni = "RGAPI-" + "0" * 8 + "-0000" * 3 + "-" + "0" * 12
        self.assertEqual(yaz(yeni), 200)
        self.assertEqual(lolkoc.ayarlar(), {"RIOT_ID": "o0#T1", "RIOT_API_KEY": yeni})

    def test_ilk_kurulum(self):
        (self.kok / ".env").unlink()
        self.assertTrue(self.iste("GET", "/api/durum")[1]["kurulum"])
        self.assertIsNone(self.iste("GET", "/api/canli")[1])
        kur = lambda k, d: self.iste("POST", "/api/kurulum", json.dumps({"kimlik": k, "davet": d}), **{"X-Lolkoc": "1"})
        self.assertEqual(kur("a1#T1", "kod\nRIOT_API_KEY=x")[0], 400)
        with mock.patch.object(lolkoc, "istek", side_effect=lolkoc.Hata("Davet kodun geçerli değil.")):
            self.assertEqual(kur("a1#T1", "yanlis-kod"), (400, {"hata": "Davet kodun geçerli değil.", "anahtar": False}))
        with mock.patch.object(lolkoc, "herkese_acik", return_value=False):
            self.assertEqual(kur("a1#T1", "")[0], 400)
        self.assertEqual(lolkoc.ayarlar(), {})  # çalışmayan kod kaydedilmez
        with mock.patch.object(lolkoc, "oyuncu_bul", return_value=("Ab#T1", "p", "europe", "tr1")):
            self.assertEqual(kur("ab#t1", "dogru-kod")[0], 200)
            self.assertEqual(kur("ab#t1", "")[0], 200)  # boş bırakılan kod korunur
        self.assertEqual(lolkoc.ayarlar(), {"RIOT_ID": "Ab#T1", "DAVET": "dogru-kod"})
        self.assertTrue(self.iste("GET", "/api/durum")[1]["davetli"])

    def test_herkese_acikken_kod_gerekmez(self):
        (self.kok / ".env").unlink()
        with mock.patch.object(lolkoc, "herkese_acik", return_value=True), \
                mock.patch.object(lolkoc, "oyuncu_bul", return_value=("Ab#T1", "p", "europe", "tr1")):
            self.assertEqual(self.iste("GET", "/api/kurulum"), (200, {"acik": True}))
            self.assertEqual(self.iste("POST", "/api/kurulum", json.dumps({"kimlik": "ab#t1", "davet": ""}), **{"X-Lolkoc": "1"})[0], 200)
        self.assertEqual(lolkoc.ayarlar(), {"RIOT_ID": "Ab#T1", "DAVET": uygulama.KODSUZ})


if __name__ == "__main__":
    unittest.main()
