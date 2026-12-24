"""Oyunun üstünde, tıklamayı geçiren iki pencere.

Yükleme ekranı: iki takımın herkese açık lig, ustalık, büyü ve temel rün bilgisi (canli.py); adını gizleyen gizli kalır, maç başlayınca kapanır.
Oyun içi şerit: maçın hedefi, kendi CS hızın ve ölüm sayın. Yalnızca oyunun resmî Live Client Data API'sini okur; oyunun belleğine
ve penceresine dokunmaz. Maçta rakip bilgisi, bekleme süresi ya da "şimdi şunu yap" uyarısı gösterilmez (Riot kuralları).
"""
import ctypes
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes

import canli
import istemci
import katman
import lolkoc
import uygulama

ADRES = "https://127.0.0.1:2999/liveclientdata/allgamedata"
KILIT_PORT = 47656
OYUN_SINIFI = "RiotWindowClass"
CDN = "https://ddragon.leagueoflegends.com/cdn/"
ZEMIN, YAZI, SOLUK, VURGU = "#11110f", "#f4f0e6", "#b3ada0", "#ff4d27"
YAZITIPI = "Bahnschrift SemiBold Condensed"
EN, SATIR, BASLIK = 600, 62, 40  # yükleme ekranında bir takımın eni, bir oyuncunun ve başlığın boyu; 1080 satırlık ekranda piksel
EN_AZ_MAC = 5  # ortalama yazmak için bu rolde gereken maç
HEDEF = {
    "olum": "En fazla 5 ölüm", "1v1": "Bire bir dövüşten önce can, seviye ve eşya farkına bak", "yakalanma": "Görüşsüz alana tek başına girme",
    "gank": "Rakip ormancı görünmüyorken öne çıkma", "bedel": "Ejder ve Baron'dan önce ölme", "erken": "Koridorda farkı küçük tut",
    "eksik": "Arkadaşın ölüyken dövüşme, geri çekil", "cs": "Dövüşten sonra ilk iş dalga ya da kamp", "gorus": "Her üs dönüşünde bir totem", "kontrol": "Her üs dönüşünde kontrol totemi",
    "kp": "Ejder ve Alamet öncesi takıma yaklaş", "hasar": "Dövüşlere takımınla gir", "altin": "Geri düşünce dövüş değil, güvenli kaynak"}


def acik():
    return lolkoc.ayarlar().get("SERIT") == "1"


def tam_ekran():
    """Oyun Tam Ekran'daysa True: üstünde başka pencere gösterilemez."""
    try:
        m = re.search(r"^WindowMode=(\d)", (istemci.kilit_dosyasi().parent / "Config" / "game.cfg").read_text(encoding="utf-8", errors="ignore"), re.M)
    except OSError:
        return False
    return bool(m) and m[1] == "0"


def oku():
    """Oyunun canlı verisi; maç yüklenmediyse ya da bittiyse None"""
    tls = ssl.create_default_context()  # oyun kendi imzaladığı sertifikayı kullanır; bağlantı bu bilgisayardan çıkmaz
    tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE
    try:
        with urllib.request.urlopen(ADRES, context=tls, timeout=3) as y:
            return json.load(y)
    except (OSError, ValueError):
        return None


def benim(veri):
    return next((p for p in veri["allPlayers"] if p["riotId"] == veri["activePlayer"].get("riotId")), None)


def hazirlik(maclar, rol):
    """Maçtan önce belli olanlar: bu roldeki hedef, ortalama CS hızı ve kazanılan maçlardaki ortalama ölüm"""
    o = uygulama.hedef(maclar, rol)
    rolde = [r for r in maclar if r["ben"]["rol"] == rol][:30]
    ort = lambda L: sum(L) / len(L) if len(L) >= EN_AZ_MAC else None
    return {"hedef": HEDEF.get(o["kod"]) if o else None, "cs": ort([r["cs"] for r in rolde]), "olum": ort([r["ben"]["d"] for r in rolde if r["ben"]["kazandi"]])}


class CsHizi:
    """Oyun CS sayısını onar onar bildirir. Sayının değiştiği an kesin değer bilinir; arada, bilinmeyen en çok 9 CS hesaba katılır."""
    def __init__(self):
        self.cs, self.an = None, None

    def hesapla(self, cs, sn):
        if self.cs is not None and cs > self.cs:
            self.an = sn
        self.cs = cs
        dk = sn / 60
        if dk < 5:
            return None
        return min(cs / (self.an / 60), (cs + 9) / dk) if self.an else (cs + 4.5) / dk


def satirlar(p, sn, hazir, hiz):
    """Şeritteki iki satır"""
    yaz = lambda x: f"{x:.1f}".replace(".", ",")
    cs = hiz.hesapla(p["scores"]["creepScore"], sn)
    alt = [f"CS/dk {yaz(cs)}" + (f" (ortalaman {yaz(hazir['cs'])})" if hazir["cs"] else "")] if cs is not None and p["position"] != "UTILITY" else []
    alt.append(f"Ölüm {p['scores']['deaths']}" + (f" (kazandığın maçlarda {yaz(hazir['olum'])})" if hazir["olum"] is not None else ""))
    return hazir["hedef"], "   ".join(alt)


