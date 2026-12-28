"""Şampiyon seçiminde LoL istemcisinin yanında duran, tıklamayı geçiren küçük pencere.

Ban sırasında en uygun ban adayını, seçimde sana uyan şampiyonları, kilitleyince rakibe dair notu büyük yazar; her zaman yanında başka
seçenekler de vardır ve kararı oyuncu verir (Riot kuralları). Yalnızca istemcide zaten görünen seçimi okur, istemciye hiçbir şey göndermez.
Takipçi maç aranırken açar ki seçim başlayınca kayıtlar hazır olsun; seçim bitince kapanır.
"""
import ctypes
import socket
import threading
import time
import urllib.request
from collections import Counter
from ctypes import wintypes

import aram
import istemci
import katman
import lolkoc
import meta
import oneri
import serit
import uygulama
from serit import ALTIN, CIZGI, KENAR, KOTU, METIN, SOLUK, YAZI, YAZITIPI

KILIT_PORT = 47657
EVRE = ("Matchmaking", "ReadyCheck", "ChampSelect")  # bu aşamalarda açık kalır
EN, BOSLUK = 300, 8  # panelin eni ve istemciyle arası (istemci 720 piksel boyundayken)
UST, ALT_RENK = "#0d1a2af4", "#010a13fa"  # masaüstünün üstünde de okunsun diye oyundakinden az saydam
SIRA_RENK = "#b8321a"
CARP = 11  # Çarp büyüsünün numarası


def acik():
    return lolkoc.ayarlar().get("SECIM", "1") == "1"


def rol_bul(s, maclar):
    """İstemcinin verdiği rol; rol verilmeyen ama ban olan seçimde en çok oynanan rol. ARAM gibi modlarda boş"""
    if s["rol"] or not s["yasakVar"]:
        return s["rol"]
    return next((r for r, _ in Counter(r["ben"]["rol"] for r in maclar).most_common(1)), "")


def uyarilar(s, rol, veri, denge):
    """Geç kalınca düzeltilemeyen, gözden kolay kaçan şeyler"""
    ad, sonuc = lambda k: veri["sampiyon"][k][0], []
    if s["yasakta"]:
        if s["yasaklanan"] and s["yasaklanan"] == s["ben"]:
            sonuc.append(f"{ad(s['ben'])} senin oynamak istediğin şampiyon")
        elif s["yasaklanan"] in s["niyet"]:
            sonuc.append(f"Takım arkadaşın {ad(s['yasaklanan'])} oynamak istiyor")
        return sonuc
    if s["secebilir"] and s["ben"] in s["kapali"]:
        sonuc.append(f"{ad(s['ben'])} artık seçilemiyor")
    if all(s["buyuler"]) and s["buyuler"] and s["rol"] and str(CARP) in veri["buyu"]:
        carp = veri["buyu"][str(CARP)][0]
        if (rol == "JUNGLE") != (CARP in s["buyuler"]):
            sonuc.append(f"{carp} büyüsü seçili değil" if rol == "JUNGLE" else f"{carp} seçili ama ormancı değilsin")
    if s["secebilir"] and denge and max(denge[:2]) >= .65:
        tur = ("fiziksel", "büyü") if denge[0] > denge[1] else ("büyü", "fiziksel")
        sonuc.append(f"Takımının hasarı ağırlıkla {tur[0]}, {tur[1]} hasarı dengeler")
    return sonuc


def aram_icerik(s, veri):
    """ARAM'da: elindeki ve değiştirebileceğin şampiyonlardan üçü; değiştirecek kimse yoksa elindekinin rün, büyü ve eşyaları"""
    maclar = aram.yukle()
    L = aram.adaylar(s, maclar, veri)
    if not L:
        return None
    satir = [(x["anahtar"], x["ad"] + (" (sende)" if x["sende"] else ""), next(iter(x["iyi"] + x["kotu"]), "Bu şampiyon için yeterli ARAM maçı yok")) for x in L[:3]]
    ben = next((x for x in L if x["sende"]), None)
    if ben and ben["sayfalar"]:
        satir.append((None, "Rün", f"{ben['sayfalar'][0]['anaRun'][0][0]} + {ben['sayfalar'][0]['yan'][0]}"))
    if ben and ben["donanim"]["buyu"]:
        satir.append((None, "Büyüler", " + ".join(b[0] for b in ben["donanim"]["buyu"][0][0])))
    if ben and len(L) == 1 and ben["donanim"]["esya"]:
        satir.append((None, "Sık bitirilen eşyalar", ", ".join(e[1] for e, _ in ben["donanim"]["esya"][:3])))
    if h := aram.hedef(maclar):
        satir.append((None, "Hedefin", aram.HEDEF[h]))
    return "Seçebileceklerin" if len(L) > 1 else "Maça hazırlık", False, uyarilar(s, "", veri, oneri.hasar_dengesi({*s["takim"], s["ben"]}, meta.yukle())), satir


