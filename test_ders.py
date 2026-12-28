"""Maça özgü değerlendirme"""
import unittest

import ders
import lolkoc
from test_lolkoc import kesim, mac_kur


class Ders(unittest.TestCase):
    def mac(self, *olaylar):
        m = mac_kur(list(olaylar))
        m["yerler"] = [{str(p): [1500, 12000, 1500] if p == 1 else [9500, 4500, 0] for p in range(1, 11)} for _ in m["kareler"]]
        return m

    def veri(self, m, **k):
        ben = m["oyuncular"][0]
        return ders.olum_verisi(m, ben, lolkoc.olumler(m, ben), **k)

    def test_altin_ve_sonraki_esya(self):
        m = self.mac(kesim(630, 1, 6))
        m["alisveris"] = {"1": [[11.2, 3078], [11.3, 1001]]}
        x, = self.veri(m, esya={3078: ("Üçlü Kuvvet", 3333), 1001: ("Çizme", 300)})
        self.assertEqual((x["altin"], x["alinan"]), (1500, ("Üçlü Kuvvet", 11.2)))
        self.assertIn("Üstünde 1.500 altın", ders.an_onerisi(x))
        self.assertIn("Üçlü Kuvvet", ders.an_onerisi(x))
        m["alisveris"]["1"].insert(0, [10.2, 1001])  # dakika başından sonra alışveriş: üstündeki altın bilinmiyor
        self.assertEqual(self.veri(m)[0]["altin"], 0)

    def test_kayip_yalniz_ilgiliyse_sayilir(self):
        kule = lambda sn, x, y: {"type": "BUILDING_KILL", "timestamp": sn * 1000, "teamId": 100, "buildingType": "TOWER_BUILDING", "position": {"x": x, "y": y}}
        olum = kesim(600, 1, 6)
        yer = olum["position"]
        ejder = {"type": "ELITE_MONSTER_KILL", "timestamp": 640000, "monsterType": "DRAGON", "killerTeamId": 200, "position": {"x": 9800, "y": 4400}}
        x, = self.veri(self.mac(olum, kule(620, yer["x"], yer["y"]), kule(630, yer["x"] + 7000, yer["y"]), ejder))
        self.assertEqual(x["giden"], [("kule", 20), ("ejder", 40)])
        evde = {**olum, "position": {"x": 1000, "y": 1000}}
        self.assertEqual(self.veri(self.mac(evde, ejder))[0]["giden"], [])

    def test_ayni_rakip_ve_ders(self):
        m = self.mac(*(kesim(s, 1, 6) for s in (300, 600, 900)))
        r = lolkoc.incele(m, m["oyuncular"][0])
        anlar = lolkoc.inceleme(m, r["ben"], r["olumler"])
        d = ders.ders(r, [], anlar=anlar)
        self.assertTrue(any("seni 3 kez öldürdü" in x["baslik"] for x in d["isler"]))
        self.assertLessEqual(len(d["isler"]), 3)
        self.assertTrue(all(a["oneri"] for a in d["anlar"]))
        self.assertIn("3 ölümün rakibe", d["ozet"][-1])
        self.assertEqual((d["kiyas"], d["kiyasMac"]), ([], 0))
        x = self.veri(m)[2]
        self.assertEqual([z for z, _ in x["tekrar"]], ["5:00", "10:00"])

    def test_dovuste_ilk_olen(self):
        def baslik(*olenler):
            m = mac_kur([kesim(1000 + i, k, 6 if k < 6 else 1) for i, k in enumerate(olenler)])
            return [x for x in ders.ders(lolkoc.incele(m, m["oyuncular"][0]))["isler"] if "herkesten önce" in x["baslik"]]
        self.assertEqual(baslik(1, 2, 3)[0]["kanit"], "16:40: takımından 3 kişi öldü, rakipten kimse ölmedi.")
        self.assertEqual(baslik(1, 2, 7)[0]["kanit"], "16:40: takımından 2, rakipten 1 kişi öldü.")
        self.assertEqual(baslik(1, 6, 7), [])  # takım dövüşü kazandı

    def test_minyondayken_kacan_savas(self):
        m = self.mac(*(kesim(1210 + i, k, 6, xy=(9000, 5000)) for i, k in enumerate((2, 3, 4))))
        for dk, k in enumerate(m["kareler"]):
            k["1"][2] = 9 * dk
        x = next(x for x in ders.ders(lolkoc.incele(m, m["oyuncular"][0]))["isler"] if "CS toplarken" in x["baslik"])
        self.assertEqual(x["kanit"], "20:10: sen üst koridor bölgesinde o dakika 9 CS aldın, takımından 3 kişi öldü, rakipten kimse ölmedi.")

    def test_takim_eksikken(self):
        m = self.mac(kesim(1190, 3, 7), kesim(1200, 2, 6), kesim(1220, 1, 6))
        for kare in m["kareler"]:
            for v in kare.values():
                v[1] = lolkoc.SEVIYE[11]
        r = lolkoc.incele(m, m["oyuncular"][0])
        self.assertIn(f"{m['oyuncular'][1]['sampiyon']} ve {m['oyuncular'][2]['sampiyon']} ölüydü", ders.an_onerisi(self.veri(m)[0]))
        self.assertTrue(any(x["baslik"] == "Takımın eksikken dövüşüp öldün" for x in ders.ders(r)["isler"]))
        self.assertEqual([ders.ve(L) for L in (["A"], ["A", "B"], ["A", "B", "C"])], ["A", "A ve B", "A, B ve C"])

    def test_kendi_ortalamasiyla_kiyas(self):
        m = self.mac()
        r = lolkoc.incele(m, m["oyuncular"][0])
        diger = [{**r, "id": str(i), "ben": {**r["ben"], "d": r["ben"]["d"] + 5}} for i in range(6)]
        d = ders.ders(r, [r, *diger])
        self.assertEqual((d["kiyasMac"], [k[0] for k in d["kiyas"]], d["kiyas"][0][3]), (6, ["Ölüm"], True))


if __name__ == "__main__":
    unittest.main()
