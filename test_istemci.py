import tempfile
import unittest
from unittest import mock

import istemci
from lolkoc import Hata

RUN = [8008, 8009, 9104, 8017, 8473, 8451, 5005, 5008, 5011]


class SahteIstemci:
    """İstemcinin rün uçlarının bellekteki taklidi."""
    def __init__(self, *adlar, sinir=16):
        self.sayfalar = [{"id": i, "name": a, "isDeletable": True, "selectedPerkIds": [], "current": i == 0}
                         for i, a in enumerate(adlar)]
        self.sinir = sinir

    def __call__(self, yontem, yol, govde=None):
        if yontem == "DELETE":
            self.sayfalar = [s for s in self.sayfalar if s["id"] != int(yol.rsplit("/", 1)[1])]
        elif yontem == "POST":
            for s in self.sayfalar:
                s["current"] = False
            self.sayfalar.append({"id": 99, "isDeletable": True, **govde})
        elif yol.endswith("/pages"):
            return list(self.sayfalar)
        elif yol.endswith("/inventory"):
            return {"canAddCustomPage": len(self.sayfalar) < self.sinir}
        else:
            return next(s for s in self.sayfalar if s["current"])


class Aktarma(unittest.TestCase):
    def dene(self, sahte):
        with mock.patch.object(istemci, "_istek", sahte):
            istemci.aktar(8000, 8400, RUN)
        return [s["name"] for s in sahte.sayfalar]

    def test_diger_sayfalara_dokunmaz(self):
        s = SahteIstemci("OP.GG", "Benim")
        self.assertEqual(self.dene(s), ["OP.GG", "Benim", istemci.SAYFA])
        self.assertEqual(self.dene(s), ["OP.GG", "Benim", istemci.SAYFA])  # ikinci aktarım sayfa çoğaltmaz

    def test_yer_yoksa_silmeden_uyarir(self):
        s = SahteIstemci("OP.GG", "Benim", sinir=2)
        with self.assertRaisesRegex(Hata, "Boş rün sayfan yok"):
            self.dene(s)
        self.assertEqual(len(s.sayfalar), 2)

    def test_baska_diske_kurulu_oyun_bulunur(self):
        with tempfile.TemporaryDirectory() as k:
            kayit = istemci.Path(k) / "a.yaml"
            kayit.write_text('x: 1\nproduct_install_full_path: "D:/Oyunlar/League of Legends"\n', encoding="utf-8")
            with mock.patch.object(istemci, "KAYIT", kayit):
                self.assertEqual(istemci.kilit_dosyasi(), istemci.Path("D:/Oyunlar/League of Legends/lockfile"))
            with mock.patch.object(istemci, "KAYIT", istemci.Path(k) / "yok"):
                self.assertEqual(istemci.kilit_dosyasi(), istemci.Path("C:/Riot Games/League of Legends/lockfile"))

    def test_acik_hesap(self):
        for yanit, beklenen in (({"gameName": "Ad", "tagLine": "TR1"}, "Ad#TR1"), ({"gameName": "", "tagLine": ""}, "")):
            with mock.patch.object(istemci, "_istek", return_value=yanit):
                self.assertEqual(istemci.hesap(), beklenen)
        with mock.patch.object(istemci, "_istek", side_effect=Hata("kapalı")):
            self.assertEqual(istemci.hesap(), "")

    def test_istemci_kapaliyken(self):
        with mock.patch.object(istemci, "kilit_dosyasi", lambda: istemci.Path("yok")), self.assertRaisesRegex(Hata, "açık değil"):
            istemci.aktar(8000, 8400, RUN)