def icerik(s, maclar, veri):
    """Panelde yazacaklar: (başlık, sıra sende mi, uyarılar, satırlar). Satır: (şampiyon ya da None, ad, açıklama); şampiyonlu ilk satır büyük çizilir."""
    if s["aram"]:
        return aram_icerik(s, veri)
    rol = rol_bul(s, maclar)
    if rol not in oneri.HAVUZ:
        return None
    if s["yasakta"]:
        atla = {*s["kapali"], *s["niyet"], s["ben"]}
        L = [x for x in oneri.guclular(rol, maclar, veri, s["ben"], 40)["ban"] if x["anahtar"] not in atla][:3]
        baslik = "Ban sırası sende" if s["sira"] == "yasak" else "Ban adayların"
        return baslik, s["sira"] == "yasak", uyarilar(s, rol, veri, None), [(x["anahtar"], x["ad"], x["neden"][0]) for x in L]
    v = oneri.oner(rol, s["rakip"], maclar, veri, s["kapali"], s["ben"], s["rakipler"], s["takim"])
    uyari = uyarilar(s, rol, veri, v["denge"]["takim"])
    if s["secebilir"] or not s["ben"]:
        baslik = "Seçim sırası sende" if s["sira"] == "secim" else "Sana uygun şampiyonlar"
        return baslik, s["sira"] == "secim", uyari, [(x["anahtar"], x["ad"], next(iter(x["iyi"]), x["plan"])) for x in v["secenekler"][:3]]
    satir = []
    if s["rakip"]:
        satir.append((s["rakip"], f"Karşında {v['rakip']}", v["uyari"] or next(iter(v["ipuclari"]), "")))
    x = next((x for x in v["secenekler"] if x["anahtar"] == s["ben"]), None)
    if x and x["sayfalar"]:
        satir.append((None, "Rün", f"{x['sayfalar'][0]['anaRun'][0][0]} + {x['sayfalar'][0]['yan'][0]}"))
    if x and x["donanim"]["buyu"]:
        satir.append((None, "Büyüler", " + ".join(b[0] for b in x["donanim"]["buyu"][0][0])))
    h = uygulama.hedef(maclar, rol)
    if h and h["kod"] in serit.HEDEF:
        satir.append((None, "Hedefin", serit.HEDEF[h["kod"]]))
    return "Maça hazırlık", False, uyari, satir


def resim(k):
    """Şampiyon resminin bu bilgisayardaki yeri"""
    return lolkoc.KOK / "resim" / f"{k}.png"


