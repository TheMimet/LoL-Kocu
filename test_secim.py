import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lolkoc
import oneri
import secim
import takipci

ISTAT = {"yama": "1.1", "mac": 1000, "tarih": "2026-01-01", "hasar": {},
         "roller": {"TOP": {"Garen": {"n": 400, "g": 230, "sayfa": [], "rakip": {"Shen": [100, 65], "Teemo": [100, 40]}},
                            "Darius": {"n": 300, "g": 165, "sayfa": [], "rakip": {"Shen": [100, 55]}},
                            "Malphite": {"n": 300, "g": 162, "sayfa": [], "rakip": {"Teemo": [100, 70]}},
                            "Shen": {"n": 200, "g": 100, "sayfa": [], "rakip": {"Garen": [100, 35], "Darius": [100, 45]}},
                            "Teemo": {"n": 200, "g": 100, "sayfa": [], "rakip": {"Garen": [100, 60], "Malphite": [100, 30]}}}}}
VERI = {"yama": "1", "run": {}, "id": {}, "ikon": {}, "esya": {}, "fiyat": {}, "buyu": {"11": ["Çarp", "SummonerSmite"]}, "no": {},
        "sampiyon": {a: [a, ["Fighter"]] for h in (*oneri.HAVUZ.values(), *oneri.RAKIP.values()) for a in h}}
SHEN = [{"ben": {"sampiyon": "Shen", "rol": "TOP", "kazandi": True}, "rakip": None, "hata": {}}] * 4
SECIM = {"rol": "TOP", "ben": "", "secebilir": True, "yasakta": True, "sira": "", "yasaklanan": "", "yasakVar": True, "buyuler": [4, 14],
         "niyet": [], "rakipler": [], "rakip": "", "takim": [], "kapali": [], "aram": 0, "yedek": []}


class Icerik(unittest.TestCase):
    def setUp(self):
        for y in (mock.patch.object(oneri.meta, "yukle", return_value=ISTAT), mock.patch.object(secim.uygulama, "hedef", return_value={"kod": "bedel"})):
            y.start()
            self.addCleanup(y.stop)

    def icerik(self, maclar=SHEN, **k):
        return secim.icerik({**SECIM, **k}, maclar, VERI)

    def adlar(self, **k):
        return [x[0] for x in self.icerik(**k)[3]]

    def test_ban_sirasi(self):
        baslik, sira, uyari, satir = self.icerik(sira="yasak")
        self.assertEqual((baslik, sira, uyari, satir[0][0]), ("Ban sırası sende", True, [], "Garen"))
        self.assertIn("Shen oynarken", satir[0][2])
        self.assertGreater(len(satir), 1)  # tek seçenek dayatılmaz
        self.assertFalse(self.icerik()[1])  # hazırlık aşaması

    def test_ban_adayi_yasaklananlari_ve_takimin_istediklerini_atlar(self):
        self.assertEqual(self.adlar(kapali=["Garen"])[0], "Darius")
        self.assertNotIn("Garen", self.adlar(niyet=["Garen"]))
        self.assertNotIn("Garen", self.adlar(ben="Garen"))

    def test_ban_bu_macta_oynanacak_sampiyona_gore(self):
        self.assertEqual(self.adlar(ben="Teemo")[0], "Malphite")

    def test_yanlis_ban_uyarisi(self):
        self.assertEqual(self.icerik(niyet=["Garen"], yasaklanan="Garen")[2], ["Takım arkadaşın Garen oynamak istiyor"])
        self.assertEqual(self.icerik(ben="Shen", yasaklanan="Shen")[2], ["Shen senin oynamak istediğin şampiyon"])
        self.assertEqual(self.icerik(yasaklanan="Darius")[2], [])

    def test_secim_sirasi(self):
        baslik, sira, uyari, satir = self.icerik(yasakta=False, sira="secim", ben="Shen", kapali=["Shen", "Garen"])
        self.assertEqual((baslik, sira, uyari, len(satir)), ("Seçim sırası sende", True, ["Shen artık seçilemiyor"], 3))
        self.assertFalse({"Shen", "Garen"} & {x[0] for x in satir})

    def test_carp_ve_hasar_uyarisi(self):
        u = lambda rol, denge=None, **k: secim.uyarilar({**SECIM, "yasakta": False, "rol": rol, **k}, rol, VERI, denge)
        self.assertEqual(u("JUNGLE"), ["Çarp büyüsü seçili değil"])
        self.assertEqual(u("JUNGLE", buyuler=[4, 11]), [])
        self.assertEqual(u("TOP", buyuler=[4, 11]), ["Çarp seçili ama ormancı değilsin"])
        self.assertEqual(u("JUNGLE", buyuler=[0, 0]), [])  # istemci büyüleri henüz vermedi
        self.assertEqual(u("TOP", [.8, .15, .05]), ["Takımının hasarı ağırlıkla fiziksel, büyü hasarı dengeler"])
        self.assertEqual(u("TOP", [.8, .15, .05], secebilir=False), [])  # kilitledikten sonra yapacak bir şey yok

    def test_kilitleyince_rakip_ve_hazirlik(self):
        baslik, _, _, satir = self.icerik(yasakta=False, secebilir=False, ben="Shen", rakip="Garen", rakipler=["Garen"])
        self.assertEqual((baslik, satir[0][:2], satir[-1]), ("Maça hazırlık", ("Garen", "Karşında Garen"), (None, "Hedefin", secim.serit.HEDEF["bedel"])))

    def test_rolsuz_secim(self):
        self.assertEqual(self.icerik(rol="")[0], "Ban adayların")  # en çok oynanan rol
        self.assertIsNone(self.icerik(rol="", yasakta=False, yasakVar=False))  # rol verilmeyen, ARAM olmayan mod
        self.assertIsNone(self.icerik(maclar=[], rol=""))


