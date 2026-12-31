"""ARAM: istemciden okunan maç, dövüş ve ölüm ölçüleri, beklenen hasar, şampiyon seçimi ve özet"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aram
import istemci
import lolkoc
import meta
import oneri

SAMPIYON = ["Garen", "Ahri", "Jinx", "Lux", "Leona", "Darius", "Zed", "Ashe", "Sona", "Braum"]
NO = {str(i + 1): k for i, k in enumerate(SAMPIYON)}
VERI = {"yama": "1.1", "no": NO, "sampiyon": {k: [k, ["Mage"]] for h in (*oneri.HAVUZ.values(), *oneri.RAKIP.values(), SAMPIYON) for k in h}, "esya": {}, "buyu": {}, "run": {}, "ikon": {}, "id": {}}
HATA = {"olum": [1000, 400, 1000, 600], "ilk": [1000, 450, 1000, 520], "hasar": [1000, 440, 1000, 510], "kule": [1000, 500, 1000, 505], "eksik": [10, 0, 10, 10]}


def kesim(sn, kurban, katil, yardim=()):
    return {"type": "CHAMPION_KILL", "timestamp": sn * 1000, "victimId": kurban, "killerId": katil, "assistingParticipantIds": [*yardim], "position": {"x": 1, "y": 1}}


def kule(sn, takim):
    return {"type": "BUILDING_KILL", "timestamp": sn * 1000, "teamId": takim, "buildingType": "TOWER_BUILDING", "killerId": 0, "position": {"x": 1, "y": 1}}


def kayit(olaylar=(), kuyruk=2400, no=7, **ben):
    """İstemcinin maç kaydı ve çizelgesi; 1. oyuncu ben"""
    satir = lambda i: {"participantId": i, "teamId": 100 if i < 6 else 200, "championId": i, "spell1Id": 4, "spell2Id": 32, "stats": {
        "kills": 5, "deaths": 5, "assists": 10, "win": i < 6, "totalMinionsKilled": 30, "neutralMinionsKilled": 0, "visionScore": 0, "visionWardsBoughtInGame": 0,
        "goldEarned": 12000, "totalDamageDealtToChampions": 20000, "champLevel": 18, "item0": 3031, "playerAugment1": 90 + i, **(ben if i == 1 else {})}}
    kisi = lambda i: {"participantId": i, "player": {"gameName": f"o{i}", "tagLine": "T1", "puuid": f"p{i}"}}
    kare = {str(i): {"totalGold": 1000, "xp": 0, "minionsKilled": 1, "jungleMinionsKilled": 0, "position": {"x": 1, "y": 1}, "currentGold": 5} for i in range(1, 11)}
    return ({"gameId": no, "platformId": "EUW1", "queueId": kuyruk, "mapId": 12, "gameCreation": 1000000, "gameDuration": 1200,
             "participantIdentities": [kisi(i) for i in range(1, 11)], "participants": [satir(i) for i in range(1, 11)]},
            {"frames": [{"events": [*olaylar] if dk == 0 else [], "participantFrames": kare} for dk in range(21)]})


def mac(olaylar=(), **k):
    return aram.cevir(*kayit(olaylar, **k), NO, {91: "Dev Avcısı"})


class Klasor(unittest.TestCase):
    """Geçici veri klasörü; program sahibi o1#T1"""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        for hedef, ad, deger in ((lolkoc, "KOK", Path(t.name)), (lolkoc, "VERI", Path(t.name) / "veri"), (lolkoc, "ayarlar", lambda: {"RIOT_ID": "o1#T1"}),
                                 (oneri, "oyun_verisi", lambda *_: VERI), (meta, "yukle", lambda: {"yama": "", "mac": 0, "tarih": "", "roller": {}})):
            y = mock.patch.object(hedef, ad, deger)
            y.start()
            self.addCleanup(y.stop)