def oyun_yeri():
    """Oyun öndeyse sol üst köşesi ve boyutu, değilse None"""
    u = ctypes.windll.user32
    pencere, ad = u.GetForegroundWindow(), ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wintypes.HWND(pencere), ad, 64)
    if ad.value != OYUN_SINIFI:
        return None
    n, r = wintypes.POINT(0, 0), wintypes.RECT()
    u.ClientToScreen(wintypes.HWND(pencere), ctypes.byref(n))
    u.GetClientRect(wintypes.HWND(pencere), ctypes.byref(r))
    return n.x, n.y, r.right, r.bottom


def takimlar(m):
    """Yükleme ekranında gösterilecek iki takım, oyuncununki önce; iki takımlı olmayan modlarda None"""
    ben = next((k for k in m["kisiler"] if k["ben"]), None)
    A, B = ([k for k in m["kisiler"] if ben and (k["takim"] == ben["takim"]) == b] for b in (True, False))
    return (A, B) if ben and len({k["takim"] for k in B}) == 1 and max(len(A), len(B)) <= 5 else None


def kisi_metni(k, kuyruk=0):
    """Yükleme ekranında bir oyuncunun yazıları: (şampiyon, rol), ad, lig, maç oranı, ustalık, ustalık puanı"""
    if k["lig"] is None:
        return (k["sampiyon"], k["rolAd"]), "Adını gizliyor", "", "", "", ""
    sira = ("esnek", "solo") if kuyruk == 440 else ("solo", "esnek")
    ad = next((s for s in sira if k["lig"].get(s)), None)
    l = k["lig"].get(ad) or {}
    n = l.get("g", 0) + l.get("m", 0)
    ayni, karsi = k["tanisik"]["ayni"], k["tanisik"]["karsi"]
    once = [f"birlikte {ayni[0]} G {ayni[1] - ayni[0]} M"] if ayni[1] else [f"ona karşı {karsi[0]} G {karsi[1] - karsi[0]} M"] if karsi[1] else []
    p = k["ustalik"]["puan"]
    return ((k["sampiyon"], k["rolAd"]), ", ".join([k["kimlik"].split("#")[0], *(once if not k["ben"] else [])]),
            f"{l['ad']}, {l['lp']} LP" if l else "Derecesiz", (f"%{100 * l['g'] / n:.0f} galibiyet, {n} maç" if n else "") + (" (Esnek)" if ad == "esnek" and kuyruk != 440 else ""),
            f"Ustalık {k['ustalik']['seviye']}" if p else "İlk maçı", f"{p // 1000} bin puan" if p >= 1000 else f"{p} puan" if p else "")


