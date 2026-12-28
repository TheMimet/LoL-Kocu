"""Riot API biçiminde uydurma bir maçla zaman çizelgesi analizini doğrular: py -m unittest"""
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import lolkoc

ROLLER = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"]


def ham_oyuncu(i):
    return {"participantId": i + 1, "riotIdGameName": f"o{i}", "riotIdTagline": "T1", "championName": f"S{i}",
            "teamId": 100 if i < 5 else 200, "teamPosition": ROLLER[i % 5], "kills": 2, "deaths": 4, "assists": 3,
            "totalMinionsKilled": 200, "neutralMinionsKilled": 10, "visionScore": 30, "visionWardsBoughtInGame": 2,
            "goldEarned": 12000, "totalDamageDealtToChampions": 20000, "totalTimeSpentDead": 90, "win": i < 5}


def kesim(sn, kurban, katil, yardim=(), xy=(5000, 5000)):
    return {"type": "CHAMPION_KILL", "timestamp": sn * 1000, "victimId": kurban, "killerId": katil,
            "assistingParticipantIds": list(yardim), "position": {"x": xy[0], "y": xy[1]}}


def mac_kur(olaylar):
    # Oyuncu 1'in (üst) altını her dakika rakibi 6'dan 50 geride
    kareler = [{"events": [], "participantFrames": {
        str(p): {"totalGold": 400 * dk - (50 * dk if p == 1 else 0), "xp": 0, "minionsKilled": 0,
                 "jungleMinionsKilled": 0} for p in range(1, 11)}} for dk in range(31)]
    kareler[0]["events"] = olaylar
    mac = {"metadata": {"matchId": "EUW1_1"}, "info": {"gameStartTimestamp": 0, "gameDuration": 1800,
           "participants": [ham_oyuncu(i) for i in range(10)]}}
    return lolkoc.api_mac(mac, {"info": {"frames": kareler}})


class Analiz(unittest.TestCase):
    def test_olum_siniflari_ve_bedel(self):
        mac = mac_kur([
            kesim(200, 1, 6, [7]),                               # ormancı 14. dk öncesi -> gank
            kesim(600, 1, 6, xy=(12000, 12000)),                 # tek rakip, rakip saha -> 1v1
            {"type": "BUILDING_KILL", "timestamp": 640000, "teamId": 100, "buildingType": "TOWER_BUILDING", "position": {"x": 11000, "y": 11000}},
            kesim(1200, 1, 8, [9]),                              # yalnız yakalanma
            {"type": "ELITE_MONSTER_KILL", "timestamp": 1230000, "killerTeamId": 200, "monsterType": "DRAGON"},
            kesim(1500, 1, 8, [9]), kesim(1505, 2, 8), kesim(1508, 7, 3),  # takım savaşı
            {"type": "ELITE_MONSTER_KILL", "timestamp": 1510000, "killerTeamId": 100, "monsterType": "DRAGON"},
            kesim(1700, 1, 0)])                                  # şampiyon değil
        r = lolkoc.incele(mac, mac["oyuncular"][0])
        self.assertEqual([o["tur"] for o in r["olumler"]],
                         ["gank", "1v1", "yalnız yakalanma", "takım savaşı", "kule/orman"])
        self.assertEqual([o["bedel"] for o in r["olumler"]], [[], ["kule"], ["ejder"], [], []])
        self.assertEqual([o["derin"] for o in r["olumler"]], [False, True, False, False, False])
        self.assertEqual(r["olumler"][0]["zaman"], "3:20")
        self.assertEqual(r["fark15"][0], -750)
        self.assertIn("erken", r["hata"])
        self.assertIn("bedel", r["hata"])
        self.assertNotIn("gank", r["hata"])

    def test_kirmizi_takim_yarisi_ters(self):
        mac = mac_kur([kesim(1200, 6, 1, xy=(2000, 2000))])
        self.assertTrue(lolkoc.incele(mac, mac["oyuncular"][5])["olumler"][0]["derin"])