class Secim(unittest.TestCase):
    def test_rol_rakip_ve_yasaklar(self):
        oturum = {"localPlayerCellId": 1, "bans": {"myTeamBans": [10, 0], "theirTeamBans": [11]},
                  "myTeam": [{"cellId": 0, "championId": 5, "assignedPosition": "top"},
                             {"cellId": 1, "championId": 0, "assignedPosition": "jungle"}],
                  "theirTeam": [{"cellId": 5, "championId": 7}, {"cellId": 6, "championId": 0}]}
        with mock.patch.object(istemci, "_istek", side_effect=["ChampSelect", oturum, [5, 7]]):
            self.assertEqual(istemci.secim(), {"rol": "JUNGLE", "ben": 0, "secebilir": False, "rakipler": [7], "takim": [5], "kapali": [10, 11, 5, 7], "sende": [5, 7], "yasakta": False, "niyet": [], "sira": "",
                                                 "yasaklanan": 0, "yasakVar": False, "buyuler": [0, 0], "aram": 0, "yedek": []})

    def test_dereceli_yasaklar_hamlelerden_okunur(self):
        # 23.12.2026'daki gerçek dereceli seçimin biçimi: "bans" boş, rakip Teemo'yu (17) yasaklamış
        ban = lambda n, bitti=True: {"actorCellId": 5, "type": "ban", "completed": bitti, "championId": n}
        oturum = {"localPlayerCellId": 4, "bans": {"myTeamBans": [], "numBans": 0, "theirTeamBans": []}, "allowDuplicatePicks": False,
                  "actions": [[ban(17), ban(-1), ban(35, False)], [{"actorCellId": -1, "type": "ten_bans_reveal", "completed": True, "championId": 0}]],
                  "myTeam": [{"cellId": 4, "championId": 0, "assignedPosition": "top"}], "theirTeam": [{"cellId": 9, "championId": 1}]}
        self.assertEqual(istemci._kapali(oturum), [17, 1])
        self.assertEqual(istemci._kapali({**oturum, "allowDuplicatePicks": True}), [17])

    def test_secim_yokken(self):
        with mock.patch.object(istemci, "_istek", return_value="Lobby"):
            self.assertIsNone(istemci.secim())
        with mock.patch.object(istemci, "_istek", side_effect=Hata("kapalı")):
            self.assertIsNone(istemci.secim())


class Gosterme(unittest.TestCase):
    """Oturumun bellekteki taklidi: hücre 8'deki oyuncu Malphite (54) gösterir."""
    def setUp(self):
        self.yazilan, self.asama = [], "ChampSelect"
        hamle = lambda n, h, tur, bitti: {"id": n, "actorCellId": h, "type": tur, "completed": bitti, "championId": 0}
        self.s = {"localPlayerCellId": 8, "myTeam": [{"cellId": 8, "assignedPosition": "top", "championId": 0, "championPickIntent": 0}],
                  "theirTeam": [], "actions": [[hamle(1, 8, "ban", True)], [hamle(2, 7, "pick", False), hamle(3, 8, "pick", False)]]}
        y = mock.patch.object(istemci, "_istek", self.istek)
        y.start()
        self.addCleanup(y.stop)

    def istek(self, yontem, yol, govde=None):
        if yontem != "GET":
            self.yazilan.append((yontem, yol, govde))
            next(a for g in self.s["actions"] for a in g if yol.endswith(f"/{a['id']}")).update(govde)
        elif yol.endswith("gameflow-phase"):
            return self.asama
        elif yol.endswith("pickable-champion-ids"):
            return [54, 98]
        else:
            return self.s

    def test_yalniz_kendi_secimini_gosterir_kilitlemez(self):
        istemci.goster(54)
        self.assertEqual(self.yazilan, [("PATCH", "/lol-champ-select/v1/session/actions/3", {"championId": 54})])
        self.assertTrue(istemci.secim()["secebilir"])

    def test_yasak_sirasi_ve_arkadaslarin_niyeti(self):
        self.assertFalse(istemci.secim()["yasakta"])
        self.s["actions"][0][0]["completed"] = False
        self.s["myTeam"].append({"cellId": 7, "championId": 0, "championPickIntent": 98})
        s = istemci.secim()
        self.assertEqual((s["yasakta"], s["niyet"], s["sira"], s["yasakVar"]), (True, [98], "", True))
        self.s["actions"][0][0].update(isInProgress=True, championId=17)
        self.s["myTeam"][0].update(spell1Id=4, spell2Id=12)
        s = istemci.secim()
        self.assertEqual((s["sira"], s["yasaklanan"], s["kapali"], s["buyuler"]), ("yasak", 17, [], [4, 12]))
        self.s["actions"][0][0]["completed"] = self.s["actions"][1][1]["isInProgress"] = True
        s = istemci.secim()
        self.assertEqual((s["sira"], s["yasaklanan"], s["kapali"]), ("secim", 0, [17]))

    def test_uygun_degilse_yazmaz(self):
        with self.assertRaisesRegex(Hata, "seçilemiyor"):
            istemci.goster(17)
        self.s["actions"][0][0]["championId"] = 98  # yasaklı şampiyon istemcinin listesinde kalabiliyor
        with self.assertRaisesRegex(Hata, "yasaklandı"):
            istemci.goster(98)
        self.s["actions"][1][1]["completed"] = True
        self.assertFalse(istemci.secim()["secebilir"])
        with self.assertRaisesRegex(Hata, "kilitledin"):
            istemci.goster(54)
        self.asama = "InProgress"
        with self.assertRaisesRegex(Hata, "açık değil"):
            istemci.goster(54)
        self.assertEqual(self.yazilan, [])


if __name__ == "__main__":
    unittest.main()
