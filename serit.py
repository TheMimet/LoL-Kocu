"""Oyun içi şerit: maçın hedefi, kendi CS hızın ve ölüm sayın. Oyunun sol üst köşesinde, tıklamayı geçiren küçük bir pencere.

Yalnızca oyunun resmî Live Client Data API'sini okur; oyunun belleğine ve penceresine dokunmaz. Hedef ve ortalamalar maçtan
önce bellidir. Rakip bilgisi, bekleme süresi ya da "şimdi şunu yap" uyarısı gösterilmez (Riot kuralları).
"""
import ctypes
import json
import re
import socket
import ssl
import time
import urllib.request
from ctypes import wintypes

import istemci
import lolkoc
import uygulama

ADRES = "https://127.0.0.1:2999/liveclientdata/allgamedata"
KILIT_PORT = 47656
OYUN_SINIFI = "RiotWindowClass"
ZEMIN, YAZI, SOLUK = "#11110f", "#f4f0e6", "#b3ada0"
EN_AZ_MAC = 5  # ortalama yazmak için bu rolde gereken maç
HEDEF = {
    "olum": "En fazla 5 ölüm", "1v1": "Bire bir dövüşten önce can, seviye ve eşya farkına bak", "yakalanma": "Görüşsüz alana tek başına girme",
    "gank": "Rakip ormancı görünmüyorken öne çıkma", "bedel": "Ejder ve Baron'dan önce ölme", "erken": "Koridorda farkı küçük tut",
    "cs": "Dövüşten sonra ilk iş dalga ya da kamp", "gorus": "Her üs dönüşünde bir totem", "kontrol": "Her üs dönüşünde kontrol totemi",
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
    """Oyun öndeyse sol üst köşesi, değilse None"""
    u = ctypes.windll.user32
    pencere, ad = u.GetForegroundWindow(), ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wintypes.HWND(pencere), ad, 64)
    if ad.value != OYUN_SINIFI:
        return None
    n = wintypes.POINT(0, 0)
    u.ClientToScreen(wintypes.HWND(pencere), ctypes.byref(n))
    return n.x, n.y


class Pencere:
    def __init__(self):
        import tkinter as tk
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        self.kok = k = tk.Tk()
        k.withdraw()
        k.overrideredirect(True)
        k.attributes("-topmost", True, "-alpha", .86)
        k.configure(bg=ZEMIN)
        ic = tk.Frame(k, bg=ZEMIN, padx=12, pady=7)
        ic.pack()
        self.ust = tk.Label(ic, bg=ZEMIN, fg=YAZI, font=("Bahnschrift SemiBold Condensed", 14), anchor="w")
        self.alt = tk.Label(ic, bg=ZEMIN, fg=SOLUK, font=("Segoe UI", 10), anchor="w")
        self.alt.pack(fill="x", side="bottom")
        k.update_idletasks()
        # Tıklama ve klavye oyunda kalır: katmanlı, geçirgen, odak almayan, görev çubuğunda görünmeyen pencere
        u, no = ctypes.windll.user32, int(k.wm_frame(), 16)
        u.SetWindowLongW(wintypes.HWND(no), -20, u.GetWindowLongW(wintypes.HWND(no), -20) | 0x80000 | 0x20 | 0x8000000 | 0x80)

    def goster(self, yer, ust, alt):
        self.ust.config(text=ust or "")
        self.ust.pack(fill="x", side="top") if ust else self.ust.pack_forget()
        self.alt.config(text=alt)
        self.kok.geometry(f"+{yer[0] + 12}+{yer[1] + 12}")
        self.kok.deiconify()

    def gizle(self):
        self.kok.withdraw()


def calistir():
    kilit = socket.socket()
    try:
        kilit.bind(("127.0.0.1", KILIT_PORT))
    except OSError:
        return  # şerit zaten açık
    if not acik() or tam_ekran():
        return
    son, pencere, hazir, hiz, veri, okuma = time.monotonic(), None, None, CsHizi(), None, 0
    while time.monotonic() - son < 300 if hazir is None else time.monotonic() - son < 30:  # yükleme ekranı uzun sürebilir; maç bitince kapanır
        if time.monotonic() - okuma >= 2:
            okuma, veri = time.monotonic(), oku()
        p = benim(veri) if veri and veri["gameData"].get("mapNumber") == 11 and veri["activePlayer"].get("riotId") else None
        if veri:
            son = time.monotonic()
        if p and hazir is None:
            hazir, pencere = hazirlik(lolkoc.yukle(100), p["position"]), Pencere()
        if pencere:
            yer = oyun_yeri() if p else None
            if yer:
                pencere.goster(yer, *satirlar(p, veri["gameData"]["gameTime"], hazir, hiz))
            else:
                pencere.gizle()
            pencere.kok.update()
        time.sleep(.5)


if __name__ == "__main__":
    calistir()