class Dovus(unittest.TestCase):
    def anlar(self, *olay, cs=0, yer=(1500, 12000), ben=0):
        mac = mac_kur(sorted(olay, key=lambda e: e["timestamp"]))
        mac["yerler"] = [{str(p): [*(yer if p == ben + 1 else (7000, 7000)), 0] for p in range(1, 11)} for _ in mac["kareler"]]
        for dk, k in enumerate(mac["kareler"]):
            k[str(ben + 1)][1:] = [lolkoc.SEVIYE[10], cs * dk]
        r = lolkoc.incele(mac, mac["oyuncular"][ben])
        return r["dovus"], r["hata"].get("kacan")

    def test_minyondayken_kacan_savas(self):
        kayip = [kesim(1210 + i, k, 6, xy=(7000, 7000)) for i, k in enumerate((2, 3, 4))]
        (x,), hata = self.anlar(*kayip, cs=9)
        self.assertEqual((x["durum"], x["yer"], x["cs"], x["alinan"], x["olen"], hata), ("minyon", "üst koridor", 9, 0, 3, "1 kez (20:10)"))
        self.assertEqual([(L[0]["durum"], h) for L, h in (self.anlar(*kayip, cs=2), self.anlar(*kayip, cs=9, yer=(7500, 7500)))], [("uzak", None), ("yakin", None)])
        (x,), hata = self.anlar(*(kesim(1210 + i, k, 2, xy=(7000, 7000)) for i, k in enumerate((6, 7, 8))), cs=9)  # takımı onsuz kazandı
        self.assertEqual((x["durum"], hata), ("minyon", None))
        self.assertEqual(self.anlar(kesim(1175, 1, 6), *kayip, cs=9)[0][0]["durum"], "olu")

    def test_pes_pese_olumler_tek_savas(self):
        agir = [kesim(sn, k, 6, xy=(7000, 7000)) for sn, k in ((1210, 2), (1237, 3), (1246, 4))]
        L, hata = self.anlar(*agir, cs=9)
        self.assertEqual(([(x["zaman"], x["olen"]) for x in L], hata), ([("20:10", 3)], "1 kez (20:10)"))
        self.assertEqual(self.anlar(kesim(1210, 2, 6, xy=(7000, 7000)), *agir[2:], cs=9)[0], [])  # arada 36 saniye
        self.assertEqual(self.anlar(*agir, cs=9, yer=(1000, 1000))[0][0]["durum"], "uzak")  # üssündeyken CS toplanmaz

    def test_katilinan_savas(self):
        ucu = lambda *k: [kesim(1210 + 2 * i, *x, xy=(7000, 7000)) for i, x in enumerate(k)]
        self.assertEqual([self.anlar(*ucu(*k))[0][0]["durum"] for k in (((1, 6), (2, 6), (7, 3)), ((2, 6), (1, 6), (7, 3)))], ["ilk", "oldu"])
        x = self.anlar(*ucu((6, 2, [1]), (7, 1), (2, 8)))[0][0]
        self.assertEqual((x["durum"], x["pay"], x["hasar"]), ("girdi", 2, None))
        vuran = [{**e, "victimDamageReceived": [{"participantId": 1}]} for e in ucu((6, 2), (7, 2), (2, 8))]
        self.assertEqual(self.anlar(*vuran)[0][0]["durum"], "girdi")  # vurdu ama öldürmelerde payı yok

    def test_konumsuz_eski_kayit(self):
        mac = mac_kur([kesim(1210 + i, k, 6) for i, k in enumerate((2, 3, 4))])
        self.assertEqual([x["durum"] for x in lolkoc.incele(mac, mac["oyuncular"][0])["dovus"]], ["belirsiz"])


