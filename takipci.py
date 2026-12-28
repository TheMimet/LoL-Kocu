"""Arka plan takipçisi: LoL istemcisi açılınca LoL Koçu'nu, maç aranınca şampiyon seçimi penceresini, maç başlayınca (açıksa) oyun içi şeridi açar, maç bitince yeni maçları indirir.

Çalışan programların adına bakar; istemciye yalnızca hangi aşamada olduğunu ve maç bitince hangi hesabın açık olduğunu sorar.
"""
import ctypes
import socket
import subprocess
import sys
import time
from ctypes import wintypes
from datetime import datetime

import guncelleme
import istemci
import lolkoc
import secim
import serit
import uygulama

ISTEMCI, OYUN = "leagueclientux.exe", "league of legends.exe"
KILIT_PORT = 47654
DENEME = (60, 180, 420)  # maç bitiminden kaç saniye sonra yeni maça bakılacağı
SERIT_DENEME = 5  # oyun içi pencere bir maçta en çok kaç kez açılır; sürekli kapanan pencere bilgisayarı yormasın


class Surec(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("pid", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("pri", wintypes.LONG), ("flags", wintypes.DWORD),
                ("ad", wintypes.WCHAR * 260)]


def calisanlar():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for f in (k.Process32FirstW, k.Process32NextW):
        f.argtypes = [wintypes.HANDLE, ctypes.POINTER(Surec)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    liste, s = k.CreateToolhelp32Snapshot(2, 0), Surec(dwSize=ctypes.sizeof(Surec))
    adlar, var = set(), k.Process32FirstW(liste, ctypes.byref(s))
    while var:
        adlar.add(s.ad.lower())
        var = k.Process32NextW(liste, ctypes.byref(s))
    k.CloseHandle(liste)
    return adlar


class Takip:
    """Program listesindeki değişimleri 'ac' ve 'indir' işlerine çevirir."""
    def __init__(self):
        self.istemci = self.oyun = False
        self.bekleyen, self.serit = [], 0  # serit: bu maçta oyun içi pencere daha kaç kez açılabilir

    def adim(self, adlar, simdi):
        isler = []
        istemci, oyun = ISTEMCI in adlar, OYUN in adlar
        if istemci and not self.istemci:
            isler.append("ac")
        if oyun:
            if not self.oyun:
                self.serit = SERIT_DENEME
            if self.serit:
                isler.append("serit")
        if self.oyun and not oyun:
            self.bekleyen = [simdi + s for s in DENEME]
        self.istemci, self.oyun = istemci, oyun
        if self.bekleyen and simdi >= self.bekleyen[0]:
            self.bekleyen.pop(0)
            isler.append("indir")
        return isler


def yaz(mesaj):
    dosya = lolkoc.KOK / "takipci.log"
    eski = dosya.read_text(encoding="utf-8").splitlines()[-199:] if dosya.exists() else []
    dosya.write_text("\n".join([*eski, f"{datetime.now():%d.%m.%Y %H:%M:%S} {mesaj}"]) + "\n", encoding="utf-8")


def ac(betik, *ek):
    """Kurulu programda tek exe vardır, geliştirirken betikler doğrudan çalışır."""
    komut = [sys.executable, *([betik[:-3]] if betik != "uygulama.py" else [])] if lolkoc.PAKET else [sys.executable, str(lolkoc.KOD / betik)]
    return subprocess.Popen([*komut, *ek], cwd=lolkoc.KOK)


class SecimPenceresi:
    """Maç aranmaya başlayınca seçim penceresini açar; pencere seçim bitince kendisi kapanır."""
    def __init__(self):
        self.pencere, self.hak = None, SERIT_DENEME

    def adim(self, adlar):
        if ISTEMCI not in adlar or OYUN in adlar or not secim.acik():
            return
        if istemci.evre() not in secim.EVRE:
            self.hak = SERIT_DENEME
        elif self.hak and not (self.pencere and self.pencere.poll() is None):
            self.pencere = ac("secim.py")
            self.hak -= 1


def program_acik():
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", uygulama.PORT)) == 0


def calistir():
    kilit = socket.socket()
    try:
        kilit.bind(("127.0.0.1", KILIT_PORT))
    except OSError:
        return  # takipçi zaten çalışıyor
    yaz(f"takipçi başladı ({guncelleme.SURUM})")
    guncelleme.baslat()
    takip, pencere, tam, secim_penceresi = Takip(), None, False, SecimPenceresi()
    takip.istemci = "--devam" in sys.argv  # yeniden başlarken kullanıcının kapattığı pencereyi açma
    while True:
        if uygulama.kod_ani() != uygulama.SURUM and not takip.bekleyen:  # program güncellendi: yeni kodla yeniden başla
            kilit.close()
            ac("takipci.py", "--devam")
            return
        adlar = calisanlar()
        if guncelleme.HAZIR and not takip.bekleyen and not {ISTEMCI, OYUN} & adlar and not program_acik():
            try:
                if guncelleme.kendiliginden():
                    yaz(f"{guncelleme.HAZIR['surum']} sürümü kuruluyor")
            except (lolkoc.Hata, OSError) as e:
                yaz(f"güncelleme olmadı: {e}")
        try:
            secim_penceresi.adim(adlar)
        except Exception as e:
            serit.bir_kez(f"seçim penceresi açılamadı: {type(e).__name__}: {e}")
        for i in takip.adim(adlar, time.time()):
            try:
                if i == "ac" and not program_acik():
                    ac("uygulama.py", "--once")
                    yaz("LoL açıldı, program başlatıldı")
                elif i == "serit" and serit.acik() and not (pencere and pencere.poll() is None):  # kapandıysa ya da maç sırasında açıldıysa da
                    if serit.tam_ekran():
                        if not tam:
                            yaz("oyun Tam Ekran'da olduğu için oyun üstü pencere açılmadı")
                        tam = True
                        continue
                    yaz("oyun üstü pencere açıldı" if takip.serit == SERIT_DENEME else "oyun üstü pencere kapanmıştı, yeniden açıldı")
                    pencere, tam = ac("serit.py"), False
                    takip.serit -= 1
                elif i == "indir":
                    istemci.hesap_esle()  # maç hangi hesapla oynandıysa onunki indirilir
                    yeni = lolkoc.api_topla(10) + uygulama.kargasa_topla()
                    yaz(f"maç sonrası: {yeni} yeni maç")
                    if yeni:
                        takip.bekleyen = []
            except Exception as e:  # tek bir iş bozulunca takipçi kapanmasın: sonraki maçta şerit de açılmazdı
                yaz(f"olmadı: {type(e).__name__}: {e}")
        time.sleep(4)


if __name__ == "__main__":
    calistir()
