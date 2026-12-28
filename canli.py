"""Yükleme ekranı: başlamış maçtaki oyuncuların herkese açık lig, ustalık, büyü ve temel rün bilgisi.
Oyun içi sayaç, rakip bekleme süresi ya da konum göstermez; adını gizleyen oyuncular gizli kalır."""
import itertools
import threading
import urllib.error
from concurrent.futures import ThreadPoolExecutor

import aram
import istemci
import lolkoc
import oneri

KILIT = threading.Lock()
SON = {}  # son maçın hazır sonucu: aynı maç için Riot'a yeniden sorulmaz
CARP = 11  # ormancının büyüsü


def rolleri_bul(oyuncular):
    """[(şampiyon anahtarı, büyüler)] -> roller. Riot canlı maçta rol vermez: Çarp taşıyan ormancıdır,
    kalanlar şampiyonların alışılmış rollerine göre dağıtılır."""
    liste = list(oneri.RAKIP)
    puan = lambda o, r: 10 * ((CARP in o[1]) == (r == "JUNGLE")) + 2 * (o[0] in oneri.RAKIP[r]) + (o[0] in oneri.HAVUZ[r])
    return list(max(itertools.permutations(liste, len(oyuncular)),
                    key=lambda d: sum(puan(o, r) for o, r in zip(oyuncular, d))))


def lig(puuid, sunucu, anahtar):
    """Tek/Çift ve Esnek ligi; oynamadığı sıra None"""
    v = {e["queueType"]: e for e in lolkoc.istek(f"/lol/league/v4/entries/by-puuid/{puuid}", anahtar, sunucu)}
    return {ad: (e := v.get(sira)) and {"kume": e["tier"], "bolum": e["rank"], "lp": e["leaguePoints"], "g": e["wins"], "m": e["losses"]}
            for ad, sira in (("solo", "RANKED_SOLO_5x5"), ("esnek", "RANKED_FLEX_SR"))}


def ustalik(puuid, no, sunucu, anahtar):
    try:
        v = lolkoc.istek(f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{puuid}/by-champion/{no}", anahtar, sunucu)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # bu şampiyonla hiç oynamamış
            return {"seviye": 0, "puan": 0}
        raise
    return {"seviye": v["championLevel"], "puan": v["championPoints"]}


def tanisik(kimlik, maclar):
    """Bu oyuncuyla kayıtlı maçların: aynı ve karşı takımda [galibiyetin, maç]; aynı takımdaki şampiyon ikilileri"""
    ad = kimlik.lower()
    ayni, karsi, ikili = [0, 0], [0, 0], {}
    for r in maclar:
        p = next((p for p in r["mac"]["oyuncular"] if f"{p['ad']}#{p['etiket']}".lower() == ad), None)
        if p and p is not r["ben"]:
            birlikte = p["takim"] == r["ben"]["takim"]
            for c in [ayni, ikili.setdefault((r["ben"]["sampiyon"], p["sampiyon"]), [0, 0])] if birlikte else [karsi]:
                c[0] += r["ben"]["kazandi"]
                c[1] += 1
    return {"ayni": ayni, "karsi": karsi, "ikili": [[*k, *v] for k, v in ikili.items()]}


def mac(kimlik=None):
    """Oyuncunun şu anki maçı; maçta değilse None."""
    ayar = lolkoc.ayarlar()
    anahtar = lolkoc.giris(ayar)
    tam, puuid, _, sunucu = lolkoc.oyuncu_bul(kimlik or ayar["RIOT_ID"], anahtar)
    try:
        v = lolkoc.istek(f"/lol/spectator/v5/active-games/by-summoner/{puuid}", anahtar, sunucu)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    maclar = lolkoc.yukle(100, kimlik) + aram.yukle(100, kimlik)

    def kisi(p):
        gizli = not p.get("puuid")
        return {"ben": p.get("puuid") == puuid, "takim": p["teamId"], "no": p["championId"], "buyu": [p["spell1Id"], p["spell2Id"]],
                "run": [*p.get("perks", {}).get("perkIds", [])[:1], *([p["perks"]["perkSubStyle"]] if p.get("perks") else [])],
                "kimlik": "" if gizli else p.get("riotId", ""), "lig": None if gizli else lig(p["puuid"], sunucu, anahtar),
                "ustalik": None if gizli else ustalik(p["puuid"], p["championId"], sunucu, anahtar),
                "tanisik": tanisik("" if gizli else p.get("riotId", ""), maclar)}

    with ThreadPoolExecutor(4) as havuz:
        kisiler = list(havuz.map(kisi, v["participants"]))
    return {"id": f"{sunucu}_{v['gameId']}", "harita": v["mapId"], "kuyruk": v.get("gameQueueConfigId", 0), "kisiler": kisiler}


def simdi():
    """Bu bilgisayardaki istemci maçtaysa o maç. {"bekle": True}: maç başladı, Riot henüz yayımlamadı."""
    if not lolkoc.ayarlar().get("RIOT_ID") or istemci.evre() not in ("GameStart", "InProgress"):
        SON.clear()
        return None
    with KILIT:
        if not SON:
            m = mac()
            if not m:
                return {"bekle": True}
            SON.update(m)
        return dict(SON)