class Hedef(unittest.TestCase):
    def test_son_maclardan_ve_rolden(self):
        def cift(rol, *hata, kazandi=False):
            return {"ben": {"rol": rol, "kazandi": kazandi}, "hata": dict.fromkeys(hata, "")}, {"ben": {"rol": rol, "kazandi": not kazandi}, "hata": {}}
        yeni, eski = [cift("JUNGLE", "kacan")] * 30, [cift("JUNGLE", "olum")] * 60
        o, L, yalniz = lolkoc.hedef_sec(yeni + eski, "JUNGLE")
        self.assertEqual((o[0], len(L), yalniz), ("kacan", 30, True))  # eski hata sayılmaz
        self.assertEqual(lolkoc.hedef_sec([cift("TOP", "cs")] * 7 + yeni, "TOP")[1:][1], False)
        self.assertIsNone(lolkoc.hedef_sec([], "TOP")[0])


class Eksik(unittest.TestCase):
    def test_canlanma(self):
        self.assertEqual((lolkoc.canlanma(1, 5), lolkoc.canlanma(18, 14), lolkoc.canlanma(18, 60)), (10, 52.5, 78.75))
        self.assertEqual((lolkoc.seviye(0), lolkoc.seviye(280), lolkoc.seviye(99999)), (1, 2, 18))

    def test_takim_eksikken_yeni_dovus(self):
        def olen(*olay, seviye=11):
            mac = mac_kur(sorted(olay, key=lambda e: e["timestamp"]))
            for kare in mac["kareler"]:
                for v in kare.values():
                    v[1] = lolkoc.SEVIYE[seviye - 1]
            r = lolkoc.incele(mac, mac["oyuncular"][0])
            return [o["eksik"] for o in r["olumler"]], "eksik" in r["hata"]
        self.assertEqual(olen(kesim(1200, 2, 6), kesim(1220, 1, 6)), ([[2]], True))
        self.assertEqual(olen(kesim(1200, 2, 6), kesim(1210, 1, 6)), ([[]], False))  # aynı dövüş
        self.assertEqual(olen(kesim(1200, 2, 6), kesim(1245, 1, 6)), ([[]], False))  # arkadaşı dönmüş
        self.assertEqual(olen(kesim(1200, 2, 6), kesim(1202, 7, 3), kesim(1220, 1, 6)), ([[]], False))  # sayılar eşit
        self.assertEqual(olen(kesim(780, 2, 6), kesim(800, 1, 6)), ([[]], False))  # koridor evresi
        self.assertEqual(olen(kesim(1200, 2, 6), kesim(1220, 1, 6, xy=(1000, 1000))), ([[]], False))  # kendi üssünü savunuyor