def resim_indir(k, yama):
    """Resmi bir kez indirir; indiyse True. Resim yoksa panel onsuz çizilir."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{oneri.DDRAGON}/cdn/{yama}/img/champion/{k}.png", headers={"User-Agent": "lolkoc/1.0"}), timeout=5) as y:
            veri = y.read()
        resim(k).parent.mkdir(exist_ok=True)
        gecici = resim(k).with_suffix(".tmp")
        gecici.write_bytes(veri)
        gecici.replace(resim(k))
        return True
    except OSError:
        return False


class Izleyici:
    """Seçimi arka planda okur ve panelin içeriğini hazırlar; çizen yer yalnız son içeriği alır."""
    def __init__(self):
        self.maclar = self.veri = self.son = self.icerik = None
        self.bitti, self.sira, self.denenen = False, False, set()

    def resimle(self, i):
        """Resmi inmiş satırlara dosyanın yerini ekler"""
        baslik, sira, uyari, satir = i
        return baslik, sira, uyari, [(k and str(resim(k)) if k and resim(k).exists() else None, bool(k), ad, metin) for k, ad, metin in satir]

    def adim(self):
        s = istemci.secim()
        if s is None:
            self.son = self.icerik = None
            self.bitti = istemci.evre() not in EVRE
            if self.bitti or self.maclar is not None:
                return
        if self.maclar is None:  # maç aranırken bir kez; seçim başlayınca beklenmez
            self.veri, self.maclar = uygulama.oyun_verisi(), lolkoc.yukle(100)
            return
        s = uygulama.secim_adlari(s, self.veri["no"])
        if s == self.son:
            return
        i = icerik(s, self.maclar, self.veri)
        self.son, self.sira = s, bool(i and i[1])
        self.icerik = i and self.resimle(i)
        eksik = [k for k, *_ in i[3] if k and not resim(k).exists() and k not in self.denenen] if i else []
        self.denenen |= set(eksik)
        if any([resim_indir(k, self.veri["yama"]) for k in eksik]):
            self.icerik = self.resimle(i)

    def calis(self):
        while not self.bitti:
            try:
                self.adim()
            except Exception as e:
                serit.bir_kez(f"şampiyon seçimi okunamadı: {type(e).__name__}: {e}")
            time.sleep(.5)


def istemci_yeri():
    """(istemci penceresi, ekranın görev çubuğu dışında kalan yeri, istemci önde mi); kapalı ya da simge durumundaysa None"""
    u = ctypes.windll.user32
    for f in (u.FindWindowW, u.GetForegroundWindow, u.MonitorFromWindow):
        f.restype = ctypes.c_void_p
    n = wintypes.HWND(u.FindWindowW("RCLIENT", "League of Legends"))
    if not n.value or u.IsIconic(n) or not u.IsWindowVisible(n):
        return None

    class Ekran(ctypes.Structure):
        _fields_ = [("boy", wintypes.DWORD), ("tum", wintypes.RECT), ("is_", wintypes.RECT), ("bayrak", wintypes.DWORD)]
    r, e = wintypes.RECT(), Ekran(ctypes.sizeof(Ekran))
    u.GetWindowRect(n, ctypes.byref(r))
    if not u.GetMonitorInfoW(wintypes.HANDLE(u.MonitorFromWindow(n, 2)), ctypes.byref(e)):
        return None
    dort = lambda x: (x.left, x.top, x.right, x.bottom)
    return dort(r), dort(e.is_), u.GetForegroundWindow() == n.value


def olcek(yer, ekran):
    """Panelin büyüklüğü: istemciyle orantılı; istemcinin yanındaki boşluğa az farkla sığmıyorsa oraya göre küçülür"""
    o = min(2, max(.8, (yer[3] - yer[1]) / 720))
    bos = (max(yer[0] - ekran[0], ekran[2] - yer[2]) - 2 * BOSLUK) / EN
    return bos if .8 <= bos < o else o


def yerlestir(yer, ekran, w, h):
    """Sağdaki, olmazsa soldaki boşluk; ikisi de darsa ekranın sağ kenarında, istemcinin alt köşesi (üstte rakiplerin seçimleri var)"""
    for x, sigar in ((yer[2] + BOSLUK, ekran[2] - yer[2] >= w + 2 * BOSLUK), (yer[0] - BOSLUK - w, yer[0] - ekran[0] >= w + 2 * BOSLUK)):
        if sigar:
            return x, max(ekran[1], min(yer[1], ekran[3] - h))
    return ekran[2] - w - BOSLUK, min(yer[3], ekran[3]) - h - BOSLUK


def bol(t, metin, boy, en, satir):
    """Yazıyı en çok bu kadar satıra böler; sığmayanı son satırda üç noktayla biter"""
    L, kelimeler = [""], metin.split()
    for i, k in enumerate(kelimeler):
        yeni = f"{L[-1]} {k}".strip()
        if L[-1] and t.olc(yeni, METIN, boy)[0] > en:
            if len(L) == satir:
                L[-1] = " ".join([L[-1], *kelimeler[i:]])
                break
            L.append(k)
        else:
            L[-1] = yeni
    return [x for x in L if x]


def ciz(i, o):
    """icerik() sonucunun çizili hali (Tuval)"""
    baslik, sira, uyari, satir = i
    en, kenar = round(EN * o), 12 * o
    c = katman.Tuval(1, 1)
    uyari = [bol(c, u, 14 * o, en - 2 * kenar - 20 * o, 2) for u in uyari]
    kutu = []  # (resim, resim boyu, ad, açıklama satırları, satırın boyu)
    for j, (dosya, sampiyon, ad, metin) in enumerate(satir):
        r = (76 if j == 0 else 40) * o if sampiyon else 0
        m = bol(c, metin, 13 * o, en - 2 * kenar - (r and r + 10 * o), 3 if j == 0 and sampiyon else 2)
        kutu.append((dosya, r, ad, m, max(r, (30 if r and j == 0 else 21) * o + 17 * o * len(m)) + 14 * o))
    c.sil()
    ust = 38 * o
    t = katman.Tuval(en, round(ust + sum(18 * o * len(u) + 14 * o for u in uyari) + sum(k[4] for k in kutu)))
    t.panel(0, 0, t.w, t.h, UST, ALT_RENK, KENAR)
    if sira:
        t.dolgu(0, 0, t.w, ust, SIRA_RENK)
    t.baklava(kenar + 5 * o, ust / 2, 5 * o, YAZI if sira else ALTIN)
    t.yazi(kenar + 18 * o, ust / 2, baslik, YAZITIPI, 21 * o, YAZI)
    y = ust
    for u in uyari:
        h = 18 * o * len(u) + 14 * o
        t.dolgu(1, y, t.w - 2, h, "#ff9a6b2e")
        t.baklava(kenar + 5 * o, y + 16 * o, 4 * o, KOTU)
        for j, m in enumerate(u):
            t.yazi(kenar + 18 * o, y + (16 + 18 * j) * o, m, METIN, 14 * o, KOTU, en - 2 * kenar - 18 * o)
        y += h
    for j, (dosya, r, ad, m, h) in enumerate(kutu):
        if j:
            t.dolgu(1, y, t.w - 2, 1, CIZGI)
        x, buyuk = kenar + (r and r + 10 * o), r and j == 0
        if r:
            t.dolgu(kenar, y + 7 * o, r, r, CIZGI)
            if dosya:
                try:
                    t.resim(dosya, kenar, y + 7 * o, r, r)
                except OSError:  # dosya bozuk: panel resimsiz de işe yarar
                    pass
        t.yazi(x, y + (22 if buyuk else 17) * o, ad, YAZITIPI, (30 if buyuk else 19) * o, YAZI if r else ALTIN, en - x - kenar)
        for n, metin in enumerate(m):
            t.yazi(x, y + ((46 if buyuk else 36) + 17 * n) * o, metin, METIN, 13 * o, SOLUK if r else YAZI, en - x - kenar)
        y += h
    return t


class Pencere:
    def __init__(self):
        katman.hazirla()
        self.katman, self.cizili = katman.Katman(), None

    def adim(self, yer, i, sira):
        """İstemci öndeyken gösterir; sıra oyuncudaysa başka pencere öndeyken de"""
        if not yer or not i or not i[3] and not i[2] or not (yer[2] or sira):
            return self.katman.gizle()
        if self.cizili == (yer[:2], i) and self.katman.acik:
            return
        t = ciz(i, olcek(*yer[:2]))
        try:
            self.katman.ciz(t, *map(round, yerlestir(*yer[:2], t.w, t.h)))
        finally:
            t.sil()
        self.cizili = yer[:2], i


def calistir():
    """Seçim bitene ya da maç araması durana kadar çalışır."""
    kilit = socket.socket()
    try:
        kilit.bind(("127.0.0.1", KILIT_PORT))
    except OSError:
        return  # zaten açık
    izle, pencere, hata, tur = Izleyici(), None, 0, 0
    threading.Thread(target=izle.calis, daemon=True).start()
    while hata < 20 and not izle.bitti:
        try:
            pencere = pencere or Pencere()
            if tur % 20 == 0:
                if not acik():
                    return
                pencere.katman.uste()
            pencere.adim(istemci_yeri(), izle.icerik, izle.sira)
            katman.mesajlar()
            tur, hata = tur + 1, 0
            time.sleep(.2)
        except Exception as e:  # ekran kilitlenince çizim bir süre başarısız olabilir
            hata += 1
            serit.bir_kez(f"seçim penceresi çizilemedi: {type(e).__name__}: {e}")
            time.sleep(1)


if __name__ == "__main__":
    calistir()