class OluSuresi(unittest.TestCase):
    def test_kargasada_kisaltilir_riot_kaydinda_gercegine_olceklenir(self):
        m = mac([kesim(100, 1, 6)])  # istemci toplam ölü süresini vermez; 1. seviye Vadi'de 10 sn
        (a, b), = aram.olu_araliklari(m)[1]
        self.assertEqual((a, round(b)), (100000, 107700))
        m["oyuncular"][0]["olu_sn"] = 9
        self.assertEqual(aram.olu_araliklari(m)[1], [(100000, 109000)])


class Toplama(Klasor):
    def topla(self, hesap="O1#t1", **k):
        satir = lambda no, kuyruk: {"gameId": no, "platformId": "EUW1", "queueId": kuyruk}
        with mock.patch.object(istemci, "hesap", return_value=hesap), mock.patch.object(istemci, "augmentler", return_value={91: "Dev Avcısı"}), \
                mock.patch.object(istemci, "mac_gecmisi", return_value=[satir(7, 2400), satir(8, 450), satir(9, 420)]) as gecmis, \
                mock.patch.object(istemci, "mac_kaydi", return_value=kayit(), **k) as ayrinti:
            return aram.topla(), gecmis.call_count, [c.args for c in ayrinti.call_args_list]

    def test_yalniz_kargasa_ve_bir_kez(self):
        self.assertEqual(self.topla(), (1, 1, [(7,)]))  # normal ARAM Riot'tan gelir
        self.assertEqual(self.topla(), (0, 1, []))
        r, = aram.yukle()
        self.assertEqual((r["id"], r["ben"]["sampiyon"], r["mac"]["kuyruk"], r["mac"]["augmentAd"], r["dk"], r["tarih"]), ("EUW1_7", "Garen", 2400, {"91": "Dev Avcısı"}, 20, 1000))
        self.assertEqual(lolkoc.yukle(100), [])  # Sihirdar Vadisi analizine karışmaz

    def test_baskasinin_hesabi_ve_okunamayan_mac(self):
        self.assertEqual(self.topla("baska#T1"), (0, 0, []))
        self.assertEqual(self.topla(side_effect=lolkoc.Hata("404")), (0, 1, [(7,)]))

    def test_kisa_ve_eksik_oyunculu_mac_incelenmez(self):
        lolkoc.kaydet({**mac(), "dk": 3})
        self.assertEqual(aram.yukle(), [])


class Mac(unittest.TestCase):
    def test_olumler(self):
        m = mac([kesim(60, 1, 6, [7]), kesim(65, 2, 6), kesim(70, 8, 3),          # üç kişilik dövüşün ilk ölümü
                 kesim(200, 2, 6), kesim(201, 3, 6), kesim(206, 1, 6), kule(230, 100),  # iki kişi eksikken; ardından kule
                 kesim(400, 1, 6), kule(410, 200)])                                 # tek başına; giden rakibin kulesi
        a, b, c = aram.olumler(m, m["oyuncular"][0])
        self.assertEqual((a["ilk"], a["dovus"], a["eksik"], a["kule"], a["zaman"], a["dusman"]), (True, True, 0, 0, "1:00", 2))
        self.assertEqual((b["ilk"], b["dovus"], b["eksik"], b["kule"]), (False, True, 2, 1))
        self.assertEqual((c["ilk"], c["dovus"], c["eksik"], c["kule"]), (False, False, 0, 0))
        self.assertEqual(len(aram.dovusler(m)), 2)

    def test_beklenen_hasar_sampiyona_gore(self):
        orta = {k.lower(): 1000 for k in SAMPIYON[:9]} | {"garen": 500}
        m = mac()
        b = aram.beklenen(m, orta)
        self.assertAlmostEqual(sum(b.values()), 200000)        # maçın toplam hasarı dağıtılır, temposu etkilemez
        self.assertAlmostEqual(b[1] / b[2], .5)                # az vuran şampiyondan az beklenir
        self.assertGreater(b[10], b[1])                        # ortalaması bilinmeyen (Braum) bilinenlerin ortası
        self.assertAlmostEqual(aram.beklenen(m, {})[1], 20000)  # hiç ortalama yoksa eşit pay

    def test_hatalar_ve_not(self):
        orta = {k.lower(): 1000 for k in SAMPIYON}
        m = mac(totalDamageDealtToChampions=9000, deaths=12, kills=1, assists=2)
        r = aram.incele(m, m["oyuncular"][0], orta)
        self.assertEqual(set(r["hata"]), {"olum", "katilim", "hasar"})
        self.assertIn("dakikada 450", r["hata"]["hasar"])
        self.assertLess(r["notlar"][1], 3)
        self.assertGreater(r["notlar"][2], 5)
        temiz = aram.incele(mac(), mac()["oyuncular"][0], orta)
        self.assertEqual((temiz["hata"], temiz["notlar"][1]), ({}, 5))
        self.assertNotIn("hasar", aram.incele(m, m["oyuncular"][0], {})["hata"])  # ortalama yoksa hüküm yok
        self.assertIsNone(aram.incele(m, m["oyuncular"][0], {})["beklenen"])

    def test_her_kodun_metni_var(self):
        self.assertEqual(set(aram.HEDEF), set(aram.COZUM))