class Acilis(unittest.TestCase):
    """Dövüşte herkesten önce ölmek"""
    def olc(self, *olay, kim=0):
        mac = mac_kur(sorted(olay, key=lambda e: e["timestamp"]))
        r = lolkoc.incele(mac, mac["oyuncular"][kim])
        return [o["acilis"] for o in r["olumler"]], r["hata"].get("acilis")

    def test_ilk_olen_ve_skor(self):
        dovus = lambda sn: [kesim(sn, 1, 6), kesim(sn + 10, 2, 6), kesim(sn + 20, 7, 3)]
        self.assertEqual(self.olc(*dovus(1000)), ([(1, 2)], None))  # tek dövüş hata sayılmaz
        self.assertEqual(self.olc(*dovus(1000), *dovus(1300)), ([(1, 2)] * 2, "2 kez (16:40, 21:40)"))
        self.assertEqual(self.olc(*dovus(1000), *dovus(1300), kim=1), ([None] * 2, None))  # ikinci ölen
        self.assertEqual(self.olc(kesim(1000, 6, 1), kesim(1005, 7, 1), kesim(1010, 2, 8), kim=5)[0], [(1, 2)])  # kırmızı takımdan bakınca

    def test_sayilmayanlar(self):
        self.assertEqual(self.olc(kesim(1000, 1, 6), kesim(1010, 2, 6))[0], [None])  # iki ölüm takım dövüşü değil
        self.assertEqual(self.olc(kesim(800, 1, 6), kesim(805, 2, 6), kesim(810, 7, 3))[0], [None])  # koridor evresi
        self.assertEqual(self.olc(kesim(1000, 7, 1), kesim(1005, 1, 6), kesim(1010, 2, 6))[0], [None])  # önce rakip öldü
        self.assertEqual(self.olc(kesim(1000, 1, 6), kesim(1016, 2, 6), kesim(1020, 7, 3))[0], [None])  # 15 saniyeden sonra yeni dövüş
        for us in ((1000, 1000), (14000, 14000)):
            self.assertEqual(self.olc(*(kesim(1000 + i, k, 6, xy=us) for i, k in enumerate((1, 2, 3))))[0], [None])

    def test_haritanin_baska_yeri_ayri_dovus(self):
        uzakta = kesim(1000, 1, 6, xy=(1500, 12000))  # üstte tek başına ölüyor, dövüş altta
        self.assertEqual(self.olc(uzakta, *(kesim(1003 + i, k, 8, xy=(9800, 4400)) for i, k in enumerate((2, 3, 4))))[0], [None])
        self.assertEqual(self.olc(uzakta, *(kesim(1003 + i, k, 8, xy=(9800, 4400)) for i, k in enumerate((2, 3, 4))), kim=1)[0], [(0, 3)])

    def test_yan_yana_iki_dovus_ayrilir(self):
        ust = [kesim(1000, 1, 6, xy=(5000, 9000)), kesim(1002, 6, 2, xy=(5000, 9000))]
        yan = lambda katil: [kesim(1003, 3, katil, xy=(8500, 9000)), kesim(1004, 8, 4, xy=(8500, 9000))]  # 3500 birim ötede
        self.assertEqual(self.olc(*ust, *yan(9))[0], [None])  # ortak oyuncu yok: iki ayrı ikişer ölüm
        self.assertEqual(self.olc(*ust, *yan(6))[0], [(2, 2)])  # 6 iki yerde de var: aynı dövüş

    def test_iki_grubu_baglayan_olum_birlestirir(self):
        # İlk iki ölüm birbirinden uzak; ortadaki üçüncü ölüm ikisini aynı dövüşte birleştirir, ilk ölen 1 numaradır
        olay = [kesim(1000, 1, 6, xy=(4000, 9000)), kesim(1001, 7, 3, xy=(8000, 9000)), kesim(1005, 2, 6, xy=(6000, 9000))]
        self.assertEqual(self.olc(*olay)[0], [(1, 2)])
        self.assertEqual(self.olc(*olay, kim=6)[0], [None])


class Harita(unittest.TestCase):
    def test_bolgeler_iki_takimda_ayni(self):
        for yer, ad in (((1000, 1000), "kendi üssün"), ((14000, 14000), "rakip üs"), ((1500, 9000), "üst koridor"), ((9000, 1200), "alt koridor"),
                        ((7400, 7400), "orta koridor"), ((9866, 4414), "nehir"), ((5007, 10471), "nehir"),
                        ((3800, 7900), "kendi ormanın"), ((11100, 7000), "rakip orman")):
            self.assertEqual(lolkoc.bolge(*lolkoc.cevir(*yer, 100)), ad)
        # Kırmızı takımda üs yer değiştirir, koridor ve nehir değiştirmez
        for yer, ad in (((14000, 14000), "kendi üssün"), ((1500, 9000), "üst koridor"), ((9866, 4414), "nehir"), ((11100, 7000), "kendi ormanın")):
            self.assertEqual(lolkoc.bolge(*lolkoc.cevir(*yer, 200)), ad)
        self.assertEqual({"nehir", "üst koridor", "rakip orman"} - set(lolkoc.BOLGE_COZUM), set())


