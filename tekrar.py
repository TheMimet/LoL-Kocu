"""Hata anını oyunun kendi tekrarında açar; yalnızca kullanıcı düğmeye basınca çalışır.

Tekrarı istemci indirir ve açar, Riot'un resmî Replay API'si (developer.riotgames.com/docs/lol) istenen saniyeye sarar.
Bu arayüz kapalı gelir: açmak için game.cfg içindeki EnableReplayApi, kullanıcı bir kez izin verince 1 yapılır.
"""
import json
import re
import ssl
import threading
import time
import urllib.request

import istemci
import lolkoc
from lolkoc import Hata

ADRES = "https://127.0.0.1:2999/replay/playback"
ONCE = 20  # hatadan kaç saniye önce başlasın; maç dersindeki "tekrarı aç" önerisiyle aynı
BOS = ("None", "Lobby", "WaitingForStats", "PreEndOfGame", "EndOfGame")  # tekrarın açılabileceği istemci aşamaları
INDIR = ("download", "found", "retryDownload")
BEKLE = ("checking", "downloading", "unknown")
INME, ACILMA = 300, 240  # saniye
KILIT = threading.Lock()  # aynı anda tek tekrar
DURUM = {"id": None, "adim": "", "hata": "", "suruyor": False}
ACIK = [None]  # bu programın açtığı tekrarın maçı


def _oyun(govde=None):
    """Açık tekrarın konumu {"time", "length", "paused", "seeking"}; govde verilirse önce onu uygular. Tekrar yoksa None."""
    tls = ssl.create_default_context()  # oyun kendi imzaladığı sertifikayı kullanır; bağlantı bu bilgisayardan çıkmaz
    tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE
    r = urllib.request.Request(ADRES, data=None if govde is None else json.dumps(govde).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, context=tls, timeout=5) as y:
            return json.load(y)
    except (OSError, ValueError):
        return None


def _ayar_dosyasi():
    return istemci.kilit_dosyasi().parent / "Config" / "game.cfg"


def ayar_acik():
    try:
        return re.search(r"^EnableReplayApi=1\s*$", _ayar_dosyasi().read_text(encoding="latin-1"), re.M) is not None
    except OSError:
        return False


def ayar_ac():
    """Yalnızca EnableReplayApi satırını değiştirir; dosyanın geri kalanı bayt bayt aynı kalır."""
    dosya = _ayar_dosyasi()
    try:
        eski = dosya.read_bytes()
        yeni, n = re.subn(rb"(?m)^EnableReplayApi=[^\r\n]*", b"EnableReplayApi=1", eski, count=1)
        if not n:
            yeni, n = re.subn(rb"(?m)^\[General\][^\r\n]*(\r?\n)", rb"\g<0>EnableReplayApi=1\1", eski, count=1)
        if not n:
            raise Hata("Oyunun ayar dosyası beklenen biçimde değil; tekrar düğmesi kullanılamıyor.")
        gecici = dosya.with_name("game.cfg.lolkoc.tmp")
        gecici.write_bytes(yeni)
        gecici.replace(dosya)
    except OSError as e:
        raise Hata("Oyunun ayar dosyası değiştirilemedi. Dosya salt okunur olabilir ya da oyun açık.") from e


def _hazirla(no):
    """Tekrarı izlenebilir hale getirir, gerekirse istemciye indirtir."""
    try:  # istemci, listesinde daha önce açılmamış maçın tekrarını ancak bu bilgilerle tanır
        m = istemci._istek("GET", f"/lol-match-history/v1/games/{no}")
        istemci._istek("POST", f"/lol-replays/v2/metadata/{no}/create", {"gameVersion": m["gameVersion"], "gameType": m["gameType"],
                       "queueId": m["queueId"], "gameEnd": m["gameCreation"] + m["gameDuration"] * 1000})
    except (Hata, KeyError, TypeError):
        pass
    bitis, istendi = time.monotonic() + INME, False
    while time.monotonic() < bitis:
        durum = (istemci._istek("GET", f"/lol-replays/v1/metadata/{no}") or {}).get("state")
        if durum == "watch":
            return
        if durum == "incompatible":
            raise Hata("Bu maç eski yamada oynanmış; oyun yalnız şu anki yamanın tekrarlarını açabiliyor.")
        if durum in INDIR and not istendi:
            istendi, DURUM["adim"] = True, "Tekrar indiriliyor…"
            istemci._istek("POST", f"/lol-replays/v1/rofls/{no}/download", {"componentType": "replay-button_match-history"})
        elif durum not in (*INDIR, *BEKLE):
            raise Hata("Bu maçın tekrarı artık yok. İstemcide maçı oynadığın hesabın açık olduğundan emin ol.")
        time.sleep(1)
    raise Hata("Tekrar indirilemedi. Biraz sonra yeniden dene.")


