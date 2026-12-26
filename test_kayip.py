"""Kayıpların sınıflanması, kırılma anı ve hata sayaçları"""
import unittest

import kayip
import lolkoc
from test_lolkoc import kesim, mac_kur

B = [.5] * 36


def inceleme(farklar, olaylar=(), kazandi=False, no="1"):
    """farklar: mavi takımın dakika başındaki altın farkı; oyuncu mavi takımın üst koridoru"""
    mac = mac_kur(list(olaylar))
    for kare, f in zip(mac["kareler"], farklar):
        for p in kare:
            kare[p][0] = 1000
        kare["2"][0] += f
    mac["id"], mac["oyuncular"][0]["kazandi"] = no, kazandi
    return lolkoc.incele(mac, mac["oyuncular"][0])


class Kayip(unittest.TestCase):
    def test_sans(self):
        self.assertEqual(kayip.sans(0, 10, B), .5)
        self.assertAlmostEqual(kayip.sans(3000, 10, B) + kayip.sans(-3000, 10, B), 1)
        self.assertGreater(kayip.sans(3000, 99, B), .8)  # uzun maçta son katsayı kullanılır

    def test_tur_ve_kirilma(self):
        onde = [min(300 * i, 4000) for i in range(20)] + [4000 - 2500 * i for i in range(11)]
        geride = [-300 * i for i in range(31)]
        basabas = [0] * 20 + [-1000 * i for i in range(11)]
        turler = []
        for f in (onde, geride, basabas):
            r = inceleme(f)
            s = kayip.seyir(r["mac"], 100, B)
            turler.append(kayip.tur(r, s))
        self.assertEqual(turler, ["onde", "takim", "basabas"])
        dk, once, sonra = kayip.kirilma(kayip.seyir(inceleme(onde)["mac"], 100, B))
        self.assertTrue(20 <= dk <= 22 and once > .5 > sonra)
        self.assertEqual(kayip.tur({"fark15": [-900, 0, 0]}, [.5] * 20), "koridor")

    def test_asamalar(self):
        r = inceleme([0] * 15 + [-800 * i for i in range(16)], [kesim(960, 1, 6), kesim(1080, 6, 1)])
        A = kayip.asamalar(r, kayip.seyir(r["mac"], 100, B))
        self.assertEqual([(a["bas"], a["son"]) for a in A], [(0, 14), (14, 25), (25, 29)])
        self.assertEqual(sum(a["olum"] for a in A), 1)
        self.assertEqual((A[1]["olum"], A[1]["kesim"], A[1]["takimOlum"]), (1, 1, 1))
        self.assertEqual(max(A, key=lambda a: a["once"] - a["sonra"])["ad"], "Orta oyun")
        kisa = inceleme([0] * 31)
        self.assertEqual(len(kayip.asamalar(kisa, [.5] * 14)), 1)  # 12 dakikalık maçta yalnız koridor

    def test_dovusler(self):
        ucer = lambda sn: [kesim(sn, 6, 1), kesim(sn + 5, 7, 1), kesim(sn + 19, 8, 1)]
        kule = lambda sn, takim: {"type": "BUILDING_KILL", "buildingType": "TOWER_BUILDING", "teamId": takim, "timestamp": sn * 1000, "position": {"x": 0, "y": 0}}
        olay = [*ucer(600), *ucer(900), kule(980, 200), *ucer(1200), kesim(1210, 2, 6), kule(1230, 100), *ucer(1720)]
        r = inceleme([0] * 31, sorted(olay, key=lambda e: e["timestamp"]))
        L = kayip.dovusler([r])  # 600: koridor evresi, 1720: maçın bitişine denk
        self.assertEqual([(x["zaman"], x["alinan"], x["olen"], x["hedef"], x["rakip"]) for x in L], [("15:19", 3, 0, True, []), ("20:19", 3, 1, False, ["kule"])])
        an = [a for a in lolkoc.inceleme(r["mac"], r["ben"], r["olumler"]) if a["baslik"] == "Kazandığınız dövüş boşa gitti"]
        self.assertEqual([a["zaman"] for a in an], ["20:19"])

    def test_acilislar(self):
        dovus = lambda sn, *k: [kesim(sn + i, x, 6 if x < 6 else 1) for i, x in enumerate(k)]
        r = inceleme([0] * 31, [*dovus(1000, 1, 2, 7), *dovus(1200, 2, 6, 7), *dovus(1400, 6, 7, 1)])
        L = kayip.acilislar([r])
        self.assertEqual([(x["zaman"], x["kim"], x["esin"], x["alinan"], x["olen"]) for x in L],
                         [("23:20", "rakip", True, 2, 1), ("20:00", "arkadas", False, 2, 1), ("16:40", "sen", False, 1, 2)])
        r["hata"]["acilis"] = "1 kez"
        self.assertIn("1 dövüşte herkesten önce öldün, 1 tanesini takımın kaybetti", kayip.iz("acilis", [r]))

    def test_hedefler(self):
        al = lambda sn, tur, takim: {"type": "ELITE_MONSTER_KILL", "monsterType": tur, "killerTeamId": takim, "timestamp": sn * 1000, "position": {"x": 9800, "y": 4400}}
        olay = [al(600, "DRAGON", 200), al(900, "DRAGON", 100), al(1200, "BARON_NASHOR", 200), kesim(1495, 1, 6, xy=(9000, 5000)), al(1500, "DRAGON", 200), al(1560, "HORDE", 200)]
        r = inceleme([0] * 31, olay)
        self.assertEqual(kayip.hedefler([r]), [])  # konumu olmayan eski kayıt "yanında değildi" sayılmaz
        r["mac"]["yerler"] = [{str(p): [9500, 4500, 0] if dk < 18 else [1500, 12000, 0] for p in range(1, 11)} for dk in range(31)]
        self.assertEqual([(x["zaman"], x["ad"], x["aldik"], x["durum"], x["once"], x["bolge"]) for x in kayip.hedefler([r])],
                         [("25:00", "ejder", False, "olu", 5, "nehir"), ("20:00", "Baron", False, "uzak", None, "üst koridor"), ("15:00", "ejder", True, "yakin", None, "nehir")])  # 10:00: üst koridor, koridor evresi
        self.assertEqual(len(lolkoc.hedef_yerleri(r["mac"], r["mac"]["oyuncular"][1])), 4)

        # Dakika başlarında uzakta görünse de hedefi alanlar ya da yanındaki dövüşe katılanlar oradadır
        durum = lambda *olay: [x["durum"] for x in lolkoc.hedef_yerleri({**r["mac"], "olaylar": list(olay)}, r["ben"])]
        self.assertEqual(durum(al(1290, "DRAGON", 200)), ["uzak"])
        self.assertEqual(durum({**al(1290, "DRAGON", 100), "assistingParticipantIds": [1]}), ["yakin"])
        self.assertEqual(durum(kesim(1270, 6, 1, xy=(9000, 5000)), al(1290, "DRAGON", 200)), ["yakin"])
        self.assertEqual(durum(kesim(1270, 6, 1, xy=(2000, 12000)), al(1290, "DRAGON", 200)), ["uzak"])
        self.assertEqual(durum(al(1025, "DRAGON", 200)), ["yakin"])  # 17. dakikada yakında

    def test_baronlar(self):
        baron = lambda sn, takim: {"type": "ELITE_MONSTER_KILL", "monsterType": "BARON_NASHOR", "killerTeamId": takim, "timestamp": sn * 1000}
        kule = lambda sn, takim: {"type": "BUILDING_KILL", "buildingType": "TOWER_BUILDING", "teamId": takim, "timestamp": sn * 1000, "position": {"x": 1, "y": 1}}
        r = inceleme([0] * 31, [baron(1300, 100), kesim(1360, 1, 6), kule(1400, 200), kule(1500, 200), baron(1600, 200)])
        self.assertEqual(kayip.baronlar([r]), [{"id": "1", "dk": 21, "yapi": 1, "olum": 1, "takimOlum": 1, "kazandi": False}])  # 1500. saniye 3 dakikadan sonra

    def test_seri(self):
        self.assertEqual(kayip.seri([False, False, True, False, False, False]), (2, 3))
        self.assertEqual(kayip.seri([True]), (0, 0))
        self.assertEqual(kayip.seri([]), (0, 0))

    def test_analiz(self):
        kopus = [0] * 20 + [-1500 * i for i in range(11)]
        kotu = [inceleme(kopus, [*(kesim(sn, 1, 6) | {"bounty": 300} for sn in (120, 240, 360, 480, 600, 720, 1210, 1290))], no=f"k{i}") for i in range(10)]
        iyi = [inceleme([200 * i for i in range(31)], kazandi=True, no=f"i{i}") for i in range(10)]
        for r in kotu:
            r["ben"]["d"], r["hata"]["olum"] = 8, "8 ölüm"
        for r in iyi:
            r["hata"].pop("olum", None)
        v = kayip.analiz(iyi + kotu, B)
        self.assertEqual((v["mac"], len(v["kayip"]), sum(len(x[2]) for x in v["turler"])), (20, 10, 10))
        self.assertEqual(v["kirilmada"]["n"], 10)
        self.assertIn("20:10", [o["zaman"] for o in v["kayip"][0]["olumun"]])
        olum = next(s for s in v["sayac"] if s["ad"] == lolkoc.COZUM["olum"][0])
        self.assertEqual((olum["seri"], olum["rekor"], sum(x[1] for x in olum["son"])), (10, 10, 10))
        self.assertEqual(sum(n for _, n, _ in v["temiz"]), 20)
        self.assertEqual([d["g"] for d in v["dilim"]], [0, 10])  # eskiden yeniye
        self.assertGreater(v["dilim"][0]["bedel"], v["dilim"][1]["bedel"])

    def test_gorev_yalniz_onceki_maclardan(self):
        L = [inceleme([0] * 31, kazandi=i % 2 == 0, no=f"m{i}") for i in range(14)]
        for i, r in enumerate(L):
            r["hata"] = {"olum": "8 ölüm"} if i % 2 else {}
        g = kayip.gorevler(L)
        self.assertEqual([*g], ["m0", "m1", "m2", "m3"])  # en az 10 önceki maç ister
        self.assertEqual((g["m0"][:3], g["m1"][:3]), ([lolkoc.COZUM["olum"][0], True, ""], [lolkoc.COZUM["olum"][0], False, "8 ölüm"]))

    def test_bos(self):
        v = kayip.analiz([], B)
        self.assertEqual((v["mac"], v["kayip"], v["sayac"], v["dilim"]), (0, [], [], []))


if __name__ == "__main__":
    unittest.main()