class MacNotu(unittest.TestCase):
    def test_esit_rakip_bes_alir_iyi_oynayan_yukselir(self):
        mac = mac_kur([])
        self.assertEqual(set(lolkoc.mac_notlari(mac).values()), {5.0})
        mac["oyuncular"][0].update(o=10, d=1, hasar=40000)
        n = lolkoc.mac_notlari(mac)
        self.assertGreater(n[0], 6)
        self.assertLess(n[5], 5)  # yalnız kendi rolündeki rakibi düşer
        self.assertAlmostEqual(n[1], 5, delta=0.7)
        mac["oyuncular"][5]["rol"] = ""
        self.assertNotIn(0, lolkoc.mac_notlari(mac))

    def test_takim_ozeti_kuleyi_yikan_takima_yazar(self):
        t = lolkoc.takim_ozeti(mac_kur([{"type": "BUILDING_KILL", "timestamp": 1, "teamId": 100, "buildingType": "TOWER_BUILDING"},
                                        {"type": "ELITE_MONSTER_KILL", "timestamp": 1, "killerTeamId": 100, "monsterType": "DRAGON"}]))
        self.assertEqual((t[200]["kule"], t[100]["kule"], t[100]["ejder"], t[100]["oldurme"]), (1, 0, 1, 10))

    def test_alisveris_ve_yetenek_sirasi(self):
        al = lambda t, i: {"type": "ITEM_PURCHASED", "timestamp": t * 60000, "participantId": 1, "itemId": i}
        y = lambda s, **k: {"type": "SKILL_LEVEL_UP", "timestamp": 0, "participantId": 1, "skillSlot": s, **k}
        mac = mac_kur([al(0, 1054), al(5, 1001), {"type": "ITEM_UNDO", "timestamp": 1, "participantId": 1, "beforeId": 1001, "afterId": 0},
                       al(6, 3111), y(1), y(3), y(4, levelUpType="EVOLVE"), y(4)])
        self.assertEqual((mac["alisveris"], mac["yetenek"]), ({"1": [[0, 1054], [6, 3111]]}, {"1": "QER"}))


class Donum(unittest.TestCase):
    def test_en_buyuk_degisim_ve_olanlar(self):
        # pid 1-5 mavi, 6-10 kırmızı; 10-13. dakikada kırmızı 3000 altın kazanır
        kareler = [{str(p): [1000 + (600 if p > 5 and i >= 12 else 0), 0, 0] for p in range(1, 11)} for i in range(20)]
        olay = lambda dk, tur, **k: {"timestamp": dk * 60000, "type": tur, **k}
        mac = {"oyuncular": [{"pid": p, "takim": 100 if p <= 5 else 200} for p in range(1, 11)], "kareler": kareler,
               "olaylar": [olay(11, "CHAMPION_KILL", victimId=1), olay(11, "ELITE_MONSTER_KILL", killerTeamId=200, monsterType="DRAGON"),
                           olay(11.5, "BUILDING_KILL", teamId=100, buildingType="TOWER_BUILDING"), olay(3, "CHAMPION_KILL", victimId=7)]}
        d, = lolkoc.donum(mac, 100)
        self.assertEqual((d["altin"], d["olum"], d["kesim"], d["biz"], d["rakip"]), (-3000, [1], 0, [], ["ejder", "kule"]))
        self.assertTrue(d["dk"] <= 11 < d["son"])
        d, = lolkoc.donum(mac, 200)
        self.assertEqual((d["altin"], d["kesim"], d["biz"]), (3000, 1, ["ejder", "kule"]))
        self.assertEqual(lolkoc.donum({**mac, "kareler": kareler[:2]}, 100), [])


