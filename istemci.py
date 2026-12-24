"""Açık LoL istemcisi: kullanıcı düğmeye basınca rün sayfası aktarır ve şampiyonu seçili hale getirir (kilitlemez);
şampiyon seçiminde ekranda zaten görünen rol, seçim ve yasakları okur. Oyuncu adlarını okumaz, yasaklama yapmaz.

Sadece SAYFA adlı kendi sayfasını siler ve yeniden yazar; diğer rün sayfalarına dokunmaz.
İstemcinin yerel arayüzünü Riot resmi olarak desteklemez; bir güncellemeyle bozulabilir.
"""
import base64
import json
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path

import lolkoc
from lolkoc import Hata

KAYIT = Path("C:/ProgramData/Riot Games/Metadata/league_of_legends.live/league_of_legends.live.product_settings.yaml")
SAYFA = "LoL Koçu"


def kilit_dosyasi():
    """LoL başka bir klasöre ya da diske kuruluysa yerini Riot'un kurulum kaydından bulur."""
    try:
        m = re.search(r'product_install_full_path: "([^"]+)"', KAYIT.read_text(encoding="utf-8"))
    except OSError:
        m = None
    return Path(m[1] if m else "C:/Riot Games/League of Legends") / "lockfile"


def _istek(yontem, yol, govde=None):
    try:
        _, _, port, parola, _ = kilit_dosyasi().read_text().split(":")
    except (OSError, ValueError):
        raise Hata("LoL istemcisi açık değil. İstemciyi açıp tekrar dene.") from None
    tls = ssl.create_default_context()  # istemci kendi imzaladığı sertifikayı kullanır; bağlantı bu bilgisayardan çıkmaz
    tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE
    r = urllib.request.Request(f"https://127.0.0.1:{port}{yol}", method=yontem,
                               data=None if govde is None else json.dumps(govde).encode(),
                               headers={"Content-Type": "application/json", "Authorization":
                                        "Basic " + base64.b64encode(f"riot:{parola}".encode()).decode()})
    try:
        with urllib.request.urlopen(r, context=tls, timeout=5) as y:
            return json.loads(y.read() or "null")
    except urllib.error.HTTPError as e:
        raise Hata(f"İstemci isteği reddetti ({e.code}). Hesabına giriş yaptığından emin ol.") from e
    except OSError:
        raise Hata("LoL istemcisine bağlanılamadı. İstemci tam açılınca tekrar dene.") from None


def evre():
    """İstemcinin aşaması (ChampSelect, InProgress...); istemci kapalıysa boş."""
    try:
        return _istek("GET", "/lol-gameflow/v1/gameflow-phase")
    except Hata:
        return ""


def hesap():
    """İstemcide açık olan hesap, Ad#Etiket; istemci kapalıysa ya da giriş yapılmadıysa boş."""
    try:
        h = _istek("GET", "/lol-summoner/v1/current-summoner")
    except Hata:
        return ""
    return f"{h['gameName']}#{h['tagLine']}" if h.get("gameName") and h.get("tagLine") else ""


def hesap_esle():
    """İstemcide kişinin öbür hesabı açıksa programı ona geçirir. Tanımadığı hesaba dokunmaz, onu sayfa sorar."""
    k = hesap()
    if k.lower() in [x.lower() for x in lolkoc.hesaplar()[1:]]:
        lolkoc.hesap_yaz(k, True)


def _sira(s):
    """Oyuncunun henüz kilitlemediği seçim hamlesi; yoksa None."""
    return next((a for grup in s.get("actions", []) for a in grup
                 if a["actorCellId"] == s["localPlayerCellId"] and a["type"] == "pick" and not a["completed"]), None)


def _yasakta(s):
    """Oyuncunun henüz tamamlamadığı yasaklama hamlesi var mı"""
    return any(a["actorCellId"] == s["localPlayerCellId"] and a["type"] == "ban" and not a["completed"] for grup in s.get("actions", []) for a in grup)