def _sar(sn):
    """Açık tekrarı istenen saniyeye getirir ve gerçekten orada olduğuna bakar."""
    hedef = max(0, sn - ONCE)
    for _ in range(6):
        _oyun({"time": hedef, "paused": False})
        for _ in range(10):
            time.sleep(1)
            p = _oyun()
            if p and not p.get("seeking") and -2 <= p["time"] - hedef <= 20:
                return
    raise Hata("Tekrar açıldı ama istenen ana sarılamadı. Zaman çizgisinden elle sar.")


def _calis(mid, sn):
    try:
        if not (ACIK[0] == mid and _oyun()):
            ACIK[0] = None
            no = mid.rsplit("_", 1)[1]
            _hazirla(no)
            if istemci.evre() not in BOS:  # indirme sürerken sıraya girmiş olabilir
                raise Hata("Bu sırada maç aramaya başladın; tekrar açılmadı.")
            DURUM["adim"] = "Oyun açılıyor…"
            istemci._istek("POST", f"/lol-replays/v1/rofls/{no}/watch", {"componentType": "replay-button_match-history"})
            bitis = time.monotonic() + ACILMA
            while not ((p := _oyun()) and p.get("length", 0) > 0 and p.get("time", 0) > 0):
                if time.monotonic() > bitis:
                    raise Hata("Tekrar açılmadı ya da oyun tekrar ayarını görmedi. Açık tekrar varsa kapatıp yeniden dene.")
                time.sleep(1)
            ACIK[0] = mid
        DURUM["adim"] = "O ana sarılıyor…"
        _sar(sn)
        DURUM["adim"] = f"Tekrar {lolkoc.saat(max(0, sn - ONCE) * 1000)} anından oynuyor."
    except Hata as e:
        DURUM["hata"] = str(e)
    except Exception:  # iş parçacığı sessizce ölüp düğmeyi kilitli bırakmasın
        DURUM["hata"] = "Tekrar açılırken beklenmeyen bir sorun oldu."
        raise
    finally:
        DURUM["suruyor"] = False
        KILIT.release()


def ac(mid, sn, izin=False):
    """Tekrarı arka planda açar. Oyun ayarı kapalıysa ve kullanıcı daha önce izin vermediyse hiçbir şey yapmadan {"izin": True} döner."""
    evre = istemci.evre()
    if not evre:
        raise Hata("LoL istemcisi açık değil. İstemciyi açıp tekrar dene.")
    ayni = evre == "WatchInProgress" and ACIK[0] == mid and _oyun()
    if evre == "WatchInProgress" and not ayni:
        raise Hata("Açık bir tekrar var. Onu kapatıp yeniden dene.")
    if not ayni and evre not in BOS:
        raise Hata("Maç ararken, şampiyon seçiminde ya da maçtayken tekrar açılmaz.")
    if not ayni and not ayar_acik():
        if not izin and lolkoc.ayarlar().get("TEKRAR") != "1":
            return {"izin": True}
        ayar_ac()
        lolkoc.ayar_yaz(TEKRAR="1")  # oyun güncellenince satır sıfırlanabilir; bir daha sorulmaz
    if not KILIT.acquire(blocking=False):
        raise Hata("Şu an başka bir tekrar açılıyor.")
    DURUM.update(id=mid, adim="Tekrar hazırlanıyor…", hata="", suruyor=True)
    threading.Thread(target=_calis, args=(mid, sn), daemon=True).start()
    return {}