class Oncelik(unittest.TestCase):
    def test_sik_ama_etkisiz_hata_one_cikmaz(self):
        k = lambda kazandi, *hata: {"ben": {"kazandi": kazandi}, "hata": dict.fromkeys(hata, "")}
        # totem hep eksik ama sonuçla ilgisiz; "bedel" daha seyrek ama hep kaybettiriyor
        r = [(k(False, "kontrol", "bedel"), k(True, "kontrol"))] * 8 + [(k(True, "kontrol"), k(False, "bedel"))] * 8 + [(k(True), k(False))] * 4
        o = lolkoc.oncelikler(r)
        self.assertEqual([x[0] for x in o], ["bedel"])
        self.assertEqual(o[0][1:3], (8, 8))
        self.assertEqual(o[0][3], 0)

    def test_az_macta_kesin_konusmaz(self):
        k = lambda kazandi, *hata: {"ben": {"kazandi": kazandi}, "hata": dict.fromkeys(hata, "")}
        self.assertEqual(lolkoc.oncelikler([(k(False, "olum"), k(True))]), [])
        self.assertEqual(lolkoc.oncelikler([]), [])


class Gelisim(unittest.TestCase):
    def test_yon(self):
        r = lambda *var: [({"hata": {"1v1": ""} if v else {}}, None) for v in var]
        self.assertIsNone(lolkoc.gelisim(r(*[1] * 19), "1v1"))
        self.assertEqual(lolkoc.gelisim(r(*[0] * 10, *[1] * 10), "1v1"), (0, 10, "azalıyor"))
        self.assertEqual(lolkoc.gelisim(r(*[1] * 10, *[0] * 10), "1v1"), (10, 0, "artıyor"))
        self.assertEqual(lolkoc.gelisim(r(*[1] * 5, *[0] * 5, *[1] * 4, *[0] * 6), "1v1")[2], "aynı")