def _kapali(s):
    """Yasaklanan ve başkasının aldığı şampiyonlar. Dereceli seçimde "bans" boş gelir, yasaklar "actions" içindedir."""
    yasak = s.get("bans", {})
    hamle = [a["championId"] for grup in s.get("actions", []) for a in grup if a["type"] == "ban" and a["completed"]]
    alinan = [o["championId"] for o in s["myTeam"] if o["cellId"] != s["localPlayerCellId"]]
    if not s.get("allowDuplicatePicks"):
        alinan += [o["championId"] for o in s["theirTeam"]]
    return list(dict.fromkeys(n for n in (*yasak.get("myTeamBans", []), *yasak.get("theirTeamBans", []), *hamle, *alinan) if n > 0))


def goster(no):
    """Şampiyonu istemcide seçili hale getirir. Kilitlemek ("completed") oyuncunun kararıdır, burada hiç gönderilmez."""
    if evre() != "ChampSelect":
        raise Hata("Şampiyon seçimi açık değil.")
    s = _istek("GET", "/lol-champ-select/v1/session")
    a = _sira(s)
    if not a:
        raise Hata("Şampiyonunu zaten kilitledin.")
    if no in _kapali(s):
        raise Hata("Bu şampiyon yasaklandı ya da başkası aldı.")
    if no not in _istek("GET", "/lol-champ-select/v1/pickable-champion-ids"):
        raise Hata("Bu şampiyon şu an seçilemiyor; sende olmayabilir.")
    _istek("PATCH", f"/lol-champ-select/v1/session/actions/{a['id']}", {"championId": no})
    a = _sira(_istek("GET", "/lol-champ-select/v1/session"))
    if not a or a["championId"] != no:
        raise Hata("İstemci seçimi kabul etmedi; şampiyonu istemciden seç.")


def secim():
    """Şampiyon seçimindeki rol ve şampiyon numaraları; seçim ekranı açık değilse None."""
    try:
        if evre() != "ChampSelect":
            return None
        s = _istek("GET", "/lol-champ-select/v1/session")
        sende = _istek("GET", "/lol-champ-select/v1/pickable-champion-ids")
    except Hata:  # istemci kapalı ya da seçim tam o anda bitti
        return None
    ben = next((o for o in s["myTeam"] if o["cellId"] == s["localPlayerCellId"]), {})
    return {"rol": ben.get("assignedPosition", "").upper(), "ben": ben.get("championId", 0) or ben.get("championPickIntent", 0),
            "secebilir": _sira(s) is not None, "yasakta": _yasakta(s),
            "niyet": [n for o in s["myTeam"] if o is not ben and (n := o.get("championPickIntent", 0)) > 0],
            "rakipler": [o["championId"] for o in s["theirTeam"] if o.get("championId", 0) > 0],
            "takim": [o["championId"] for o in s["myTeam"] if o is not ben and o.get("championId", 0) > 0],
            "kapali": _kapali(s), "sende": sende}


def aktar(ana, yan, runler):
    benim = [s for s in _istek("GET", "/lol-perks/v1/pages") if s["name"] == SAYFA and s["isDeletable"]]
    if not benim and not _istek("GET", "/lol-perks/v1/inventory")["canAddCustomPage"]:
        raise Hata("Boş rün sayfan yok. İstemcide kullanmadığın bir sayfayı silip tekrar dene.")
    for s in benim:
        _istek("DELETE", f"/lol-perks/v1/pages/{s['id']}")
    _istek("POST", "/lol-perks/v1/pages", {"name": SAYFA, "primaryStyleId": ana, "subStyleId": yan,
                                           "selectedPerkIds": runler, "current": True})
    secili = _istek("GET", "/lol-perks/v1/currentpage")
    if secili["name"] != SAYFA or secili["selectedPerkIds"] != runler:
        raise Hata("Sayfa gönderildi ama istemcide seçili görünmüyor; rün sayfanı kontrol et.")
