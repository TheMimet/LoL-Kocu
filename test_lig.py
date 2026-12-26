"""Lig hatalarının sayılması ve oyuncuyla kıyası"""
import unittest
from unittest import mock

import lig
import lolkoc
from test_lolkoc import kesim, mac_kur


class Lig(unittest.TestCase):
    def test_hatalar(self):
        mac = mac_kur([kesim(200, 1, 6), kesim(400, 1, 6), kesim(1600, 1, 6)])
        h = lig.hatalar(lolkoc.incele(mac, mac["oyuncular"][0]))
        self.assertTrue({"erken", "ilk", "1v1", "tekrar", "gec"} <= h)
        self.assertEqual(lig.hatalar(lolkoc.incele(mac, mac["oyuncular"][5])) & {"erken", "ilk", "1v1", "tekrar", "gec"}, set())

    def test_harita(self):
        mac = mac_kur([kesim(300, 6, 2), {**kesim(400, 8, 3), "assistingParticipantIds": [2]}, kesim(500, 7, 2), kesim(1000, 6, 2)])
        orman = next(p for p in mac["oyuncular"] if p["pid"] == 2)
        self.assertEqual((orman["rol"], lig.harita(mac, orman)), ("JUNGLE", 2))  # rakip ormancı ve 15. dakikadan sonrası sayılmaz
        self.assertNotIn("harita", lig.hatalar(lolkoc.incele(mac, orman)))
        self.assertIn("harita", lig.hatalar(lolkoc.incele(mac_kur([]), orman)))
        self.assertNotIn("harita", lig.hatalar(lolkoc.incele(mac_kur([]), mac["oyuncular"][0])))  # üst koridorda aranmaz

    def test_ozet_ve_sayfa(self):
        mac = mac_kur([kesim(200, 6, 1), kesim(400, 6, 1), kesim(1600, 6, 1)])  # kaybeden üst oyuncusu üç kez ölür
        temiz = mac_kur([])
        veri = {"tarih": "2026-01-01", "ligler": lig.ozetle([("GOLD", mac)] * 120 + [("PLATINUM", temiz)] * 120)}
        ust = veri["ligler"]["GOLD"]["roller"]["TOP"]
        self.assertEqual((ust["n"], ust["g"], ust["hata"]["ilk"], veri["ligler"]["IRON"]["mac"]), (240, 120, [120, 0], 0))
        with mock.patch.object(lig, "yukle", return_value=veri):
            v = lig.sayfa([lolkoc.incele(mac, mac["oyuncular"][5])] * 2, "TOP", "GOLD")
            self.assertEqual(lig.sayfa([], "")["benimMac"], 0)
        self.assertEqual([*v["ligler"]], ["GOLD", "PLATINUM"])  # maçı olmayan lig gösterilmez
        g = v["ligler"]["GOLD"]
        ilk = next(x for x in g["liste"] if x["kod"] == "ilk")
        self.assertEqual((ilk["kaybeden"], ilk["kazanan"], ilk["var"], ilk["yok"], ilk["ust"], v["benim"]["ilk"]), (1, 0, 0, 1, 0, 2))
        self.assertIn("ilk", [x["kod"] for x in g["fark"]])
        self.assertEqual(g["ust"], "PLATINUM")

    def test_asamalar(self):
        mac = mac_kur([kesim(200, 6, 1), kesim(1000, 6, 1)])  # 1 numara iki kez öldürür, 6 numara iki kez ölür
        for dk, k in enumerate(mac["kareler"]):
            k["1"][2] = 6 * dk
        o = lig.olculer(mac, 1)
        self.assertEqual((o[0], [x[1] for x in lig.olculer(mac, 6)]), ([14, 0, 84, 1], [1, 1, 0]))
        roller = lig.ozetle([("GOLD", mac)] * 2)["GOLD"]["roller"]
        self.assertEqual(roller["TOP"]["asama"][0][0][:2], [56, 2])  # iki maç, iki üst oyuncusu
        self.assertEqual(roller["TOP"]["asama"][1][0], [28, 0, 168, 2])
        self.assertEqual(lig.asama_kiyasi([lolkoc.incele(mac, mac["oyuncular"][5])] * 2, roller), [])  # 60 dakikadan az
        A = lig.asama_kiyasi([lolkoc.incele(mac, mac["oyuncular"][5])] * 6, roller)
        ad, ben, ort, kaz = A[0]["olcu"][0]
        self.assertEqual((A[0]["ad"], ad, kaz), ("Koridor", "Ölüm", 0))
        self.assertAlmostEqual(ben, 10 / 14)
        self.assertAlmostEqual(ort, 20 / 56)

    def test_hedef_kiyasi(self):
        ejder = lambda sn, takim: {"type": "ELITE_MONSTER_KILL", "monsterType": "DRAGON", "killerTeamId": takim, "timestamp": sn * 1000, "position": {"x": 9800, "y": 4400}}
        mac = mac_kur([ejder(900, 100), kesim(1195, 1, 6), ejder(1200, 200)])
        mac["yerler"] = [{str(p): [9500, 4500, 0] if p > 5 else [1500, 12000, 0] for p in range(1, 11)} for _ in range(31)]
        L = [lolkoc.incele(mac, mac["oyuncular"][0])]
        with mock.patch.object(lig, "yukle", return_value={"tarih": "", "ligler": lig.ozetle([("GOLD", mac), ("IRON", mac)])}):
            self.assertEqual(lig.hedef_kiyasi(L), {"yakin": [.5, .5], "uzak": [.25, 1], "olu": [.25, 0]})
            self.assertIsNone(lig.hedef_kiyasi([]))
        with mock.patch.object(lig, "yukle", return_value={"tarih": "", "ligler": {"GOLD": {"roller": {"TOP": {}}}}}):
            self.assertIsNone(lig.hedef_kiyasi(L))  # eski özet

    def test_durum(self):
        mac = mac_kur([kesim(800, 1, 6), kesim(1000, 1, 6), kesim(1400, 1, 6), kesim(1600, 1, 6)])
        for k in mac["kareler"]:
            for p in k:
                k[p][0] = 1000 + 400 * (int(p) > 5)
        ben, rakip = mac["oyuncular"][0], mac["oyuncular"][5]
        self.assertEqual((lig.durum(mac, ben), lig.durum(mac, rakip)), ((2, 2), (0, 0)))  # 15-25 arası iki ölüm
        self.assertIsNone(lig.durum({**mac, "kareler": mac["kareler"][:20]}, ben))
        T = lig.ozetle([("GOLD", mac)])["GOLD"]["durum"]
        self.assertEqual((sum(x[0] for s in T for x in s), T[2][2][0], T[0][0][0]), (10, 1, 5))

    def test_paketteki_veri(self):
        for k, d in lig.yukle()["ligler"].items():
            self.assertIn(k, lig.LIGLER)
            for t in d["roller"].values():
                self.assertEqual(set(t["hata"]), set(lig.HATA))


if __name__ == "__main__":
    unittest.main()
