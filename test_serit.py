import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lolkoc
import serit


def oyuncu(cs, olum=0, rol="JUNGLE"):
    return {"riotId": "Ben#TR1", "position": rol, "scores": {"creepScore": cs, "deaths": olum}}


ODAK = """
import ctypes, os, threading, time
from ctypes import wintypes
import serit
u = ctypes.WinDLL('user32'); u.GetForegroundWindow.restype = wintypes.HWND
olay, bitti, n = [], [], wintypes.DWORD()
def izle():
    while not bitti:
        f = u.GetForegroundWindow(); u.GetWindowThreadProcessId(wintypes.HWND(f), ctypes.byref(n))
        if f and n.value == os.getpid(): olay.append('odak bizde')
        time.sleep(.0005)
i = threading.Thread(target=izle); i.start()
p = serit.Pencere()
p.goster((-3000, 0, 1920, 1080), 'hedef', [('CS/dk', '6,2', 'ortalaman 6,9', serit.KOTU), ('Seviye 8', 'Güçlü', '6-10 arası', serit.IYI)]); serit.katman.mesajlar(); time.sleep(.3)
gorunur = u.IsWindowVisible(wintypes.HWND(p.serit.no))
p.serit.gizle(); p.goster((-3000, 0, 1920, 1080), None, [('Ölüm', '1', '', serit.YAZI)]); p.serit.uste(); serit.katman.mesajlar(); time.sleep(.2)
if u.GetActiveWindow(): olay.append('etkin')
bitti.append(1); i.join(); print(gorunur, u.IsWindowVisible(wintypes.HWND(p.serit.no)), olay[:3])
"""
HAZIR = {"hedef": "Ejder ve Baron'dan önce ölme", "cs": [dk * 6.8 for dk in range(31)], "olum": [dk / 10 for dk in range(31)]}


def veri(p, sn=600, harita=11):
    return {"activePlayer": {"riotId": "Ben#TR1"}, "allPlayers": [p], "gameData": {"gameTime": sn, "mapNumber": harita}}