class AramIcerik(unittest.TestCase):
    def test_uc_secenek_ve_hazirlik(self):
        istat = {**ISTAT, "aram": {"sampiyon": {k: {"n": 400, "g": g, "dk": [1000, 6], "sayfa": [], "donanim": [400, [[1, 300]], [], [[[4, 11], 300]]]} for k, g in (("Garen", 180), ("Shen", 220), ("Teemo", 210), ("Darius", 160))}}}
        veri = {**VERI, "esya": {"1": "Kılıç"}, "buyu": {**VERI["buyu"], "4": ["Sıçra", "SummonerFlash"]}}
        s = {**SECIM, "rol": "", "yasakta": False, "yasakVar": False, "ben": "Garen", "aram": 450}
        with mock.patch.object(oneri.meta, "yukle", return_value=istat), mock.patch.object(secim.aram, "yukle", return_value=[]):
            baslik, sira, _, satir = secim.icerik({**s, "yedek": ["Shen", "Teemo", "Darius"]}, [], veri)
            tek = secim.icerik(s, [], veri)
        self.assertEqual((baslik, sira, [x[0] for x in satir], satir[0][2]), ("Seçebileceklerin", False, ["Shen", "Teemo", "Garen", None], "ARAM'da %55 kazanıyor (400 maç)"))
        self.assertEqual((tek[0], tek[3][0][1], tek[3][1:]), ("Maça hazırlık", "Garen (sende)", [(None, "Büyüler", "Sıçra + Çarp"), (None, "Sık bitirilen eşyalar", "Kılıç")]))