def canli_oku():
    """Yükleme ekranı bilgisi: program açıksa ondan (Riot'a iki kez sorulmaz), değilse doğrudan. Henüz yoksa None"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{uygulama.PORT}/api/canli", timeout=60) as y:
            m = json.load(y)
    except urllib.error.HTTPError:
        return None
    except OSError:
        try:
            m = uygulama.canli_mac(canli.simdi())
        except (lolkoc.Hata, OSError):
            return None
    return m if m and m.get("kisiler") else None


def resimler(m):
    """{adres: PNG}; inmeyen resim boş kalır"""
    yama = uygulama.oyun_verisi()["yama"]
    yol = {x for k in m["kisiler"] for x in [k["anahtar"] and f"{yama}/img/champion/{k['anahtar']}.png", *(f"img/{r[1]}" for r in k["run"][:1]), *(f"{yama}/img/spell/{b[1]}.png" for b in k["buyu"])] if x}

    def al(y):
        try:
            with urllib.request.urlopen(CDN + y, timeout=6) as c:
                return y, c.read()
        except OSError:
            return y, None
    with ThreadPoolExecutor(8) as h:
        return yama, {y: v for y, v in h.map(al, yol) if v}


def yukleme_oku(kutu):
    """Arka planda: Riot maçı yayımlayana ya da maç başlayana kadar dener, sonucu kutuya koyar."""
    bas = time.monotonic()
    while not kutu.get("bitti"):
        m = canli_oku()
        if m:
            if takimlar(m):
                kutu["resim"] = resimler(m)
                kutu["mac"] = m
                import takipci  # takipçi de bu modülü kullanır
                takipci.yaz(f"yükleme ekranı bilgisi {time.monotonic() - bas:.0f}. saniyede hazır")
            return
        time.sleep(3)


class Pencere:
    def __init__(self):
        katman.hazirla()
        self.yukleme, self.serit = katman.Katman(.95), katman.Katman(.86)
        self.cizili = {}  # pencere -> üstünde çizili olan; değişmedikçe yeniden çizilmez

    def _bas(self, pencere, icerik, ciz):
        if self.cizili.get(pencere) != icerik or not pencere.acik:
            t, x, y = ciz()
            pencere.ciz(t, x, y)
            t.sil()
            self.cizili[pencere] = icerik

    def goster(self, yer, ust, alt):
        o = max(.8, yer[3] / 1080)

        def ciz():
            olcu = katman.Tuval(1, 1, ZEMIN)
            en = max(olcu.olc(ust or "", YAZITIPI, 19 * o)[0], olcu.olc(alt, "Segoe UI", 13 * o)[0])
            olcu.sil()
            t = katman.Tuval(round(en + 26 * o), round((62 if ust else 34) * o), ZEMIN)
            if ust:
                t.yazi(12 * o, 20 * o, ust, YAZITIPI, 19 * o, YAZI)
            t.yazi(12 * o, t.h - 18 * o, alt, "Segoe UI", 13 * o, SOLUK)
            return t, yer[0] + 12, yer[1] + 12
        self._bas(self.serit, (yer, ust, alt), ciz)

    def yukleme_goster(self, yer, kutu):
        """İki takım yan yana, oyunun ortasında; oyunun boyuna göre ölçeklenir"""
        x, y, en, boy = yer

        def ciz():
            o = min(boy / 1080, en / (2 * EN + 40))
            A, B = takimlar(kutu["mac"])
            t = katman.Tuval(round(2 * EN * o), round((BASLIK + SATIR * max(len(A), len(B)) + 8) * o), ZEMIN)
            for sutun, (ad, L) in enumerate((("Senin takımın", A), ("Rakip", B))):
                self._takim(t, sutun * EN, ad, L, o, kutu)
            return t, x + (en - t.w) // 2, y + (boy - t.h) // 2
        self._bas(self.yukleme, yer, ciz)

    def _takim(self, t, sol, ad, L, o, kutu):
        yama, png = kutu["resim"]

        def yaz(x, y, metin, boy, renk=YAZI, baslik=False, en=4000):
            return t.yazi((sol + x) * o, y * o, metin, YAZITIPI if baslik else "Segoe UI", max(9, boy * o), renk, en * o) / o - sol

        def ciz(x, y, yol, boy):
            if yol in png:
                t.resim((sol + x) * o, y * o, png[yol], boy * o)
        yaz(14, BASLIK / 2 + 1, ad, 22, baslik=True)
        for i, k in enumerate(L):
            y = BASLIK + SATIR * i + SATIR / 2
            t.dolgu((sol + 14) * o, (y - SATIR / 2) * o, (EN - 28) * o, max(1, o), "#3a3934")
            if k["ben"]:
                t.dolgu(sol * o, (y - SATIR / 2) * o, 5 * o, SATIR * o, VURGU)
            (sampiyon, rol), kim, lig, oran, ustalik, puan = kisi_metni(k, kutu["mac"]["kuyruk"])
            ciz(14, y, f"{yama}/img/champion/{k['anahtar']}.png", 48)
            yaz(yaz(74, y - 11, sampiyon, 21, baslik=True) + 8, y - 10, rol, 13, SOLUK)
            yaz(74, y + 12, kim, 13, SOLUK, en=196)
            yaz(278, y - 11, lig, 15)
            yaz(278, y + 12, oran, 13, SOLUK)
            yaz(436, y - 11, ustalik, 15)
            yaz(436, y + 12, puan, 13, SOLUK)
            for j, b in enumerate(k["buyu"][:2]):
                ciz(530, y - 12 + 24 * j, f"{yama}/img/spell/{b[1]}.png", 21)
            if k["run"]:
                ciz(556, y, f"img/{k['run'][0][1]}", 32)


def calistir():
    kilit = socket.socket()
    try:
        kilit.bind(("127.0.0.1", KILIT_PORT))
    except OSError:
        return  # zaten açık
    if not acik() or tam_ekran():
        return
    son, pencere, hazir, hiz, veri, okuma, kutu = time.monotonic(), Pencere(), None, CsHizi(), None, 0, {}
    threading.Thread(target=yukleme_oku, args=(kutu,), daemon=True).start()
    while time.monotonic() - son < 300 if hazir is None else time.monotonic() - son < 30:  # yükleme ekranı uzun sürebilir; maç bitince kapanır
        if time.monotonic() - okuma >= 2:
            okuma, veri = time.monotonic(), oku()
        basladi = bool(veri) and veri["gameData"].get("gameTime", 0) >= 1
        p = benim(veri) if basladi and veri["gameData"].get("mapNumber") == 11 and veri["activePlayer"].get("riotId") else None
        if veri:
            son = time.monotonic()
        kutu["bitti"] = kutu.get("bitti") or basladi
        if p and hazir is None:
            pencere.yukleme.gizle()
            hazir = hazirlik(lolkoc.yukle(100), p["position"])
        yer = oyun_yeri()
        if yer and p:
            pencere.goster(yer, *satirlar(p, veri["gameData"]["gameTime"], hazir, hiz))
        else:
            pencere.serit.gizle()
        if yer and kutu.get("mac") and not kutu["bitti"]:
            pencere.yukleme_goster(yer, kutu)
        else:
            pencere.yukleme.gizle()
        katman.mesajlar()
        time.sleep(.5)


if __name__ == "__main__":
    calistir()
