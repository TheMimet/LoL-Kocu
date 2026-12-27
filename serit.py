"""Oyunun üstünde, tıklamayı geçiren iki pencere.

Yükleme ekranı: herkesin lig, galibiyet ve ustalık bilgisi (canli.py) oyundaki kendi kartının üstünde; adını gizleyen gizli kalır, maç başlayınca kapanır.
Oyun içi şerit: maçın hedefi, kendi CS hızın, ölüm sayın ve şampiyonunun şu anki seviyende güçlü mü zayıf mı olduğu. Yalnızca oyunun resmî Live Client Data API'sini okur; oyunun belleğine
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
from ctypes import wintypes

import canli
import istemci
import katman
import lolkoc
import meta
import oneri
import uygulama

ADRES = "https://127.0.0.1:2999/liveclientdata/allgamedata"
KILIT_PORT = 47656
OYUN_SINIFI = "RiotWindowClass"
ZEMIN, YAZI, SOLUK, VURGU = "#11110f", "#f4f0e6", "#b3ada0", "#ff4d27"
SEVIYE = {1: ("Güçlü", "#a3afff"), -1: ("Zayıf", "#ff8a6d")}  # başa baş ve belirsiz seviyelerde bir şey yazılmaz
YAZITIPI = "Bahnschrift SemiBold Condensed"
# Yükleme ekranındaki kartlar, 1920x1080'de piksel (16.12 sürümünün ekran görüntüsünden ölçüldü): sıranın ortası, iki kartın
# ve iki takımın arası; bilginin eni ve alt kenarı (şampiyon adının hemen üstü)
ORTA, ARA, SIRA_ARASI, EN, ALT = 955, 296, 523, 248, 406
EN_AZ_MAC = 5  # ortalama yazmak için bu rolde gereken maç
HEDEF = {
    "olum": "En fazla 5 ölüm", "1v1": "Bire bir dövüşten önce can, seviye ve eşya farkına bak", "yakalanma": "Görüşsüz alana tek başına girme",
    "gank": "Rakip ormancı görünmüyorken öne çıkma", "bedel": "Ejder ve Baron'dan önce ölme", "erken": "Koridorda farkı küçük tut",
    "acilis": "Dövüşe ilk giren sen olma", "eksik": "Arkadaşın ölüyken dövüşme, geri çekil", "cs": "Dövüşten sonra ilk iş dalga ya da kamp", "gorus": "Her üs dönüşünde bir totem", "kontrol": "Her üs dönüşünde kontrol totemi",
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


def seviye_durumu(p):
    """Oyuncunun şampiyonu için dört seviye dilimindeki durum (oneri.seviye_gucu); bilinmiyorsa None"""
    ad = uygulama.sampiyonlar()[1].get(p.get("rawChampionName", "").rsplit("_", 1)[-1].lower(), ("",))[0]
    g = oneri.seviye_gucu(p["position"], ad, meta.yukle()) if ad and p["position"] in lolkoc.ROL else None
    return g and g["durum"]


def seviye_yazisi(p, durum):
    """(yazı, renk): şampiyon şu anki seviyesinde güçlü ya da zayıfsa"""
    d = meta.seviye_dilimi(p.get("level", 0))
    if not durum or durum[d] not in SEVIYE:
        return None
    ad, renk = SEVIYE[durum[d]]
    return f"{ad} seviyendesin ({('1-5', '6-10', '11-15', '16+')[d]})", renk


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


def kartlar(m, kayit):
    """[(oyuncu, takım sırası, kaçıncı kart, takımdaki kart sayısı)]. Yerler oyunun kendi kaydından okunur, çünkü Riot rolleri vermez,
    tahminimiz yanlışsa bilgi başkasının kartına yazılırdı. Kayıt bu maça ait değilse ya da iki takımlı bir mod değilse None"""
    yer, sayi = {}, {"Order": 0, "Chaos": 0}
    for takim, no, sampiyon in re.findall(r"Team(Order|Chaos) (\d+)\).* Champion\((\w+)\)", kayit):
        yer[takim, sampiyon.lower()] = int(no)
        sayi[takim] = max(sayi[takim], int(no) + 1)
    sonuc = []
    for k in m["kisiler"]:
        takim = "Order" if k["takim"] == 100 else "Chaos"
        if k["anahtar"]:  # programın henüz tanımadığı yeni şampiyon atlanır
            if (takim, k["anahtar"].lower()) not in yer:
                return None
            sonuc.append((k, int(takim == "Chaos"), yer[takim, k["anahtar"].lower()], sayi[takim]))
    return sonuc if sonuc and max(sayi.values()) <= 5 else None


def oyun_kaydi():
    """Oyunun en son açılışta yazdığı kayıt dosyası"""
    try:
        return max((istemci.kilit_dosyasi().parent / "Logs" / "GameLogs").glob("*/*_r3dlog.txt")).read_text(encoding="utf-8", errors="ignore")
    except (OSError, ValueError):
        return ""


def kisi_metni(k, kuyruk=0):
    """Bir oyuncunun kartına yazılacaklar; şampiyon, ad, rün ve büyüler kartta zaten var"""
    if k["lig"] is None:
        return ["Adını gizliyor"]
    sira = ("esnek", "solo") if kuyruk == 440 else ("solo", "esnek")
    ad = next((s for s in sira if k["lig"].get(s)), None)
    l = k["lig"].get(ad) or {}
    n = l.get("g", 0) + l.get("m", 0)
    ayni, karsi = k["tanisik"]["ayni"], k["tanisik"]["karsi"]
    p = k["ustalik"]["puan"]
    return [x for x in (
        f"{l['ad']}, {l['lp']} LP" if l else "Derecesiz",
        n and f"%{100 * l['g'] / n:.0f} galibiyet, {n} maç" + (" (Esnek)" if ad == "esnek" and kuyruk != 440 else ""),
        f"Ustalık {k['ustalik']['seviye']}, " + (f"{p // 1000} bin puan" if p >= 1000 else f"{p} puan") if p else "Bu şampiyonla ilk maçı",
        not k["ben"] and (f"Birlikte {ayni[0]} G {ayni[1] - ayni[0]} M" if ayni[1] else karsi[1] and f"Ona karşı {karsi[0]} G {karsi[1] - karsi[0]} M")) if x]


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


def yukleme_oku(kutu):
    """Arka planda: Riot maçı yayımlayana ya da maç başlayana kadar dener, sonucu kutuya koyar."""
    bas, m = time.monotonic(), None
    while not kutu.get("bitti"):
        m = m or canli_oku()
        k = m and kartlar(m, oyun_kaydi())
        if k:
            kutu["kart"] = [(kisi_metni(kisi, m["kuyruk"]), *yer) for kisi, *yer in k]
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

    def goster(self, yer, ust, alt, seviye=None):
        """seviye: seviye_yazisi(); alt satırın başında, kendi renginde"""
        o = max(.8, yer[3] / 1080)
        metin, renk = seviye or ("", SOLUK)

        def ciz():
            olcu = katman.Tuval(1, 1, ZEMIN)
            bas = olcu.olc(metin, "Segoe UI", 13 * o)[0] + 14 * o if metin else 0
            en = max(olcu.olc(ust or "", YAZITIPI, 19 * o)[0], bas + olcu.olc(alt, "Segoe UI", 13 * o)[0])
            olcu.sil()
            t = katman.Tuval(round(en + 26 * o), round((62 if ust else 34) * o), ZEMIN)
            if ust:
                t.yazi(12 * o, 20 * o, ust, YAZITIPI, 19 * o, YAZI)
            if metin:
                t.yazi(12 * o, t.h - 18 * o, metin, "Segoe UI", 13 * o, renk)
            t.yazi(12 * o + bas, t.h - 18 * o, alt, "Segoe UI", 13 * o, SOLUK)
            return t, yer[0] + 12, yer[1] + 12
        self._bas(self.serit, (yer, ust, alt, seviye), ciz)

    def yukleme_goster(self, yer, kart):
        """Her oyuncunun bilgisi kendi kartında, şampiyon adının üstünde; oyunun boyuna göre ölçeklenir"""
        x, y, en, boy = yer
        o = min(boy / 1080, en / 1920)

        def ciz():
            t = katman.Tuval(en, boy)
            h = (16 + 26 + 19 * (max(len(m) for m, *_ in kart) - 1)) * o  # kutular eşit boyda dursun
            for metin, sira, i, n in kart:
                orta = en / 2 + (ORTA - 960 + ARA * (i - (n - 1) / 2)) * o
                ust = boy / 2 + (ALT + SIRA_ARASI * sira - 540) * o - h
                t.dolgu(orta - EN / 2 * o, ust, EN * o, h, ZEMIN)
                satir = ust + (h - (26 + 19 * (len(metin) - 1)) * o) / 2
                for j, m in enumerate(metin):
                    bicim = (YAZITIPI, 22 * o) if j == 0 else ("Segoe UI", max(9, 14 * o))
                    t.yazi(orta - t.olc(m, *bicim)[0] / 2, satir + (13 if j == 0 else 16 + 19 * j) * o, m, *bicim, SOLUK if j else YAZI)
            return t, x, y
        self._bas(self.yukleme, yer, ciz)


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
            hazir = {**hazirlik(lolkoc.yukle(100), p["position"]), "seviye": seviye_durumu(p)}
        yer = oyun_yeri()
        if yer and p:
            pencere.goster(yer, *satirlar(p, veri["gameData"]["gameTime"], hazir, hiz), seviye_yazisi(p, hazir["seviye"]))
        else:
            pencere.serit.gizle()
        if yer and kutu.get("kart") and not kutu["bitti"]:
            pencere.yukleme_goster(yer, kutu["kart"])
        else:
            pencere.yukleme.gizle()
        katman.mesajlar()
        time.sleep(.5)


if __name__ == "__main__":
    calistir()