class Pencere(unittest.TestCase):
    def test_yer(self):
        ekran = (0, 0, 1920, 1040)
        self.assertEqual(secim.yerlestir((320, 160, 1600, 880), ekran, 300, 250), (1608, 160))   # sağda boşluk var
        self.assertEqual(secim.yerlestir((640, 160, 1920, 880), ekran, 300, 250), (332, 160))    # yalnız solda var
        self.assertEqual(secim.yerlestir((160, 70, 1760, 970), ekran, 300, 250), (1612, 712))    # ikisi de dar: alt köşe
        self.assertEqual(secim.yerlestir((0, 0, 1920, 1080), ekran, 300, 250), (1612, 782))

    def test_olcek(self):
        ekran = (0, 0, 1920, 1040)
        self.assertEqual(secim.olcek((320, 160, 1600, 880), ekran), 1)
        self.assertAlmostEqual(secim.olcek((270, 160, 1650, 936), ekran), 254 / 300)  # boşluğa sığacak kadar küçülür
        self.assertEqual(secim.olcek((160, 70, 1760, 970), ekran), 1.25)

    def test_yalniz_istemci_ondeyken_ya_da_sira_gelince(self):
        p = secim.Pencere.__new__(secim.Pencere)
        p.katman, p.cizili = mock.Mock(acik=False), None
        yer = lambda onde: ((320, 160, 1600, 880), (0, 0, 1920, 1040), onde)
        i = ("Ban adayların", False, [], [(None, True, "Garen", "x")])
        with mock.patch.object(secim, "ciz", return_value=mock.Mock(w=300, h=200)) as ciz:
            for y, ic, sira in ((None, i, True), (yer(True), None, False), (yer(False), i, False)):
                p.adim(y, ic, sira)
            self.assertEqual((ciz.call_count, p.katman.gizle.call_count), (0, 3))
            p.adim(yer(False), i, True)
            p.katman.acik = True
            p.adim(yer(True), i, True)  # değişmeyen içerik yeniden çizilmez
            self.assertEqual(ciz.call_count, 1)


class Akis(unittest.TestCase):
    def test_kayitlar_mac_aranirken_okunur_secim_bitince_kapanir(self):
        ham = {"rol": "TOP", "sayi": 1}
        with tempfile.TemporaryDirectory() as k, mock.patch.object(lolkoc, "KOK", Path(k)), mock.patch.object(secim.istemci, "secim", side_effect=[None, ham, ham, None, None]), \
                mock.patch.object(secim.istemci, "evre", side_effect=["Matchmaking", "ReadyCheck", "InProgress"]), \
                mock.patch.object(secim.uygulama, "oyun_verisi", return_value=VERI), mock.patch.object(secim.lolkoc, "yukle", return_value=SHEN) as yukle, \
                mock.patch.object(secim.uygulama, "secim_adlari", side_effect=lambda s, no: s), mock.patch.object(secim, "resim_indir", return_value=False) as indir, \
                mock.patch.object(secim, "icerik", return_value=("Ban sırası sende", True, [], [("Garen", "Garen", "x")])) as icerik:
            i = secim.Izleyici()
            i.adim()
            self.assertEqual((yukle.call_count, i.icerik, i.bitti), (1, None, False))
            i.adim()
            i.adim()
            self.assertEqual((i.icerik[3], i.sira, icerik.call_count, indir.call_count), ([(None, True, "Garen", "x")], True, 1, 1))  # resim inmese de yazı çıkar
            i.adim()
            self.assertEqual((i.icerik, i.bitti), (None, False))  # biri çıktı, arama sürüyor
            i.adim()
            self.assertEqual((i.bitti, yukle.call_count), (True, 1))

    def test_takipci_mac_aranirken_acar(self):
        p = takipci.SecimPenceresi()
        with mock.patch.object(takipci, "ac") as ac, mock.patch.object(takipci.secim, "acik", return_value=True) as acik, mock.patch.object(takipci.istemci, "evre", return_value="Lobby") as evre:
            p.adim(set())
            p.adim({takipci.ISTEMCI, takipci.OYUN})
            self.assertEqual(evre.call_count, 0)
            p.adim({takipci.ISTEMCI})
            self.assertEqual(ac.call_count, 0)
            evre.return_value = "Matchmaking"
            ac.return_value.poll.return_value = None
            p.adim({takipci.ISTEMCI})
            p.adim({takipci.ISTEMCI})
            self.assertEqual(ac.call_count, 1)
            ac.return_value.poll.return_value = 1  # sürekli kapanıyorsa sonsuza dek denenmez
            for _ in range(10):
                p.adim({takipci.ISTEMCI})
            self.assertEqual(ac.call_count, takipci.SERIT_DENEME)
            acik.return_value, p.hak = False, 1
            p.adim({takipci.ISTEMCI})
            self.assertEqual(ac.call_count, takipci.SERIT_DENEME)


if __name__ == "__main__":
    unittest.main()