class Ozet(Klasor):
    def test_oncelik_baskalarindan_ne_kadar_fazla(self):
        r = lambda g, *h: {"hata": dict.fromkeys(h, "x"), "ben": {"kazandi": g}}
        L = [r(False, "ilk", "kule", "olum"), r(False, "ilk", "kule"), r(False, "kule"), r(False, "kule", "hasar"), r(True, "ilk"), r(True)]
        # kule: kaybeden 1000 oyuncudan 800'ü, kazanan 1000'den 100'ü yapıyor; 4 mağlubiyet ve 2 galibiyette 3,4 olağan
        hata = {"kule": [900, 100, 1100, 900], "ilk": [400, 100, 1600, 900], "olum": [600, 200, 1400, 800], "hasar": [600, 298, 1400, 702], "eksik": [10, 0, 10, 10]}
        with mock.patch.object(meta, "yukle", return_value={"aram": {"hata": hata}}):
            self.assertNotIn("eksik", aram.olcum())  # az oyuncuyla ölçülmüş
            o = aram.oncelikler(L)
            self.assertEqual([(k, n, g, round(t, 1)) for k, n, g, t in o], [("ilk", 3, 1, 1.4), ("kule", 4, 0, 3.4)])  # olum olağandan az, hasar kaybettirmiyor
            self.assertEqual((aram.hedef(L), aram.hedef(L[:4])), ("ilk", None))
        self.assertEqual([x[:2] for x in aram.oncelikler(L)], [("kule", 4), ("ilk", 3), ("olum", 1), ("hasar", 1)])  # henüz ölçüm yok: en sık olan

    def test_durum_sayfasi(self):
        import uygulama
        lolkoc.kaydet(mac(totalDamageDealtToChampions=9000, deaths=12))
        istat = {"yama": "", "mac": 0, "tarih": "", "roller": {}, "aram": {"yama": "1.1", "mac": 900, "hata": HATA, "sampiyon": {k: {"n": 300, "g": 150 + i, "dk": [1000, 6]} for i, k in enumerate(SAMPIYON)}}}
        with mock.patch.object(meta, "yukle", return_value=istat):
            v = uygulama.durum()
        self.assertEqual(v["maclar"], [])
        m, = v["aram"]["maclar"]
        self.assertEqual((m["mod"], m["anahtar"], m["augment"], m["notSira"], len(m["kisiler"])), ("ARAM: Kargaşa", "Garen", ["Dev Avcısı"], 10, 10))
        self.assertAlmostEqual(m["beklenenDk"], 189000 / 10 / 20)
        self.assertEqual([h["kod"] for h in v["aram"]["hatalar"]], ["olum", "hasar"])
        self.assertEqual((v["aram"]["meta"]["liste"][0]["anahtar"], v["aram"]["meta"]["liste"][-1]["benim"]), ("Braum", [1, 1]))
        json.dumps(v)

    def test_adaylar(self):
        s = {"ben": "Garen", "yedek": ["Ahri", "Jinx", "Garen"], "takim": ["Jinx"], "rakipler": [], "aram": 450}
        sayfa = [90, 50, [1, 2, 3, 4, 5], [6, 7, 8], [9, 9, 9]]
        istat = {"aram": {"sampiyon": {"Ahri": {"n": 400, "g": 230, "dk": [1500, 6], "sayfa": [sayfa]}, "Garen": {"n": 400, "g": 190, "dk": [900, 6], "sayfa": []}}}}
        benim = [{"ben": {"sampiyon": "Garen", "kazandi": False}}] * 4
        with mock.patch.object(meta, "yukle", return_value=istat), mock.patch.object(oneri, "meta_sayfa", return_value={"ad": "x"}):
            a, g = aram.adaylar(s, benim, VERI)
            kargasa = aram.adaylar({**s, "aram": 2400}, [], VERI)
        self.assertEqual((a["anahtar"], a["sende"], g["anahtar"], g["sende"]), ("Ahri", False, "Garen", True))  # arkadaşın aldığı Jinx çıkar
        self.assertIn("ARAM'da %58 kazanıyor (400 maç)", a["iyi"])
        self.assertIn("Onunla 4 ARAM maçının 0 tanesini kazandın", g["kotu"])
        self.assertEqual((a["sayfalar"], kargasa[0]["sayfalar"]), ([{"ad": "x"}], []))  # Kargaşa'da rün yok


