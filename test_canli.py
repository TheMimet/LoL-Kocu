import unittest
import urllib.error
from unittest import mock

import canli
import uygulama


def kisi(i, **ek):
    return {"puuid": f"p{i}", "riotId": f"o{i}#T1", "teamId": 100 if i < 5 else 200, "championId": i, "spell1Id": 4, "spell2Id": 14,
            "perks": {"perkIds": [8010], "perkStyle": 8000, "perkSubStyle": 8100}, **ek}


class Canli(unittest.TestCase):
    def setUp(self):
        self.yollar, self.basladi = [], True
        canli.SON.clear()
        self.addCleanup(canli.SON.clear)
        for hedef, ad, deger in ((canli.lolkoc, "ayarlar", lambda: {"RIOT_ID": "o0#T1", "RIOT_API_KEY": "x"}), (canli.lolkoc, "yukle", lambda *_: []),
                                 (canli.lolkoc, "oyuncu_bul", lambda *_: ("o0#T1", "p0", "europe", "euw1")), (canli.lolkoc, "istek", self.riot)):
            y = mock.patch.object(hedef, ad, deger)
            y.start()
            self.addCleanup(y.stop)

    def riot(self, yol, anahtar, bolge="europe"):
        self.yollar.append(yol)
        if "/spectator/" in yol and self.basladi:
            return {"gameId": 7, "mapId": 11, "gameQueueConfigId": 420, "participants": [kisi(i) for i in range(9)] + [kisi(9, puuid=None, riotId="Gizli#X")]}
        if "/league/" in yol:
            sira = lambda ad, lp: {"queueType": ad, "tier": "GOLD", "rank": "II", "leaguePoints": lp, "wins": 6, "losses": 4}
            return {"p2": [sira("RANKED_FLEX_SR", 20), sira("RANKED_SOLO_5x5", 70)], "p3": [sira("RANKED_FLEX_SR", 20)]}.get(yol.rsplit("/", 1)[1], [])
        raise urllib.error.HTTPError(yol, 404, "yok", {}, None)

    def simdi(self, evre):
        with mock.patch.object(canli.istemci, "evre", lambda: evre):
            return canli.simdi()

    def test_mac_yoksa_riota_sorulmaz(self):
        self.assertIsNone(self.simdi("Lobby"))
        self.assertEqual(self.yollar, [])

    def test_bekler_sonra_bir_kez_sorar(self):
        self.basladi = False
        self.assertEqual(self.simdi("GameStart"), {"bekle": True})
        self.basladi = True
        m = self.simdi("InProgress")
        n = len(self.yollar)
        self.assertEqual(self.simdi("InProgress"), m)
        self.assertEqual(len(self.yollar), n)
        self.assertEqual([k["ben"] for k in m["kisiler"]].count(True), 1)
        self.assertEqual((m["kisiler"][1]["lig"], m["kisiler"][1]["ustalik"]["puan"]), ({"solo": None, "esnek": None}, 0))
        self.assertEqual([m["kisiler"][2]["lig"][s]["lp"] for s in ("solo", "esnek")], [70, 20])
        self.assertIsNone(m["kisiler"][3]["lig"]["solo"])  # yalnız Esnek oynayan, Tek/Çift'te derecesiz görünür
        self.assertIsNone(self.simdi("EndOfGame"))
        self.assertEqual(canli.SON, {})

    def test_gizli_oyuncu_aranmaz(self):
        g = self.simdi("InProgress")["kisiler"][9]
        self.assertEqual((g["kimlik"], g["lig"], g["ustalik"]), ("", None, None))
        self.assertFalse([y for y in self.yollar if "None" in y])

    def test_arkadas_karnesi(self):
        def mac(kazandi, ben, o, takim=100):
            b = {"ad": "o0", "etiket": "T1", "takim": 100, "sampiyon": ben, "kazandi": kazandi}
            return {"ben": b, "mac": {"oyuncular": [b, {"ad": "O1", "etiket": "t1", "takim": takim, "sampiyon": o}]}}
        t = canli.tanisik("o1#T1", [mac(True, "Shen", "Ahri"), mac(True, "Shen", "Ahri"), mac(False, "Shen", "Jinx"), mac(True, "Shen", "Ahri", 200)])
        self.assertEqual((t["ayni"], t["karsi"]), ([2, 3], [1, 1]))
        adlar = {"shen": ("Shen", "Shen"), "ahri": ("Ahri", "Ahri"), "jinx": ("Jinx", "Jinx")}
        self.assertEqual(uygulama.ikili_sec(t["ikili"], "Shen", "Jinx", adlar), {"ad": "Shen + Jinx", "g": 0, "n": 1, "simdi": True})
        self.assertEqual(uygulama.ikili_sec(t["ikili"], "Shen", "Lux", adlar), {"ad": "Shen + Ahri", "g": 2, "n": 2, "simdi": False})
        self.assertIsNone(uygulama.ikili_sec([], "Shen", "Lux", adlar))

    def test_carp_tasiyan_ormanci(self):
        r = canli.rolleri_bul([("Shen", [4, 12]), ("Malphite", [11, 4]), ("Ahri", [4, 14]), ("Jinx", [4, 7]), ("Thresh", [4, 14])])
        self.assertEqual(r, ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"])