class OyuncuArama(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        kok = Path(gecici.name)
        (kok / ".env").write_text("RIOT_ID=o0#T1\nRIOT_API_KEY=x\n", encoding="utf-8")
        for ad, deger in (("KOK", kok), ("VERI", kok / "veri")):
            y = mock.patch.object(lolkoc, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        self.istekler, self.lp, self.kuyruk = [], 51, 420

    def riot(self, yol, anahtar, bolge="europe"):
        """Riot API taklidi: 'yeniad#KR' oyuncusu, maçta eski adıyla (o3) görünüyor."""
        self.istekler.append((bolge, yol))
        if "by-riot-id" in yol:
            if "/yok/" in yol:
                raise urllib.error.HTTPError(yol, 404, "", {}, None)
            return {"puuid": "P3", "gameName": "YeniAd", "tagLine": "KR"}
        if "/region/" in yol:
            return {"region": "kr"}
        if "/summoner/" in yol:
            return {"profileIconId": 7, "summonerLevel": 30}
        if "/league/" in yol:
            return [{"queueType": "RANKED_SOLO_5x5", "tier": "GOLD", "rank": "III", "leaguePoints": self.lp, "wins": 1, "losses": 0}]
        if "/ids" in yol:
            return ["EUW1_1"]
        if yol.endswith("/timeline"):
            return {"info": {"frames": [{"events": [], "participantFrames": {
                str(p): {"totalGold": 0, "xp": 0, "minionsKilled": 0, "jungleMinionsKilled": 0} for p in range(1, 11)}}] * 31}}
        return {"metadata": {"matchId": "EUW1_1"}, "info": {"gameStartTimestamp": 0, "gameDuration": 1800, "mapId": 11, "queueId": self.kuyruk,
                "participants": [dict(ham_oyuncu(i), puuid=f"P{i}") for i in range(10)]}}

    def test_baska_oyuncu_aranir(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            self.assertEqual(lolkoc.api_topla(20, " yeniad#kr "), 1)
            self.assertEqual(lolkoc.api_topla(20, "yeniad#kr"), 0)
        self.assertEqual({b for b, y in self.istekler if "/match/" in y}, {"asia"})
        self.assertEqual(lolkoc.bilinenler()["yeniad#kr"]["kimlik"], "YeniAd#KR")
        self.assertEqual([r["ben"]["ad"] for r in lolkoc.yukle(9, "YENIAD#kr")], ["o3"])  # puuid ile
        self.assertEqual([r["ben"]["ad"] for r in lolkoc.yukle(9)], ["o0"])               # sahip etkilenmez
        self.assertEqual(lolkoc.yukle(9, "kimse#yok"), [])

    def test_lig_gecmisi_yalniz_degisince_buyur(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            for self.lp in (51, 51, 71):
                lolkoc.api_topla(20, "yeniad#kr")
        self.assertEqual([x[3] for x in lolkoc.lig_gecmisi("YeniAd#KR")["RANKED_SOLO_5x5"]], [51, 71])
        self.assertEqual({b for b, y in self.istekler if "/league/" in y}, {"kr"})
        self.assertLess(lolkoc.lig_puani("GOLD", "I", 99), lolkoc.lig_puani("PLATINUM", "IV", 0))
        self.assertLess(lolkoc.lig_puani("DIAMOND", "I", 99), lolkoc.lig_puani("MASTER", "I", 0))

    def test_baskasinin_ozel_maci_alinmaz(self):
        self.kuyruk = 0
        with mock.patch.object(lolkoc, "istek", self.riot):
            self.assertEqual(lolkoc.api_topla(20, "yeniad#kr"), 0)
            self.assertEqual(lolkoc.yukle(9, "yeniad#kr"), [])
            self.assertEqual(lolkoc.api_topla(20), 1)

    def test_aram_kaydedilir_ayri_okunur(self):
        def riot(yol, *a):
            if "queue=450" in yol:
                return ["EUW1_1", "EUW1_2"]
            if "/ids" in yol:
                return ["EUW1_1"]
            v = self.riot(yol, *a)
            if "/matches/EUW1_" in yol and not yol.endswith("/timeline"):
                v["metadata"]["matchId"] = yol.rsplit("/", 1)[1]
                v["info"].update(mapId=12, queueId=450)
            return v
        with mock.patch.object(lolkoc, "istek", riot):
            self.assertEqual(lolkoc.api_topla(20), 1)  # geçmişten tamamlanan ikinci ARAM yeni sayılmaz
        self.assertEqual((lolkoc.yukle(9), {m["id"] for m, _ in lolkoc.kayitlar(aram=True)}), ([], {"EUW1_1", "EUW1_2"}))

    def test_eski_bicimli_kayit_yenilenir(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            lolkoc.api_topla(20)
            dosya = lolkoc.VERI / "EUW1_1.json"
            dosya.write_text(dosya.read_text(encoding="utf-8").replace('"yetenek"', '"eski"'), encoding="utf-8")
            self.assertEqual(lolkoc.api_topla(20), 0)  # yeni maç sayılmaz
            self.assertIn('"yetenek"', dosya.read_text(encoding="utf-8"))

    def test_konumsuz_eski_mac_tamamlanir(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            lolkoc.api_topla(20)
            dosya = lolkoc.VERI / "EUW1_1.json"
            eski = dosya.read_text(encoding="utf-8").replace('"yerler"', '"eski"')
            dosya.write_text(eski, encoding="utf-8")
            riot = lambda yol, *a: (_ for _ in ()).throw(urllib.error.HTTPError(yol, 404, "", {}, None)) if yol.endswith("/timeline") else self.riot(yol, *a)
            with mock.patch.object(lolkoc, "istek", riot):
                self.assertEqual(lolkoc.api_topla(0), 0)
            self.assertEqual(dosya.read_text(encoding="utf-8"), eski)  # çizelge silinmişse eldeki kayıt kalır
            self.assertEqual(lolkoc.api_topla(0), 0)
            self.assertIn('"yerler"', dosya.read_text(encoding="utf-8"))

    def test_rozetler(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            lolkoc.api_topla(20)
        r = lolkoc.yukle(1)[0]
        r["ben"].update(d=0, hasar=99999, cs=0)
        r["fark15"] = [600]
        self.assertEqual(lolkoc.rozetler(r)[:3], ["Hiç ölmedin", "Koridoru kazandın", "En çok hasar"])
        self.assertNotIn("En çok CS", lolkoc.rozetler(r))

    def test_hatali_aramalar(self):
        with mock.patch.object(lolkoc, "istek", self.riot):
            for kimlik in ("etiketsiz", "a#", "#TR1", "a#b#c"):
                with self.assertRaisesRegex(lolkoc.Hata, "Ad#Etiket"):
                    lolkoc.api_topla(20, kimlik)
            with self.assertRaisesRegex(lolkoc.Hata, "bulunamadı"):
                lolkoc.api_topla(20, "yok#TR1")
        self.assertEqual(lolkoc.bilinenler(), {})

    def test_inceleme_kanitlari(self):
        h = lambda pid, slot, x, **k: {"participantId": pid, "name": f"S{pid - 1}", "spellSlot": slot, "basic": False, "type": "OTHER",
                                       "physicalDamage": x, "magicDamage": 0, "trueDamage": 0, **k}
        teke_tek = {**kesim(300, 1, 6), "victimDamageReceived": [h(6, 0, 900), h(6, 64, 300, basic=True), h(6, 0, 500, type="MINION")],
                    "victimDamageDealt": [h(1, 0, 100)]}
        ejder = {"type": "ELITE_MONSTER_KILL", "timestamp": 1200 * 1000, "monsterType": "DRAGON", "killerTeamId": 200, "position": {"x": 9800, "y": 4400}}
        mac = mac_kur([teke_tek, ejder])
        mac["yerler"] = [{str(p): [1500, 12000, 1500] if p == 1 else [9500, 4500, 0] for p in range(1, 11)} for _ in range(31)]
        for dk, k in enumerate(mac["kareler"]):
            k["1"][2] = k["6"][2] = 7 * dk
        ben = mac["oyuncular"][0]
        a, b = lolkoc.inceleme(mac, ben, lolkoc.olumler(mac, ben))
        self.assertEqual((a["zaman"], a["tur"], a["baslik"]), ("5:00", "mekanik", "Başa baş bire biri kaybettin"))
        kanit = " ".join(a["kanit"])
        for x in ("1.200 hasar aldın, 100 verdin", "S5 Q (%75)", "1.500 altın", "karşılık veremedin"):
            self.assertIn(x, kanit)
        self.assertEqual((b["zaman"], b["tur"], b["kanit"][0][:20]), ("20:00", "makro", "4 takım arkadaşın he"))
        self.assertEqual(lolkoc.en_cok_hasar(mac, ben)[0], ["S5", "Q", 900])

    def test_mac_lp_yalniz_emin_olunca_yazar(self):
        mac = lambda id, bitis, kazandi, kuyruk=420: {"id": id, "tarih": bitis - 1800, "dk": 30, "ben": {"kazandi": kazandi}, "mac": {"kuyruk": kuyruk}}
        solo = [[1000, "GOLD", "IV", 90, 5, 5], [5000, "GOLD", "III", 10, 6, 5], [9000, "GOLD", "IV", 85, 6, 6],
                [20000, "GOLD", "III", 25, 8, 6]]
        maclar = [mac("a", 4900, True), mac("b", 8900, False), mac("esnek", 4800, True, 440),
                  mac("c", 12000, True), mac("d", 16000, True)]
        self.assertEqual(lolkoc.mac_lp(maclar, {"RANKED_SOLO_5x5": solo}), {"a": 20, "b": -25})
        self.assertEqual(lolkoc.mac_lp([mac("a", 4900, False)], {"RANKED_SOLO_5x5": solo}), {})


if __name__ == "__main__":
    unittest.main()
