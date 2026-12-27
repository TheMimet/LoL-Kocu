"""Üst lig istatistiklerinin özetlenmesi ve önerilere etkisi"""
import unittest
from unittest import mock

import lolkoc
import meta
import oneri

FETIH = ([8000, 8010, 9111, 9104, 8299], [8400, 8444, 8451], [5008, 5008, 5001])
KAVRAMA = ([8400, 8437, 8446, 8444, 8451], [8000, 9111, 9104], [5005, 5001, 5010])


def mac(garen_kazandi, sayfa=FETIH):
    """Üstte Garen (86) - Darius (122), diğer rollerde iki tarafta da aynı şampiyon"""
    kisi = lambda no, rol, g: [no, rol, int(g), *sayfa]
    return {"id": "x", "yama": "1.1", "k": [kisi(86, "TOP", garen_kazandi), *(kisi(1, r, True) for r in list(lolkoc.ROL)[1:]),
                                            kisi(122, "TOP", not garen_kazandi), *(kisi(1, r, False) for r in list(lolkoc.ROL)[1:])]}


class Meta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.veri = oneri.oyun_verisi()
        cls.roller = meta.ozetle([mac(True)] * 60 + [mac(False)] * 20 + [mac(False, KAVRAMA)] * 20 + [mac(True, KAVRAMA)] * 3, cls.veri["no"])

    def test_ozet_sayilari(self):
        g = self.roller["TOP"]["Garen"]
        self.assertEqual((g["n"], g["g"], g["rakip"]["Darius"]), (103, 63, [103, 63]))
        self.assertEqual([(s[0], s[1], s[2][1]) for s in g["sayfa"]], [(80, 60, 8010), (23, 3, 8437)])
        self.assertNotIn("Annie", self.roller["JUNGLE"]["Annie"]["rakip"])  # aynı şampiyonlar eşleşme sayılmaz

    def test_oneriye_etkisi(self):
        with mock.patch.object(meta, "yukle", return_value={"yama": "1.1", "mac": 103, "tarih": "2026-01-01", "roller": self.roller}):
            v = {x["anahtar"]: x for x in oneri.oner("TOP", "Darius", [], self.veri)["secenekler"]}
            ters = oneri.oner("TOP", "Garen", [], self.veri, ben="Darius")["secenekler"][0]
        garen = v["Garen"]
        self.assertTrue(garen["ustun"])
        self.assertIn("%61 kazanıyor (103 maç)", garen["iyi"][0])
        self.assertIn("%39 kazanıyor (103 maç)", ters["kotu"][0])
        for s in garen["sayfalar"]:
            self.assertEqual((len(s["istemci"][2]), len(s["anaRun"]), len(s["yanRun"]), len(s["parca"])), (9, 4, 2, 3))
        self.assertEqual([s["n"] for s in garen["sayfalar"]], [80, 23])

    def test_meta_sayfasi(self):
        r = lambda ben, rakip, g: {"ben": {"sampiyon": ben, "rol": "TOP", "kazandi": g}, "rakip": {"sampiyon": rakip}}
        with mock.patch.object(meta, "yukle", return_value={"yama": "1.1", "mac": 103, "tarih": "2026-01-01", "roller": self.roller}):
            v = oneri.guclular("TOP", [r("Darius", "Garen", False)] * 4, self.veri)
            bos = oneri.guclular("TOP", [], self.veri)
        garen, darius = v["liste"]
        self.assertEqual((garen["anahtar"], garen["guc"], garen["iyi"][0][0], garen["benim"]), ("Garen", 1, "Darius", [0, 0]))
        self.assertEqual((darius["guc"], darius["zor"][0][0], darius["benim"]), (-1, "Garen", [4, 0]))
        self.assertEqual([b["anahtar"] for b in v["ban"]], ["Garen"])   # kendi oynadığı Darius'u banlatmaz
        neden = " ".join(v["ban"][0]["neden"])
        for x in ("yalnızca %39 kazandırıyor (103 maç)", "4 maçın 4 tanesini kaybettin", "%61 kazanıyor"):
            self.assertIn(x, neden)
        self.assertEqual([e["anahtar"] for e in v["ekle"]], ["Garen"])
        self.assertEqual((bos["havuz"], bos["ekle"]), ([], []))

    def test_depodan_yalniz_yenisi_alinir(self):
        import io, json, tempfile
        from pathlib import Path
        eski = {"yama": "1.1", "mac": 10, "tarih": "2026-01-01", "roller": {}}
        for mac, beklenen in ((50, 50), (5, 10)):  # aynı gün, daha çok maç alınır; daha azı alınmaz
            with tempfile.TemporaryDirectory() as t, mock.patch.object(lolkoc, "KOK", Path(t)), mock.patch.object(lolkoc, "KOD", Path(t)), \
                    mock.patch.object(meta, "OZET", Path(t) / "meta.json"), \
                    mock.patch("urllib.request.urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps({**eski, "mac": mac}).encode())) as ag:
                (Path(t) / "meta.json").write_text(json.dumps(eski), encoding="utf-8")
                meta.indir()
                meta.indir()
                self.assertEqual((meta.yukle()["mac"], ag.call_count), (beklenen, 1))

    def test_donanim_ve_yasak(self):
        esya = lambda total, tags=(), **k: {"gold": {"total": total}, "tags": [*tags], **k}
        turler = meta.esya_turleri({"1001": esya(300, ["Boots"]), "3006": esya(1100, ["Boots"], depth=2, **{"from": ["1001"]}), "3172": esya(1100, ["NonbootsMovement"], depth=3, **{"from": ["3006"]}),
                                    "1038": esya(1300), "3004": esya(2900, depth=3), "3042": esya(2900), "3031": esya(3400, depth=3), "7031": esya(3400, depth=4, **{"from": ["3031"]})})
        self.assertEqual(turler, {3006: (3006, "bot"), 3172: (3006, "bot"), 3004: (3004, "esya"), 3042: (3004, "esya"), 3031: (3031, "esya"), 7031: (3031, "esya")})
        yeni = mac(True) | {"yasak": [86, 999999]}
        yeni["k"] = [[*k, [1001, 1038, 3042, 3172], [4, 12]] for k in yeni["k"]]
        roller = meta.ozetle([mac(True)] * 30 + [yeni] * 30, self.veri["no"], turler)
        self.assertEqual(roller["TOP"]["Garen"]["donanim"], [30, [[3004, 30]], [[3006, 30]], [[(4, 12), 30]]])
        self.assertEqual(meta.yasaklar([mac(True), yeni], self.veri["no"]), {"yasakMac": 1, "yasak": {"Garen": 1}})
        d = oneri.donanim(roller["TOP"]["Garen"], self.veri)
        self.assertEqual((d["n"], d["esya"][0][0][0], d["esya"][0][1], len(d["buyu"][0][0])), (30, 3004, 1, 2))
        self.assertEqual(oneri.donanim({}, self.veri)["n"], 0)  # eski özet

    def test_cizelge(self):
        kare = lambda farklar, olay=(): {"events": [*olay], "participantFrames": {str(k): {"xp": 0, "totalGold": 500 + farklar * (k == 1), "damageStats": {f"{t}DamageDoneToChampions": k for t in ("physical", "magic", "true")}} for k in range(1, 11)}}
        al = lambda sn, no, e="ITEM_PURCHASED", **k: {"type": e, "timestamp": sn * 1000, "participantId": 1, **({"itemId": no} if no else {}), **k}
        olay = [al(5, 1054), al(6, 2003), al(300, 1001), al(400, 3031), al(500, 1001), al(9, 0, "SKILL_LEVEL_UP", skillSlot=1), al(99, 0, "SKILL_LEVEL_UP", skillSlot=3)]
        c = meta.cizelge_ozeti({"info": {"frames": [kare(0, olay), kare(700)]}}, mac(True)["k"])
        self.assertEqual((c["f"], c["z"][0], c["z"][1][0]), ([0, 700], ["QE", [1054, 2003], [1001, 3031], [1, 1, 1]], ""))

    def test_hasar_dengesi(self):
        z = [["", [], [], [100 * i, 300, 0]] for i in range(10)]
        no = {str(n): f"s{n}" for n in range(10)}
        H = meta.hasarlar([{"k": [[n] for n in range(10)], "z": z}] * 20 + [{"k": [[0]] * 10}], no)
        self.assertEqual((H["s2"], len(H)), ([20, 200, 300, 0], 10))
        self.assertEqual(oneri.hasar_dengesi(["s1", "s2", "s3", "yok"], {"hasar": H}), [.4, .6, 0])
        self.assertIsNone(oneri.hasar_dengesi(["s1", "s2"], {"hasar": H}))
        self.assertIsNone(oneri.hasar_dengesi(["s1", "s2", "s3"], {}))  # eski özet

    def test_oynanis(self):
        self.assertEqual(meta.yetenek_onceligi("QEWQQRQEQEREE"), "QEW")
        turler = {3031: (3031, "esya"), 3004: (3004, "esya"), 3006: (3006, "bot")}
        a, b = ["QEWQQRQEQEREE", [1054, 2003, 3340], [3006, 3031, 3004], [10, 30, 0]], ["WEQWWRWEWEREE", [1055], [3004, 3031], [10, 30, 0]]
        o = meta.oynanis([a] * 30 + [b] * 10, turler)
        self.assertEqual(o, {"n": 40, "yetenek": ["QEW", 30, 40, "QEWQQRQEQER"], "ilk": [[1054, 2003], 30], "yol": [[3031, 30, 40], [3004, 30, 30]], "yollar": [[[3031, 30, 40], [3004, 30, 30]]], "hasar": [.25, .75, 0]})
        self.assertIsNone(meta.oynanis([a] * 5, turler))
        z = {"z": [a] * 10}
        g = meta.ozetle([mac(True) | z] * 25, self.veri["no"], turler)["TOP"]["Garen"]
        self.assertEqual(oneri.oynanis(g, self.veri)["yollar"][0][0][0][0], 3031)
        self.assertIsNone(oneri.oynanis({}, self.veri))  # eski özet

    def test_sans_katsayilari(self):
        import random
        rnd = random.Random(1)
        L = []
        for _ in range(3000):  # gerçek etki 0,5: ölçüm onu bulmalı
            f = rnd.gauss(0, 3000)
            L.append(mac(True) | {"f": [f] * 40, "k": [[1, "TOP", int(rnd.random() < 1 / (1 + 2.718281828 ** (-.5 * f / 1000)))]]})
        k = meta.sans_katsayilari(L)
        self.assertEqual(len(k), 36)
        self.assertAlmostEqual(k[20], .5, delta=.05)
        self.assertIsNone(meta.sans_katsayilari(L[:10]))

    def test_ikililer(self):
        L = meta.ikililer([mac(True)] * 30 + [mac(False)] * 20, self.veri["no"])
        self.assertIn(["TOP", "Garen", "JUNGLE", "Annie", 50, 30], L)
        self.assertIn(["TOP", "Darius", "UTILITY", "Annie", 50, 20], L)
        istat = {"yama": "1.1", "mac": 50, "tarih": "2026-01-01", "roller": self.roller, "ikili": L}
        with mock.patch.object(meta, "yukle", return_value=istat):
            v = {x["anahtar"]: x for x in oneri.oner("TOP", "", [], self.veri, takim=["Annie"])["secenekler"]}
            darius = oneri.oner("TOP", "", [], self.veri, ben="Darius", takim=["Annie"])["secenekler"][0]
            sayfa = oneri.guclular("TOP", [], self.veri)["ikili"]
        self.assertIn("Takımındaki Annie ile üst liglerde %60 kazanıyor (50 maç)", v["Garen"]["iyi"])
        self.assertIn("Takımındaki Annie ile üst liglerde %40 kazanıyor (50 maç)", darius["kotu"])
        self.assertEqual({x["ad"] for x in sayfa}, {"Garen"})

    def test_esya_yollari(self):
        turler = {e: (e, "esya") for e in (3031, 3004, 3071, 3072)}
        L = lambda n, *yol: [["QEWQQRQEQEREE", [1054], [*yol], [1, 0, 0]]] * n
        o = meta.oynanis(L(40, 3031, 3004) + L(20, 3004, 3031) + L(14, 3071), turler)  # 14 maçlık yol az
        self.assertEqual(o["yollar"], [[[3031, 40, 74], [3004, 40, 40]], [[3004, 20, 74], [3031, 20, 20]]])
        self.assertEqual(o["yol"], o["yollar"][0])
        self.assertEqual(meta.oynanis(L(30), turler)["yollar"], [])
        for ozet in (o, {k: x for k, x in o.items() if k != "yollar"}):  # eski özette tek yol var
            self.assertEqual(oneri.oynanis({"oynanis": ozet}, self.veri)["yollar"][0][0], [[3031, self.veri["esya"]["3031"]], 40, 74])

    def test_rakibe_gore_esya(self):
        roller, turler = list(lolkoc.ROL), {3111: (3111, "bot"), 3047: (3047, "bot"), 3071: (3071, "esya")}
        hasar = {"Annie": [20, 0, 100, 0], "Darius": [20, 100, 0, 0], "Garen": [20, 50, 50, 0]}
        kisi = lambda no, rol, esya: [no, rol, 1, *FETIH, esya, [4, 12]]
        # Garen üstte: rakip Annie'lerse (büyü) 3111, Darius'larsa (fiziksel) 3047; 3071 hep aynı
        m = lambda no, esya: {"k": [*(kisi(86, r, [esya, 3071]) for r in roller), *(kisi(no, r, []) for r in roller)]}
        L = [m(1, 3111)] * 30 + [m(122, 3047)] * 30
        t = meta.tercihler(L, self.veri["no"], turler, hasar)
        self.assertEqual(t["roller"]["TOP"], {"Garen": [30, 30, [[3047, 30, 0], [3111, 0, 30]]]})
        self.assertEqual(meta.tercihler(L[20:40], self.veri["no"], turler, hasar)["roller"]["TOP"], {})  # az maç
        self.assertIsNone(meta.tercihler([mac(True)], self.veri["no"], turler, hasar))  # eşyasız eski kayıt
        istat = {"yama": "1.1", "mac": 60, "tarih": "2026-01-01", "roller": {}, "hasar": hasar, "tercih": t}
        for rakipler, tur in ((["Annie"] * 5, 1), (["Darius"] * 5, -1), (["Annie"] * 3, None)):
            with mock.patch.object(meta, "yukle", return_value=istat):
                v = oneri.oner("TOP", "", [], self.veri, ben="Garen", rakipler=rakipler)
            self.assertEqual(v["rakipTuru"] and v["rakipTuru"]["tur"], tur)
        self.assertEqual(v["secenekler"][0]["tercih"], {"mac": [30, 30], "esya": [[[3047, self.veri["esya"]["3047"]], 1, 0], [[3111, self.veri["esya"]["3111"]], 0, 1]]})
        del istat["tercih"]  # eski özet
        self.assertIsNone(oneri.rakip_turu(["Annie"] * 5, istat))
        self.assertIsNone(oneri.tercih("TOP", "Garen", istat, self.veri))

    def test_seviye_farklari(self):
        # Üstteki oyuncu (1) her dakika rakibinden (6) 100, 11. seviyeden sonra 300 fazla kazanır; 6. dakikada 6., 12. dakikada 11. seviyedir
        xp = lambda dk: 0 if dk < 6 else 2400 if dk < 12 else 7300
        altin = lambda no, dk: 500 + 400 * dk + (no == 1) * (100 * dk + 200 * max(0, dk - 12))
        kareler = [{str(no): {"xp": xp(dk), "totalGold": altin(no, dk)} for no in range(1, 11)} for dk in range(17)]
        s = meta.seviye_farklari(kareler, mac(True)["k"])
        self.assertEqual(s[0], [[5, 500], [6, 600], [3, 900], [0, 0]])  # ilk dakika ve yarım kalan son dakika sayılmaz
        self.assertEqual((s[5][0], s[1][0]), ([5, -500], [5, 0]))
        self.assertEqual([meta.seviye_dilimi(x) for x in (0, 1720, 2400, 6120, 7300, 13020, 14700)], [0, 0, 1, 1, 2, 2, 3])

    def test_seviye_gucu(self):
        def L(fark, n=40):  # Garen maçtan maça +-20 oynar
            return [mac(True) | {"s": [[[5, 5 * f], [0, 0], [0, 0], [0, 0]] for f in (x, 0, 0, 0, 0, -x, 0, 0, 0, 0)]} for x in (fark - 20, fark + 20) for _ in range(n // 2)]
        g = meta.seviye_gucu(L(50) + [mac(True)], self.veri["no"])["TOP"]
        self.assertEqual((g["Garen"][0][:2], g["Garen"][1:], g["Darius"][0][1]), ([40, 50], [None] * 3, -50))
        self.assertAlmostEqual(g["Garen"][0][2], 1.96 * 20 / 40 ** .5, 1)
        self.assertNotIn("TOP", meta.seviye_gucu(L(50, 20), self.veri["no"]))
        istat = lambda *d: {"seviye": {"TOP": {"Garen": [*d]}}}
        durum = lambda *d: oneri.seviye_gucu("TOP", "Garen", istat(*d))
        self.assertEqual(durum([90, -29, 19], [90, 5, 20], [90, 52, 31], [50, 20, 70]), {"not": False, "durum": [-1, 0, 1, None], "olcum": [[90, -29, 19], [90, 5, 20], [90, 52, 31], [50, 20, 70]]})
        for x in (durum([50, 20, 70], None, None, None), oneri.seviye_gucu("TOP", "Garen", {})):  # ölçüm sonuç vermiyorsa elle yazılmış not
            self.assertEqual((x["not"], x["durum"]), (True, [1, 1, None, None]))
        self.assertIsNone(oneri.seviye_gucu("TOP", "Malphite", {}))
        with mock.patch.object(meta, "yukle", return_value={"yama": "1.1", "mac": 103, "tarih": "2026-01-01", "roller": self.roller, "seviye": g and {"TOP": g}}):
            v = oneri.oner("TOP", "Darius", [], self.veri, ben="Garen")
        self.assertEqual((v["secenekler"][0]["seviye"]["durum"][0], v["rakipSeviye"]["durum"][0]), (1, -1))

    def test_yama_gecisi(self):
        y = lambda **s: [{"yama": k[1:].replace("_", ".")} for k, n in s.items() for _ in range(n)]
        with mock.patch.object(meta, "EN_AZ_YAMA", 5):
            self.assertEqual(meta.yama_sec(y(y16_9=9, y16_10=4)), ("16.9", ["16.10", "16.9"]))  # yeni yamada maç az: eskisi kalır
            self.assertEqual(meta.yama_sec(y(y16_9=9, y16_10=5)), ("16.10", ["16.10"]))
            self.assertEqual(meta.yama_sec(y(y16_9=3, y16_10=2))[0], "16.9")

    def test_zengin_ozet_ezilmez(self):
        import json, tempfile
        from pathlib import Path
        for eski, beklenen in ((("1.1", 50), ("1.1", 50)), (("1.1", 2), ("1.1", 3)), (("1.0", 50), ("1.1", 3))):
            with tempfile.TemporaryDirectory() as t, mock.patch.object(lolkoc, "KOD", Path(t)), mock.patch.object(meta, "OZET", Path(t) / "meta.json"), \
                    mock.patch.object(meta, "HAM", Path(t) / "ham.jsonl"), mock.patch.object(oneri, "oyun_verisi", return_value=self.veri), mock.patch.object(oneri, "_al", return_value={"data": {}}), mock.patch("builtins.print"):
                meta.OZET.write_text(json.dumps({"yama": eski[0], "mac": eski[1], "tarih": "2026-01-01", "roller": {}}), encoding="utf-8")
                meta.HAM.write_text((json.dumps(mac(True)) + "\n") * 3, encoding="utf-8")
                meta.ozet()
                self.assertEqual((meta.yukle()["yama"], meta.yukle()["mac"]), beklenen)

    def test_reddedilen_anahtar_isi_durdurur(self):
        with mock.patch.dict("os.environ", RIOT_API_KEY="RGAPI-x"), mock.patch.object(meta, "ARALIK", 0), \
                mock.patch.object(lolkoc, "istek", side_effect=lolkoc.Hata("403")), self.assertRaises(lolkoc.Hata):
            meta.topla(1)

    def test_gecersiz_run_elenir(self):
        self.assertIsNone(oneri.meta_sayfa([10, 5, [8000, 1, 9111, 9104, 8299], *FETIH[1:]], 10, self.veri))

    def test_ayikla(self):
        kisi = lambda i: {"championId": i, "teamPosition": list(lolkoc.ROL)[i % 5], "win": i < 5, "summoner1Id": 12, "summoner2Id": 4, "roleBoundItem": 3006, **{f"item{j}": 3031 * (j < 1) for j in range(7)}, "perks": {
            "statPerks": {"offense": 5008, "flex": 5008, "defense": 5001},
            "styles": [{"style": 8000, "selections": [{"perk": x} for x in FETIH[0][1:]]}, {"style": 8400, "selections": [{"perk": 8451}, {"perk": 8444}]}]}}
        ham = {"metadata": {"matchId": "KR_1"}, "info": {"queueId": 420, "gameDuration": 1500, "gameVersion": "16.24.7.1", "teams": [{"bans": [{"championId": 5}, {"championId": -1}]}], "participants": [kisi(i) for i in range(10)]}}
        m = meta.ayikla(ham)
        self.assertEqual((m["yama"], m["yasak"], m["k"][0]), ("16.24", [5], [0, "TOP", 1, *map(list, FETIH), [0, 3006, 3031], [4, 12]]))
        self.assertNotIn("puuid", str(m))
        ham["info"]["gameDuration"] = 200
        self.assertIsNone(meta.ayikla(ham))


if __name__ == "__main__":
    unittest.main()
