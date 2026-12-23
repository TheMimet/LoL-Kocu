"""Otomatik güncelleme: GitHub'daki son sürümü arka planda indirir, doğrular, kurulum dosyasını sessizce çalıştırır.
Yalnızca kurulmuş (paketlenmiş) programda çalışır; yeni sürüm çıkarmak için SURUM'u artırıp GitHub'a göndermek yeter."""
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.request

import lolkoc

SURUM = "1.2.0"
SON = "https://api.github.com/repos/TheMimet/LoL-Kocu/releases/latest"
ARALIK = 30 * 60
HAZIR = {}  # {"surum", "dosya", "ozet"}: indirilmiş ve doğrulanmış yeni sürüm


def sayilar(surum):
    return tuple(map(int, surum.split(".")))


def _ac(adres):
    return urllib.request.urlopen(urllib.request.Request(adres, headers={"User-Agent": "lolkoc/1.0"}), timeout=30)


def _saglam(dosya, ozet):
    return dosya.exists() and hashlib.sha256(dosya.read_bytes()).hexdigest() == ozet


def denetle():
    """Yeni sürüm varsa indirir ve HAZIR'a yazar."""
    with _ac(SON) as y:
        yayin = json.load(y)
    surum = yayin["tag_name"].removeprefix("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", surum) or sayilar(surum) <= sayilar(SURUM):
        return
    ek = next((e for e in yayin["assets"] if e["name"].endswith(".exe")), None)
    if not ek or not (ek.get("digest") or "").startswith("sha256:"):
        return
    ozet, klasor = ek["digest"][7:], lolkoc.KOK / "guncelleme"
    dosya = klasor / f"LoL-Kocu-Kurulum-{surum}.exe"
    if not _saglam(dosya, ozet):
        klasor.mkdir(exist_ok=True)
        gecici = klasor / f"{surum}-{os.getpid()}.tmp"  # pencere ve takipçi aynı anda indirebilir
        try:
            with _ac(ek["browser_download_url"]) as y:
                gecici.write_bytes(y.read())
            if not _saglam(gecici, ozet):
                raise OSError("indirilen güncelleme bozuk")
            gecici.replace(dosya)
        finally:
            gecici.unlink(missing_ok=True)
        for eski in klasor.glob("*.exe"):
            if eski != dosya:
                eski.unlink(missing_ok=True)
    HAZIR.update(surum=surum, dosya=dosya, ozet=ozet)


def baslat():
    """Açılışta ve sonra yarım saatte bir bakar."""
    def dongu():
        while True:
            try:
                denetle()
            except (OSError, ValueError, KeyError):  # internet yoksa bir sonraki turda yeniden dener
                pass
            time.sleep(ARALIK)
    if lolkoc.PAKET:
        threading.Thread(target=dongu, daemon=True).start()


def kur(ac):
    """Kurulumu başlatır; kurulum programı kapatıp yeniler, takipçiyi (ac ise pencereyi de) yeniden açar."""
    if not HAZIR or not _saglam(HAZIR["dosya"], HAZIR["ozet"]):
        raise lolkoc.Hata("Güncelleme henüz hazır değil.")
    subprocess.Popen([str(HAZIR["dosya"]), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/AC={int(ac)}"])


def kendiliginden(ac=False):
    """Kimse kullanmıyorken takipçi ya da açık pencere (ac) kurar. Her sürüm bir kez denenir: kurulum olmazsa sürekli yinelenmez."""
    iz = lolkoc.KOK / "guncelleme" / "denenen.txt"
    if not HAZIR or (iz.exists() and iz.read_text() == HAZIR["surum"]):
        return False
    iz.write_text(HAZIR["surum"])
    kur(ac)
    return True