class IstemciSecimi(unittest.TestCase):
    def secim(self, harita=12, kart=lambda: [3, 1], hamle=True, **sira):
        def istek(yontem, yol):
            return ("ChampSelect" if yol.endswith("gameflow-phase") else {"gameData": {"queue": {"id": 2400, "mapId": harita}}} if "gameflow" in yol else kart() if "subset" in yol else
                    [1, 2] if "pickable" in yol else {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 1, "assignedPosition": ""}], "theirTeam": [], "benchChampions": [{"championId": 2}],
                                                      "actions": [[{"id": 1, "actorCellId": 0, "type": "pick", "completed": not hamle, "championId": 0}]]})
        with mock.patch.object(istemci, "_istek", istek):
            s = istemci.secim()
        return s["aram"], s["yedek"]

    def test_yedekler_ve_kartlar(self):
        def yok():
            raise lolkoc.Hata("404")
        self.assertEqual(self.secim(), (2400, [2, 3, 1]))
        self.assertEqual(self.secim(hamle=False), (2400, [2]))  # kart seçildi
        self.assertEqual(self.secim(kart=yok), (2400, [2]))
        self.assertEqual(self.secim(harita=11), (0, []))


class UstVeri(unittest.TestCase):
    def ham(self, no, yama="16.24.1"):
        kisi = lambda i: {"puuid": f"p{no}{i}", "championId": i + 1, "teamPosition": "", "win": i < 5, "summoner1Id": 32, "summoner2Id": 4, "totalDamageDealtToChampions": 10000 * (i + 1), "deaths": 6,
                          **{f"item{j}": 0 for j in range(7)}, "perks": {"statPerks": {"offense": 1, "flex": 1, "defense": 1}, "styles": [{"style": 1, "selections": [{"perk": 2}] * 4}, {"style": 3, "selections": [{"perk": 4}] * 2}]}}
        return {"metadata": {"matchId": f"SG2_{no}"}, "info": {"queueId": 450, "gameDuration": 1200, "gameVersion": yama, "teams": [], "participants": [kisi(i) for i in range(10)]}}

    def test_ayikla_ve_ozetle(self):
        m = meta.ayikla(self.ham(1), 450)
        self.assertEqual((m["h"][1], m["k"][0][1], m["sure"]), ([20000, 6], "", 20))
        self.assertIsNone(meta.ayikla(self.ham(1)))  # dereceli toplamaya karışmaz
        v = meta.aram_ozetle([m] * 30, NO, {})
        self.assertEqual((v["Ahri"]["n"], v["Ahri"]["g"], v["Ahri"]["dk"], len(v)), (30, 30, [976, 6.0], 10))
        self.assertNotIn("rakip", v["Ahri"])
        sampiyon = {k: {"n": 100, "dk": [1000, 6]} for k in SAMPIYON}
        h = meta.aram_hatalari([{**m, "e": [["ilk"], *[[]] * 9]}, m], NO, sampiyon)
        self.assertEqual((h["ilk"], h["hasar"]), ([1, 1, 9, 4], [8, 8, 12, 2]))  # beklenen 55 bin, eşik 44 bin

    def test_aram_ayri_toplanir_ve_ayri_yenilenir(self):
        yollar = []
        def istek(yol, anahtar, bolge):
            yollar.append((bolge, yol))
            if "leagues" in yol:
                return {"entries": [{"puuid": f"{bolge}x"}] if "challenger" in yol else []}
            if "/ids" in yol:
                return ["SG2_1"] if "queue=450" in yol and "seax" in yol else []
            return self.ham(1) if yol.endswith("SG2_1") else {}
        with tempfile.TemporaryDirectory() as t, mock.patch.dict("os.environ", RIOT_API_KEY="RGAPI-x"), mock.patch.object(meta, "ARALIK", 0), mock.patch.object(meta, "CIZELGE_PAYI", 0), \
                mock.patch.object(meta, "HAM", Path(t) / "ham"), mock.patch.object(meta, "ARAM_HAM", Path(t) / "aram"), mock.patch.object(meta, "OZET", Path(t) / "meta.json"), mock.patch.object(lolkoc, "KOD", Path(t)), \
                mock.patch.object(lolkoc, "istek", istek), mock.patch.object(oneri, "oyun_verisi", return_value=VERI), mock.patch.object(oneri, "_al", return_value={"data": {}}), mock.patch("builtins.print"):
            with mock.patch.object(meta, "YERLER", ()), mock.patch.object(meta, "ARAM_YERI", ("sg2", "sea")):
                istek_ = lambda yol, anahtar, bolge: {"entries": [{"puuid": p} for p in ("seax", *"abcdefgh")]} if "challenger" in yol else istek(yol, anahtar, bolge)
                with mock.patch.object(lolkoc, "istek", istek_):
                    meta.topla(1)
            self.assertFalse(meta.HAM.exists())
            self.assertNotIn("puuid", meta.ARAM_HAM.read_text())
            sira = [y.split("/")[6] for _, y in yollar if "/ids" in y]
            i = sira.index("seax")
            self.assertEqual((len(sira), [p[:2] for p in sira[i + 1:i + 3]]), (11, ["p1", "p1"]))  # ARAM oynayanlar bulununca sıra önce onlarda
            self.assertTrue(all(b == "sea" for b, y in yollar if "/match/" in y))
            meta.OZET.write_text(json.dumps({"yama": "16.24", "mac": 50, "tarih": "2026-01-01", "roller": {"TOP": {}}}), encoding="utf-8")
            meta.ozet()  # Sihirdar Vadisi için yeni maç yok
            v = meta.yukle()
            self.assertEqual((v["mac"], v["roller"], v["aram"]["mac"], v["aram"]["yama"]), (50, {"TOP": {}}, 1, "16.24"))
            meta.HAM.write_text(json.dumps({"id": "x", "yama": "16.25", "k": [[1, "TOP", i < 5, [1, 2], [3, 4], [5]] for i in range(10)]}) + "\n", encoding="utf-8")
            meta.ozet()
            self.assertEqual((meta.yukle()["yama"], meta.yukle()["aram"]["mac"]), ("16.25", 1))  # ARAM özeti kaybolmaz


if __name__ == "__main__":
    unittest.main()
