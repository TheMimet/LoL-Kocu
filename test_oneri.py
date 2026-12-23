"""Bilgi tabanını Riot'un güncel verisiyle doğrular (ilk çalıştırmada internet gerekir)."""
import unittest
from unittest import mock

import lolkoc
import meta
import oneri
from bilgi import ETIKET, HAVUZ, IPUCU, KALIP, KALIP_SAMPIYON, KARSI, RAKIP


class BilgiTabani(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.veri = oneri.oyun_verisi()
        bos = mock.patch.object(meta, "yukle", return_value={"yama": "", "mac": 0, "tarih": "", "roller": {}})
        bos.start()
        cls.addClassCleanup(bos.stop)

    def test_rakip_tahmini(self):
        t = oneri.rakip_tahmin
        self.assertEqual(t("MIDDLE", ["Orianna"]), "Orianna")
        self.assertEqual(t("MIDDLE", ["Zed"]), "")       # ormanda da oynanıyor: emin değil
        self.assertEqual(t("TOP", ["Zed"]), "")          # üst rakip henüz belli değil
        self.assertEqual(t("", ["Zed"]), "")             # ARAM: rol yok
        self.assertEqual(t("MIDDLE", []), "")
        takim = ["Darius", "LeeSin", "Orianna", "Jinx", "Thresh"]
        self.assertEqual([t(r, takim) for r in ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY")], takim)

    def test_butun_roller_var(self):
        for sozluk in (HAVUZ, RAKIP, IPUCU):
            self.assertEqual(set(sozluk), set(lolkoc.ROL))

    def test_alt_koridorda_diger_rakibin_notu_bulunur(self):
        self.assertTrue(oneri.oner("BOTTOM", "Blitzcrank", [], self.veri)["bilinen"])
        self.assertFalse(oneri.oner("JUNGLE", "Blitzcrank", [], self.veri)["bilinen"])

    def test_sampiyon_ve_etiketler_gecerli(self):
        for rol in HAVUZ:
            self.assertLessEqual({*HAVUZ[rol], *RAKIP[rol]}, set(self.veri["sampiyon"]))
            for ad, (etiket, _) in RAKIP[rol].items():
                self.assertLessEqual(set(etiket.split()), set(ETIKET), ad)
            for b in HAVUZ[rol].values():
                self.assertLessEqual({*b["iyi"], *b["kotu"], *IPUCU[rol]}, set(ETIKET))

    def test_her_sampiyonun_gecerli_run_sayfasi_var(self):
        self.assertEqual(set(self.veri["sampiyon"]) - set(KALIP_SAMPIYON), set())
        for s in KALIP.values():
            for etiket in ([], ["menzil"]):
                self.assertTrue(oneri.sayfa_coz(s, etiket, self.veri), s[0])

    def test_havuz_disi_oynadigi_sampiyon_onerilir(self):
        mac = {"ben": {"rol": "JUNGLE", "sampiyon": "Lillia", "kazandi": True}, "rakip": None, "hata": {}}
        adlar = lambda n, **k: [x["anahtar"] for x in oneri.oner("JUNGLE", "", [mac] * n, self.veri, **k)["secenekler"]]
        self.assertIn("Lillia", adlar(8))
        self.assertNotIn("Lillia", adlar(8, kapali=["Lillia"]))
        self.assertEqual(adlar(0, ben="Zyra")[0], "Zyra")  # seçtiği şampiyon havuzda olmasa da en üstte
        for x in oneri.oner("TOP", "Kennen", [], self.veri)["secenekler"]:
            self.assertTrue(x["sayfalar"], x["ad"])

    def test_karsi_secimler(self):
        for rol in RAKIP:
            self.assertEqual(set(KARSI[rol]), set(RAKIP[rol]))
            for rakip, k in KARSI[rol].items():
                self.assertEqual((len(set(k)), rakip in k), (5, False), rakip)
                self.assertLessEqual(set(k), set(self.veri["sampiyon"]), rakip)
        mac = {"ben": {"rol": "TOP", "sampiyon": "Irelia", "kazandi": True}, "rakip": None, "hata": {}}
        k = [x["anahtar"] for x in oneri.oner("TOP", "Kennen", [mac], self.veri, ["Ornn"])["secenekler"] if x["ustun"]]
        self.assertEqual((k[0], len(k), "Ornn" in k), ("Irelia", 4, False))
        self.assertFalse(any(x["ustun"] for x in oneri.oner("TOP", "", [], self.veri)["secenekler"]))

    def test_takimlar_siralamayi_etkiler(self):
        iyi = lambda ad, **k: next(x for x in oneri.oner("TOP", "Darius", [], self.veri, ben=ad, **k)["secenekler"])["iyi"]
        tanklar = iyi("Vayne", rakipler=["Darius", "Malphite", "Ornn"])
        self.assertTrue(any("2 dayanıklı" in x for x in tanklar), tanklar)
        self.assertFalse(any("dayanıklı" in x for x in iyi("Vayne")))
        self.assertTrue(any("ön saf yok" in x for x in iyi("Malphite", takim=["Ahri", "Jinx", "Lulu"])))
        self.assertFalse(any("ön saf yok" in x for x in iyi("Malphite", takim=["Ahri", "Jinx", "Leona"])))

    def test_kendi_sonucun_siralamayi_etkiler(self):
        mac = lambda kazandi: {"ben": {"rol": "TOP", "sampiyon": "Garen", "kazandi": kazandi}, "rakip": None, "hata": {}}
        sira = lambda m: [x["anahtar"] for x in oneri.oner("TOP", "", m, self.veri)["secenekler"]].index("Garen")
        self.assertEqual(sira([mac(True)] * 6), 0)
        self.assertGreater(sira([mac(False)] * 6), 0)

    def test_butun_run_sayfalari_guncel_yamada_gecerli(self):
        for rol in HAVUZ:
            for ad, b in HAVUZ[rol].items():
                for s in b["sayfa"]:
                    for e in ([], ["menzil"]):
                        self.assertIsNotNone(oneri.sayfa_coz(s, e, self.veri), (ad, s))
                        ana, yan, runler = oneri.sayfa_coz(s, e, self.veri, ad)["istemci"]
                        self.assertEqual((len(runler), len(set(runler[:6]))), (9, 6))

    def test_gecersiz_sayfa_elenir(self):
        bozuk = ("x", "", "Precision", "Conqueror Triumph LegendAlacrity YokBoyle", "Resolve", "Conditioning Overgrowth")
        ayni_sira = ("x", "", "Precision", "Conqueror Triumph LegendAlacrity LastStand", "Resolve", "Conditioning BonePlating")
        for s in (bozuk, ayni_sira):
            self.assertIsNone(oneri.sayfa_coz(s, [], self.veri))

    def test_her_rakipte_yeterli_secenek(self):
        for rol in HAVUZ:
            for rakip in ["", *self.veri["sampiyon"]]:
                v = oneri.oner(rol, rakip, [], self.veri)
                self.assertGreaterEqual(len(v["secenekler"]), 4, rakip)
                self.assertTrue(all(s["sayfalar"] for s in v["secenekler"]), rakip)

    def test_eslesme_siralamayi_etkiler(self):
        ilk = lambda rol, r: oneri.oner(rol, r, [], self.veri)["secenekler"][0]["ad"]
        self.assertEqual(ilk("JUNGLE", "MasterYi"), "Amumu")
        self.assertEqual(ilk("TOP", "Chogath"), "Gwen")
        self.assertIn(ilk("TOP", ""), {"Shen", "Malphite"})
        darius = oneri.oner("TOP", "Darius", [], self.veri, ben="Malphite")
        self.assertEqual(darius["secenekler"][0]["sayfalar"][0]["ad"], "Güvenli")


if __name__ == "__main__":
    unittest.main()