class SeritTesti(unittest.TestCase):
    def test_her_hatanin_hedefi_var(self):
        self.assertEqual(set(serit.HEDEF), set(lolkoc.COZUM))

    def test_cs_hizi_sayacin_degistigi_andan_olculur(self):
        h = serit.CsHizi()
        self.assertIsNone(h.hesapla(10, 120))
        self.assertAlmostEqual(h.hesapla(50, 600), 5)       # 10. dakikada tam 50 oldu
        self.assertAlmostEqual(h.hesapla(50, 660), 5)       # 11. dakika: 50-59 arası, hâlâ 5 olabilir
        self.assertAlmostEqual(h.hesapla(50, 1200), 2.95)   # uzun süre artmadı: en çok 59
        self.assertAlmostEqual(serit.CsHizi().hesapla(100, 1200), 5.225)  # maçın ortasında açıldı

    def test_olculer_ayni_dakikayla_kiyaslar(self):
        olc = lambda p, sn, h=HAZIR: serit.olculer(p, sn, h, serit.CsHizi())
        self.assertEqual(olc(oyuncu(0), 60), [("Ölüm", "0", "galibiyette 0,1", serit.YAZI)])  # ilk beş dakikada CS hızı yazılmaz
        self.assertEqual(olc(oyuncu(120, 2), 1200), [("CS/dk", "6,2", "ortalaman 6,8", serit.KOTU), ("Ölüm", "2", "galibiyette 2,0", serit.YAZI)])
        self.assertEqual([x[3] for x in olc(oyuncu(150, 3), 1200)], [serit.IYI, serit.KOTU])
        self.assertEqual(olc(oyuncu(120, 2), 2400), [("CS/dk", "3,1", "", serit.YAZI), ("Ölüm", "2", "", serit.YAZI)])  # o kadar uzun süren maçı yok
        bos = {"hedef": None, "cs": [], "olum": []}
        self.assertEqual(olc(oyuncu(30, 1, "UTILITY"), 1200, bos), [("Ölüm", "1", "", serit.YAZI)])

    def test_oldurmelere_katilim(self):
        def olc(o, a, takim, sn=1200, h={**HAZIR, "kp": [.5] * 31, "csAd": "galibiyette"}):
            p = oyuncu(130)
            p["scores"] |= {"kills": o, "assists": a}
            return serit.olculer(p, sn, h, serit.CsHizi(), takim)
        self.assertEqual([x[2] for x in olc(1, 1, 4)], ["galibiyette 6,8", "galibiyette 2,0"])  # takım henüz az öldürdü
        self.assertEqual(olc(1, 2, 10)[2], ("Katılım", "%30", "galibiyette %50", serit.KOTU))
        self.assertEqual([olc(2, a, 10)[2][3] for a in (3, 4)], [serit.YAZI, serit.IYI])
        self.assertEqual(olc(1, 2, 10, 2400)[2], ("Katılım", "%30", "", serit.YAZI))

    def test_izleyici_takimin_oldurmesini_sayar(self):
        k = lambda ad, takim, o: {**oyuncu(60), "riotId": ad, "team": takim, "scores": {"creepScore": 60, "deaths": 0, "kills": o, "assists": 1}}
        v = {**veri(None), "allPlayers": [k("Ben#TR1", "ORDER", 1), k("a", "ORDER", 7), k("b", "CHAOS", 20)]}
        i = serit.Izleyici()
        with mock.patch.object(serit, "hazirlik", return_value={**HAZIR, "kp": [.5] * 31}), mock.patch.object(serit, "seviye_durumu", return_value=None), mock.patch.object(serit.lolkoc, "yukle", return_value=[]):
            i.adim(v)
        self.assertEqual(i.icerik[1][2][:2], ("Katılım", "%25"))

    def test_ara_deger(self):
        self.assertAlmostEqual(serit.ara_deger([0, 2, 6], 1.5), 4)
        self.assertIsNone(serit.ara_deger([0, 2, 6], 2))
        self.assertIsNone(serit.ara_deger([], 0))

    def test_izleyici_kopukluga_dayanir(self):
        i = serit.Izleyici()
        with mock.patch.object(serit, "hazirlik", return_value=HAZIR) as h, mock.patch.object(serit, "seviye_durumu", return_value=None), \
                mock.patch.object(serit.lolkoc, "yukle", return_value=[]), mock.patch.object(serit.time, "monotonic") as saat:
            saat.return_value = i.son = 100
            for v in (None, veri(oyuncu(0), 0), {"activePlayer": {"error": "x"}, "allPlayers": [], "gameData": {}}):  # yükleme ekranı
                i.adim(v)
                self.assertEqual((i.icerik, i.basladi), (None, False))
            i.adim(veri(oyuncu(60, 1)))
            ilk = i.icerik
            self.assertEqual((i.basladi, ilk[0], [x[1] for x in ilk[1]]), (True, HAZIR["hedef"], ["6,5", "1"]))
            saat.return_value = 110
            i.adim(None)
            i.adim({"gameData": {"gameTime": 610, "mapNumber": 11}})  # yarım yanıt
            self.assertEqual(i.icerik, ilk)
            saat.return_value = 126
            i.adim(None)
            self.assertIsNone(i.icerik)
            i.adim(veri(oyuncu(70, 1), 660))
            self.assertIsNotNone(i.icerik)
            self.assertEqual(h.call_count, 1)

    def test_izleyici_hazirlik_bozuksa_seritsiz_kalmaz(self):
        i = serit.Izleyici()
        with mock.patch.object(serit.lolkoc, "yukle", side_effect=KeyError("bozuk")), mock.patch.object(serit, "seviye_durumu", return_value=None), mock.patch.object(serit, "yaz"):
            i.adim(veri(oyuncu(60, 1)))
        self.assertEqual(i.icerik, (None, [("CS/dk", "6,5", "", serit.YAZI), ("Ölüm", "1", "", serit.YAZI)]))

    def test_izleyici_baska_haritada_gorunmez(self):
        i = serit.Izleyici()
        i.adim(veri(oyuncu(60, 1), harita=30))
        self.assertEqual((i.icerik, i.basladi), (None, True))  # yükleme ekranı bilgisi yine de kapanır

    def test_aram_seridi(self):
        k = lambda o, d, a, ad="x": {**oyuncu(20, d, ""), "riotId": ad, "team": "ORDER", "scores": {"kills": o, "deaths": d, "assists": a, "creepScore": 20}}
        v = {**veri(k(1, 6, 2, "Ben#TR1"), harita=12)}
        v["allPlayers"] += [k(9, 3, 6), {**k(30, 0, 0), "team": "CHAOS"}]
        with mock.patch.object(serit, "aram_hazirlik", return_value={"hedef": "Uzun yaşa", "olum": [dk / 2 for dk in range(20)]}):
            i = serit.Izleyici()
            i.adim(v)
        self.assertEqual(i.icerik, ("Uzun yaşa", [("Ölüm", "6", "galibiyette 5,0", serit.KOTU), ("Katılım", "%30", "takımın %90", serit.KOTU)]))

    def test_seviye(self):
        ben = lambda sv, ad="FiddleSticks", rol="JUNGLE": {**oyuncu(0, rol=rol), "level": sv, "rawChampionName": f"game_character_displayname_{ad}"}
        with mock.patch.object(serit.uygulama, "sampiyonlar", return_value=("1", {"fiddlesticks": ("Fiddlesticks", "Fiddlesticks")}, {})), mock.patch.object(serit.meta, "yukle", return_value={}):
            durum = serit.seviye_durumu(ben(1))
            self.assertEqual(durum, [-1, None, 1, 1])  # yazım farkı şampiyonu bulmayı engellemez
            for p in (ben(1, "Yeni"), ben(1, rol=""), oyuncu(0)):
                self.assertIsNone(serit.seviye_durumu(p))
        def yazi(sv, d):
            return next((x for x in serit.olculer(ben(sv), 60, {**HAZIR, "seviye": d}, serit.CsHizi()) if x[0].startswith("Seviye")), None)
        self.assertEqual(yazi(5, durum), ("Seviye 5", "Zayıf", "1-5 arası", serit.KOTU))
        self.assertEqual([(y := yazi(sv, durum)) and y[1:3] for sv in (1, 6, 11, 18)], [("Zayıf", "1-5 arası"), None, ("Güçlü", "11-15 arası"), ("Güçlü", "16 ve sonrası")])
        self.assertIsNone(yazi(3, [0, 1, 1, 1]))  # başa baş
        self.assertIsNone(yazi(3, None))

    def test_benim(self):
        baska = {**oyuncu(0), "riotId": "Baska#TR1"}
        self.assertEqual(serit.benim({"allPlayers": [baska, oyuncu(5)], "activePlayer": {"riotId": "Ben#TR1"}})["scores"]["creepScore"], 5)
        self.assertIsNone(serit.benim({"allPlayers": [baska], "activePlayer": {"riotId": "Ben#TR1"}}))
        self.assertIsNone(serit.benim({"allPlayers": [{"scores": {}}], "activePlayer": {}}))  # izleyici

    def test_hazirlik_dakika_dakika(self):
        def mac(dk, olumler, kazandi):
            kesim = [{"type": "CHAMPION_KILL", "timestamp": t * 60000, "killerId": k, "assistingParticipantIds": y} for t, k, y in ((2, 1, [3]), (4, 3, []), (6, 1, []), (8, 2, []), (9, 6, [3]))]
            return {"ben": {"rol": "JUNGLE", "pid": 3, "takim": 100, "kazandi": kazandi}, "olumler": [{"dk": x} for x in olumler],
                    "mac": {"oyuncular": [{"pid": p, "takim": 100 if p < 6 else 200} for p in range(1, 11)], "olaylar": kesim, "kareler": [{"3": [0, 0, (7 if kazandi else 9) * i]} for i in range(dk + 2)]}}
        with mock.patch.object(serit.uygulama, "hedef", return_value={"kod": "bedel"}):
            h = serit.hazirlik([mac(20, [4.5, 12], True)] * 5 + [mac(30, [1, 2, 3], False)] * 5, "JUNGLE")
            self.assertEqual((h["hedef"], h["cs"][10], len(h["cs"])), ("Ejder ve Baron'dan önce ölme", 70, 21))  # yalnız kazanılan maçlar
            self.assertEqual((h["csAd"], h["kp"][1], h["kp"][5], h["kp"][10]), ("galibiyette", 0, 1, .5))
            az = serit.hazirlik([mac(20, [], True)] * 2 + [mac(30, [], False)] * 5, "JUNGLE")  # az galibiyet: CS bütün maçlardan
            self.assertEqual((az["csAd"], len(az["cs"]), az["olum"], az["kp"]), ("ortalaman", 31, [], []))
            self.assertEqual((h["olum"][4], h["olum"][5], h["olum"][12], len(h["olum"])), (0, 1, 2, 21))  # yalnız kazanılan maçlar
            self.assertEqual(serit.hazirlik([mac(20, [], True)] * 4, "JUNGLE")["cs"], [])  # az maçta ortalama yazılmaz
            self.assertEqual(serit.hazirlik([{**mac(20, [], True), "olumler": None}] * 5, "JUNGLE")["cs"], [])  # çizelgesiz kayıt
        with mock.patch.object(serit.uygulama, "hedef", return_value=None):
            self.assertIsNone(serit.hazirlik([], "TOP")["hedef"])

    def test_kisi_metni(self):
        lig = {"solo": {"ad": "Altın II", "lp": 45, "g": 60, "m": 40}, "esnek": None}
        k = {"ben": False, "lig": lig, "ustalik": {"seviye": 7, "puan": 120500}, "tanisik": {"ayni": [3, 5], "karsi": [0, 0]}}
        self.assertEqual(serit.kisi_metni(k), ["Altın II, 45 LP", "%60 galibiyet, 100 maç", "Ustalık 7, 120 bin puan", "Birlikte 3 G 2 M"])
        self.assertEqual(len(serit.kisi_metni({**k, "ben": True})), 3)
        self.assertEqual(serit.kisi_metni({**k, "lig": None, "ustalik": None}), ["Adını gizliyor"])
        yeni = {**k, "lig": {"solo": None, "esnek": lig["solo"]}, "ustalik": {"seviye": 0, "puan": 0}, "tanisik": {"ayni": [0, 0], "karsi": [1, 2]}}
        self.assertEqual(serit.kisi_metni(yeni), ["Altın II, 45 LP", "%60 galibiyet, 100 maç (Esnek)", "Bu şampiyonla ilk maçı", "Ona karşı 1 G 1 M"])
        self.assertEqual(serit.kisi_metni(yeni, 440)[1], "%60 galibiyet, 100 maç")
        self.assertEqual(serit.kisi_metni({**k, "lig": {"solo": None, "esnek": None}, "tanisik": {"ayni": [0, 0], "karsi": [0, 0]}}), ["Derecesiz", "Ustalık 7, 120 bin puan"])

    def test_yukleme_bozuk_yanittan_sonra_yeniden_dener(self):
        k = {"ben": False, "lig": {"solo": {"ad": "Altın II", "kume": "GOLD", "lp": 45, "g": 60, "m": 40}}, "ustalik": {"seviye": 0, "puan": 0}, "tanisik": {"ayni": [0, 0], "karsi": [0, 0]}}
        kutu = {}
        with mock.patch.object(serit, "canli_oku", side_effect=[None, KeyError("x"), {"kuyruk": 420}]), mock.patch.object(serit, "kartlar", return_value=[(k, 0, 1, 5)]), \
                mock.patch.object(serit, "oyun_kaydi", return_value=""), mock.patch.object(serit, "yaz"), mock.patch.object(serit.time, "sleep"):
            serit.yukleme_oku(kutu)
        self.assertEqual([(renk, *yer) for _, renk, *yer in kutu["kart"]], [(serit.LIG_RENK["GOLD"], 0, 1, 5)])
        self.assertEqual(set(serit.LIG_RENK), set(lolkoc.LIG))

    def test_dongu_oyunla_kapanir_hatada_surer(self):
        pencere = mock.Mock()
        pencere.adim.side_effect = [OSError("ekran kilitli")] + [None] * 60
        with mock.patch.object(serit, "KILIT_PORT", 0), mock.patch.object(serit, "acik", return_value=True), mock.patch.object(serit, "tam_ekran", return_value=False), \
                mock.patch.object(serit, "Pencere", return_value=pencere), mock.patch.object(serit.threading, "Thread"), mock.patch.object(serit, "oyun_yeri"), \
                mock.patch.object(serit, "oyun_acik", side_effect=[True, True, False]), mock.patch.object(serit, "yaz") as gunluk, mock.patch.object(serit.time, "sleep"):
            serit.calistir()
        self.assertEqual((pencere.adim.call_count, gunluk.call_count), (21, 1))

    def test_kartlar_oyunun_sirasiyla(self):
        satir = "000002.317| ALWAYS|  ROST| CONNECTION READY | Team{} {}) 'Ad (x)#EUW'{} - Champion({}) SkinID(0) TeamBuilderRole(NONE) PUUID() ConnectionState(Connected)"
        kayit = "\n".join(satir.format(*x) for x in (("Order", 0, "", "FiddleSticks"), ("Order", 1, "", "Jinx"), ("Chaos", 0, " **LOCAL**", "Jinx")))
        kisi = lambda takim, anahtar: {"takim": takim, "anahtar": anahtar}
        mac = {"kisiler": [kisi(100, "Jinx"), kisi(100, "Fiddlesticks"), kisi(200, "Jinx")]}
        self.assertEqual([(k["anahtar"], *yer) for k, *yer in serit.kartlar(mac, kayit)], [("Jinx", 0, 1, 2), ("Fiddlesticks", 0, 0, 2), ("Jinx", 1, 0, 1)])
        self.assertEqual(len(serit.kartlar({"kisiler": [*mac["kisiler"][:2], kisi(200, "")]}, kayit)), 2)  # tanınmayan yeni şampiyon
        self.assertIsNone(serit.kartlar({"kisiler": [kisi(100, "Ashe")]}, kayit))  # önceki maçın kaydı
        self.assertIsNone(serit.kartlar(mac, ""))
        self.assertIsNone(serit.kartlar(mac, kayit + "\n" + satir.format("Order", 5, "", "Ashe")))  # takımı 5 kişiden büyük mod

    def test_oyun_kaydi_en_yenisi(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.object(serit.istemci, "kilit_dosyasi", return_value=Path(k) / "lockfile"):
            self.assertEqual(serit.oyun_kaydi(), "")
            for ad in ("2026-12-24T23-41-38", "2026-12-25T00-08-19", "2026-12-23T10-00-00"):
                (Path(k) / "Logs" / "GameLogs" / ad).mkdir(parents=True)
                (Path(k) / "Logs" / "GameLogs" / ad / f"{ad}_r3dlog.txt").write_text(ad, encoding="utf-8")
            self.assertEqual(serit.oyun_kaydi(), "2026-12-25T00-08-19")

    def test_pencere_odaga_dokunmaz(self):
        # Ayrı süreçte: Windows yeni açılan programın ilk penceresine öne geçme hakkı verir, en zor durum budur
        c = subprocess.run([sys.executable, "-X", "utf8", "-c", ODAK], capture_output=True, text=True, encoding="utf-8", timeout=30, cwd=lolkoc.KOD)
        self.assertEqual((c.returncode, c.stdout.strip()), (0, "1 1 []"), c.stderr)

    def test_tam_ekran(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.object(serit.istemci, "kilit_dosyasi", return_value=Path(k) / "lockfile"):
            self.assertFalse(serit.tam_ekran())
            (Path(k) / "Config").mkdir()
            for mod, sonuc in ((0, True), (1, False), (2, False)):
                (Path(k) / "Config" / "game.cfg").write_text(f"[General]\nWindowMode={mod}\nHeight=1080\n", encoding="utf-8")
                self.assertEqual(serit.tam_ekran(), sonuc)


if __name__ == "__main__":
    unittest.main()
