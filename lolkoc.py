"""LoL Koçu: maç kayıtlarını toplar, tekrar eden hataları bulur, rapor yazar.

  py lolkoc.py replay             Replay klasöründeki .rofl dosyalarını işle
  py lolkoc.py api [adet]         Son maçları Riot API'den zaman çizelgesiyle indir
  py lolkoc.py rapor [adet]       Son maçlardan rapor.md üret
  py lolkoc.py kare VIDEO BAŞ SÜRE   Videodan (saniye) kare tablosu çıkar
"""
import json
import os
import random
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

PAKET = getattr(sys, "frozen", False)  # kurulu program: kod kurulum klasöründe, veriler kullanıcının veri klasöründe
KOD = Path(__file__).parent
KOK = Path(os.environ["LOCALAPPDATA"]) / "LoL Kocu" if PAKET else KOD
KOK.mkdir(exist_ok=True)
VERI = KOK / "veri"
REPLAY = [Path.home() / "OneDrive/Documents/League of Legends/Replays",
          Path.home() / "Documents/League of Legends/Replays"]
API = "https://{}.api.riotgames.com"
ARACI = "https://lolkoc.patiayak42.workers.dev"  # ortak sunucu: Riot anahtarı orada durur, program davet koduyla girer (araci/worker.js)
# Oyuncunun sunucusu -> maç kayıtlarının tutulduğu bölge (listede yoksa europe: EUW, EUNE, TR, RU, ME)
BOLGE = {**dict.fromkeys(("na1", "br1", "la1", "la2"), "americas"), **dict.fromkeys(("kr", "jp1"), "asia"),
         **dict.fromkeys(("oc1", "ph2", "sg2", "th2", "tw2", "vn2"), "sea")}
LIG = ["IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM", "EMERALD", "DIAMOND", "MASTER", "GRANDMASTER", "CHALLENGER"]
ILERLEME = {"yapilan": 0, "toplam": 0, "bekle": 0}  # süren indirmenin durumu; bekle: Riot sınırı ne zaman kalkacak
ROL = {"TOP": "Üst", "JUNGLE": "Orman", "MIDDLE": "Orta", "BOTTOM": "Alt", "UTILITY": "Destek"}

# Kaba hedefler (deneyimsel eşikler, resmi istatistik değil). cs/dk, görüş/dk, kontrol totemi
# Koridorda totem sayısı hata sayılmaz: neredeyse kimse almıyor, maç sonucuna belirgin etkisi de görülmedi
HEDEF = {"TOP": (6.5, 0.7, 0), "MIDDLE": (6.5, 0.7, 0), "BOTTOM": (7.0, 0.6, 0),
         "JUNGLE": (5.5, 0.8, 1), "UTILITY": (0, 1.8, 3)}

# alan -> (replay alanı, API alanı)
ALAN = {
    "ad": ("RIOT_ID_GAME_NAME", "riotIdGameName"), "etiket": ("RIOT_ID_TAG_LINE", "riotIdTagline"),
    "sampiyon": ("SKIN", "championName"), "takim": ("TEAM", "teamId"),
    "rol": ("TEAM_POSITION", "teamPosition"), "o": ("CHAMPIONS_KILLED", "kills"),
    "d": ("NUM_DEATHS", "deaths"), "a": ("ASSISTS", "assists"),
    "minyon": ("MINIONS_KILLED", "totalMinionsKilled"),
    "orman": ("NEUTRAL_MINIONS_KILLED", "neutralMinionsKilled"),
    "gorus": ("VISION_SCORE", "visionScore"),
    "kontrol": ("VISION_WARDS_BOUGHT_IN_GAME", "visionWardsBoughtInGame"),
    "altin": ("GOLD_EARNED", "goldEarned"),
    "hasar": ("TOTAL_DAMAGE_DEALT_TO_CHAMPIONS", "totalDamageDealtToChampions"),
    "olu_sn": ("TOTAL_TIME_SPENT_DEAD", "totalTimeSpentDead"),
}
METIN = {"ad", "etiket", "sampiyon", "rol"}


def ayarlar():
    dosya = KOK / ".env"
    satirlar = dosya.read_text(encoding="utf-8-sig").splitlines() if dosya.exists() else []
    return {k.strip(): v.strip() for k, v in (s.split("=", 1) for s in satirlar if "=" in s)}


def ayar_yaz(**yeni):
    gecici = KOK / ".env.tmp"
    gecici.write_text("".join(f"{k}={v}\n" for k, v in {**ayarlar(), **yeni}.items()), encoding="utf-8")
    gecici.replace(KOK / ".env")


def giris(ayar):
    """Riot'a giriş: kendi anahtarı olan doğrudan, davet kodu olan ortak sunucudan geçer."""
    g = ayar.get("RIOT_API_KEY") or ayar.get("DAVET")
    if not g:
        raise Hata("RIOT_API_KEY boş. https://developer.riotgames.com adresinden al, .env dosyasına yaz.")
    return g


def herkese_acik():
    """Ortak sunucu davet kodu istemiyor mu? Riot onaylayınca sunucuda açılır, program güncellemesi gerekmez."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{ARACI}/durum", headers={"User-Agent": "lolkoc/1.0"}), timeout=5) as y:
            return json.load(y).get("acik") is True
    except (OSError, ValueError, AttributeError):  # sunucuya ulaşılamıyorsa kod istenir
        return False


def oyuncu(ham, kaynak):
    p = {k: (ham[a[kaynak]] if k in METIN else int(ham[a[kaynak]])) for k, a in ALAN.items()}
    p["cs"] = p.pop("minyon") + p.pop("orman")
    p["kazandi"] = ham["WIN"] == "Win" if kaynak == 0 else ham["win"]
    return p


def kaydet(mac):
    VERI.mkdir(exist_ok=True)
    gecici = VERI / f"{mac['id']}.tmp"  # program aynı anda okurken yarım dosya görmesin
    gecici.write_text(json.dumps(mac, ensure_ascii=False), encoding="utf-8")
    gecici.replace(VERI / f"{mac['id']}.json")


class Hata(Exception):
    """Kullanıcıya gösterilecek, beklenen hata."""


# --- Toplama ---------------------------------------------------------------

def replay_oku(yol):
    b = yol.read_bytes()
    n = struct.unpack("<I", b[-4:])[0]
    ust = json.loads(b[-4 - n:-4])
    return {"id": yol.stem.replace("-", "_"), "kaynak": "replay",
            "tarih": yol.stat().st_mtime, "dk": ust["gameLength"] / 60000,
            "oyuncular": [oyuncu(p, 0) for p in json.loads(ust["statsJson"])]}


def replay_topla():
    for yol in (y for k in REPLAY if k.exists() for y in sorted(k.glob("*.rofl"))):
        hedef = VERI / f"{yol.stem.replace('-', '_')}.json"
        if hedef.exists():  # API kaydı daha zengin; üstüne yazma
            continue
        try:
            kaydet(replay_oku(yol))
            print("işlendi", yol.name)
        except (ValueError, KeyError, struct.error) as e:
            print("OKUNAMADI", yol.name, repr(e))


def istek(yol, anahtar, bolge="europe"):
    dogrudan = anahtar.startswith("RGAPI-")
    if not dogrudan and not ARACI:
        raise Hata("Ortak sunucu henüz kurulmadı.")
    adres, baslik = (API.format(bolge), "X-Riot-Token") if dogrudan else (f"{ARACI}/{bolge}", "X-Davet")
    while True:
        try:
            r = urllib.request.Request(adres + yol, headers={baslik: anahtar, "User-Agent": "lolkoc/1.0"})
            with urllib.request.urlopen(r, timeout=20) as y:
                return json.load(y)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                sn = int(e.headers.get("Retry-After", 10))
                ILERLEME["bekle"] = time.time() + sn
                time.sleep(sn + random.random() * 3)  # bekleyen herkes aynı anda yüklenmesin
            elif not dogrudan and e.code in (401, 502):
                try:
                    metin = json.load(e)["hata"]
                except (ValueError, KeyError, TypeError):
                    metin = "Ortak sunucuya ulaşılamadı. Biraz sonra tekrar dene."
                raise Hata(metin) from e
            elif e.code in (401, 403):
                raise Hata(f"Riot isteği reddetti ({e.code}): {e.read().decode(errors='replace')[:200]}") from e
            else:
                raise


ARAM = 12  # Uluyan Dipsizlik'in harita numarası; ARAM maçlarını aram.py inceler


def aram_bilgi(p):
    """ARAM'da koridor rakibi olmadığı için dayananın ve destekleyenin katkısını da gösteren sayılar"""
    return {"alinan": p.get("totalDamageTaken", 0) + p.get("damageSelfMitigated", 0),
            "destek": p.get("totalHealsOnTeammates", 0) + p.get("totalDamageShieldedOnTeammates", 0), "kontrolSn": p.get("timeCCingOthers", 0),
            "augment": [a for i in range(1, 7) if (a := p.get(f"playerAugment{i}", 0))]}


def ek_bilgi(p):
    """Yalnızca API'de bulunan görsel bilgiler: eşyalar, sihirdar büyüleri, temel rün ve yan ağaç."""
    stil = p.get("perks", {}).get("styles", [])
    return {"puuid": p.get("puuid", ""), "seviye": p.get("champLevel", 0), "esya": [p.get(f"item{i}", 0) for i in range(7)],
            "buyu": [p.get("summoner1Id", 0), p.get("summoner2Id", 0)],
            "run": [stil[0]["selections"][0]["perk"], stil[1]["style"]] if len(stil) == 2 else []}


def siralar(olaylar):
    """Zaman çizelgesinden kişi başına satın alınan eşyalar [[dakika, eşya]] ve yetenek sırası ("QWEQ...")"""
    esya, yetenek = {}, {}
    for e in olaylar:
        k = str(e.get("participantId", 0))
        if e["type"] == "ITEM_PURCHASED":
            esya.setdefault(k, []).append([round(e["timestamp"] / 60000, 1), e["itemId"]])
        elif e["type"] == "ITEM_UNDO" and e.get("beforeId"):  # geri alınan alışveriş
            alinan = esya.get(k, [])
            i = next((i for i in range(len(alinan) - 1, -1, -1) if alinan[i][1] == e["beforeId"]), None)
            if i is not None:
                del alinan[i]
        elif e["type"] == "SKILL_LEVEL_UP" and e.get("levelUpType", "NORMAL") == "NORMAL":
            yetenek[k] = yetenek.get(k, "") + "QWER"[e["skillSlot"] - 1]
    return {"alisveris": esya, "yetenek": yetenek}


def api_mac(mac, cizelge):
    b = mac["info"]
    return {"id": mac["metadata"]["matchId"], "kaynak": "api", "kuyruk": b.get("queueId", -1), "harita": b.get("mapId", 11),
            **siralar([e for kare in cizelge["info"]["frames"] for e in kare["events"]]),
            "tarih": b["gameStartTimestamp"] / 1000, "dk": b["gameDuration"] / 60,
            "oyuncular": [dict(oyuncu(p, 1), pid=p["participantId"], **ek_bilgi(p), **(aram_bilgi(p) if b.get("mapId") == ARAM else {})) for p in b["participants"]],
            "kareler": [{k: [f["totalGold"], f["xp"], f["minionsKilled"] + f["jungleMinionsKilled"]]
                         for k, f in kare["participantFrames"].items()}
                        for kare in cizelge["info"]["frames"]],
            "yerler": [{k: [f["position"]["x"], f["position"]["y"], f.get("currentGold", 0)] for k, f in kare["participantFrames"].items() if "position" in f}
                       for kare in cizelge["info"]["frames"]],
            "olaylar": [e for kare in cizelge["info"]["frames"] for e in kare["events"]
                        if e["type"] in ("CHAMPION_KILL", "ELITE_MONSTER_KILL", "BUILDING_KILL")]}


def bilinenler():
    """Aranan oyuncular, en son aranan önce: {küçük harfli kimlik: {"kimlik", "puuid"}}"""
    dosya = KOK / "oyuncular.json"
    return json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}


def oyuncu_bul(kimlik, anahtar):
    """Ad#Etiket -> (Riot'taki yazımıyla kimlik, puuid, bölge, sunucu)"""
    ad, _, etiket = (x.strip() for x in kimlik.partition("#"))
    if not (2 <= len(ad) <= 20 and 2 <= len(etiket) <= 8) or "#" in etiket:
        raise Hata("Adı etiketiyle birlikte yaz: Ad#Etiket (örneğin Oyuncu#TR1).")
    try:
        h = istek(f"/riot/account/v1/accounts/by-riot-id/{urllib.parse.quote(ad, safe='')}/{urllib.parse.quote(etiket, safe='')}", anahtar)
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            raise Hata(f"{ad}#{etiket} bulunamadı. Adı ve etiketi kontrol et.") from e
        raise
    try:
        sunucu = istek(f"/riot/account/v1/region/by-game/lol/by-puuid/{h['puuid']}", anahtar)["region"].lower()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        raise Hata(f"{ad}#{etiket} adlı hesabın League of Legends kaydı yok.") from e
    return f"{h.get('gameName', ad)}#{h.get('tagLine', etiket)}", h["puuid"], BOLGE.get(sunucu, "europe"), sunucu


def yaz(ad, veri):
    gecici = KOK / f"{ad}.tmp"
    gecici.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    gecici.replace(KOK / ad)


def hesaplar():
    """Programı kullanan kişinin bütün hesapları, şu an seçili olan önce"""
    a = ayarlar()
    return list({k.lower(): k for k in [a["RIOT_ID"], *filter(None, a.get("HESAPLAR", "").split("|"))]}.values())


def hesap_yaz(kimlik, benim):
    """Bu bilgisayarda açılan hesap aynı kişininse seçilir; değilse bir daha sorulmaz."""
    k, degil = kimlik.lower(), [x for x in ayarlar().get("HESAP_DEGIL", "").split("|") if x and x.lower() != kimlik.lower()]
    if benim:
        ayar_yaz(HESAPLAR="|".join([kimlik, *(x for x in hesaplar() if x.lower() != k)]), RIOT_ID=kimlik, HESAP_DEGIL="|".join(degil))
    else:
        ayar_yaz(HESAP_DEGIL="|".join([*degil, kimlik]))


def lig_gecmisi(kimlik=None):
    """{sıra: [[zaman, küme, bölüm, LP, galibiyet, mağlubiyet], ...]} eskiden yeniye"""
    dosya = KOK / "lig.json"
    veri = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    return veri if kimlik is None else veri.get(kimlik.lower(), {})


def lig_kaydet(kimlik, puuid, sunucu, anahtar):
    """Riot yalnızca şu anki ligi verir; geçmiş, her güncellemede değişiklik oldukça burada birikir."""
    try:
        ligler = istek(f"/lol/league/v4/entries/by-puuid/{puuid}", anahtar, sunucu)
    except urllib.error.HTTPError:  # lig bilgisi gelmese de maçlar indirilir
        return
    hepsi = lig_gecmisi()
    benim = hepsi.setdefault(kimlik.lower(), {})
    for e in ligler:
        if e.get("tier") in LIG:
            yeni = [e["tier"], e["rank"], e["leaguePoints"], e["wins"], e["losses"]]
            g = benim.setdefault(e["queueType"], [])
            if not g or g[-1][1:] != yeni:
                g.append([round(time.time()), *yeni])
    try:
        p = istek(f"/lol/summoner/v4/summoners/by-puuid/{puuid}", anahtar, sunucu)
        benim["profil"] = [p["profileIconId"], p["summonerLevel"]]
    except urllib.error.HTTPError:  # simge süs; gelmezse eskisi kalır
        pass
    yaz("lig.json", hepsi)


def lig_puani(kume, bolum, lp):
    """Farklı kümeleri aynı eksende göstermek için: her küme 400, her bölüm 100 puan"""
    i = LIG.index(kume)
    return 2800 + lp if i >= 7 else i * 400 + {"IV": 0, "III": 1, "II": 2, "I": 3}[bolum] * 100 + lp


def mac_lp(maclar, gecmis):
    """{maç: LP değişimi}. Riot maç başına LP vermez: arada tek maç oynanmış iki lig kaydının farkıdır, emin olunamayan maç girmez."""
    sonuc = {}
    for kuyruk, sira in ((420, "RANKED_SOLO_5x5"), (440, "RANKED_FLEX_SR")):
        for a, b in zip(gecmis.get(sira, []), gecmis.get(sira, [])[1:]):
            if b[4] + b[5] - a[4] - a[5] != 1:
                continue
            aday = [r for r in maclar if r["mac"].get("kuyruk") == kuyruk and a[0] - 60 < r["tarih"] + r["dk"] * 60 <= b[0] + 60]
            if len(aday) == 1 and aday[0]["ben"]["kazandi"] == (b[4] > a[4]):
                sonuc[aday[0]["id"]] = lig_puani(*b[1:4]) - lig_puani(*a[1:4])
    return sonuc


ARAM_ADET = 10  # her güncellemede geçmişten kaç ARAM maçı indirilir
ESKI_ADET = 5  # her güncellemede konumu eksik kaç eski maç yeniden indirilir; ortak sunucunun Riot sınırını doldurmasın


def api_topla(adet, kimlik=None):
    """Oyuncunun (verilmezse program sahibinin) yeni maçlarını indirir: kaç tane indirdiği."""
    ayar = ayarlar()
    anahtar = giris(ayar)
    ILERLEME.update(yapilan=0, toplam=0, bekle=0)
    tam, puuid, bolge, sunucu = oyuncu_bul(kimlik or ayar["RIOT_ID"], anahtar)
    if kimlik:
        kayit = {tam.lower(): {"kimlik": tam, "puuid": puuid}}
        yaz("oyuncular.json", {**kayit, **{k: v for k, v in bilinenler().items() if k not in kayit}})
    lig_kaydet(tam, puuid, sunucu, anahtar)

    def indir(mid):
        hedef = VERI / f"{mid}.json"
        var = hedef.exists()
        yeni = not (var and {"kuyruk", "yetenek", "yerler"} <= json.loads(hedef.read_text(encoding="utf-8")).keys())  # eski biçimli kayıt yenilenir
        if yeni:
            mac = istek(f"/lol/match/v5/matches/{mid}", anahtar, bolge)
            # Sihirdar Vadisi ve ARAM; başkasının özel maçı (sıra 0) Riot kuralı gereği gösterilmez
            yeni = mac["info"]["mapId"] in (11, ARAM) and not (kimlik and mac["info"].get("queueId") == 0)
            if yeni:
                kaydet(api_mac(mac, istek(f"/lol/match/v5/matches/{mid}/timeline", anahtar, bolge)))
        ILERLEME["yapilan"] += 1
        return yeni and not var

    def tamamla(mid):
        try:
            indir(mid)
        except (urllib.error.URLError, TimeoutError, ConnectionError):  # Riot çok eski maçların çizelgesini siler; eldeki kayıt kalır
            pass

    hepsi = istek(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?count={max(adet, 100)}", anahtar, bolge)
    maclar = hepsi[:adet]
    eski = [m for m in hepsi[adet:] if (y := VERI / f"{m}.json").exists() and '"yerler"' not in y.read_text(encoding="utf-8")][:ESKI_ADET]
    # Eski ARAM maçları azar azar tamamlanır; yeni maç sayılmazlar
    aramlar = istek(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?queue=450&count=100", anahtar, bolge)
    eski += [m for m in aramlar if m not in maclar and not (VERI / f"{m}.json").exists()][:ARAM_ADET]
    ILERLEME["toplam"] = len(maclar) + len(eski)
    with ThreadPoolExecutor(4) as havuz:
        yeni = sum(havuz.map(indir, maclar))
        list(havuz.map(tamamla, eski))
    return yeni


# --- Analiz ----------------------------------------------------------------

def saat(ms):
    return f"{ms // 60000}:{ms // 1000 % 60:02d}"


BOLGE_COZUM = {
    "üst koridor": "Dalga rakip kuleye yakınken nehir girişine totem koy; ormancıyı görmüyorsan geri çekil.",
    "orta koridor": "İki yan girişe de totem gerekir. Yetenek ya da büyün yokken dalganın ortasında durma.",
    "alt koridor": "Rakip destek ya da ormancı görünmüyorsa çalıya ve dalganın önüne yürüme.",
    "nehir": "Nehre dalganı ittikten sonra ve takım arkadaşınla gir; ejder ve Baron'a erken git, girişe totem koy.",
    "kendi ormanın": "Rakip ormanına girdiyse tek başına karşılamaya gitme; önce görüş aç, yardım iste.",
    "rakip orman": "Rakip ormana görüşsüz girme. Kaç rakibi haritada gördüğünü say, üçten azsa çık.",
    "kendi üssün": "Kuşatmada kulenin arkasında kal; dirilmesini beklediğin takım arkadaşların varken savaş açma.",
    "rakip üs": "Kule ya da inhibitör düştükten sonra fazladan kalma; dirilen rakipler gelmeden çık."}
KENAR = 14900  # Sihirdar Vadisi'nin yaklaşık kenar uzunluğu


def cevir(x, y, takim):
    """Kırmızı takımın konumunu, üssü sol altta ve koridorlar yerinde kalacak biçimde yansıtır."""
    return (x, y) if takim == 100 else (KENAR - y, KENAR - x)


def bolge(x, y):
    """cevir() ile yansıtılmış konumun haritadaki adı"""
    if max(x, y) < 4300:
        return "kendi üssün"
    if min(x, y) > KENAR - 4300:
        return "rakip üs"
    if x < 2400 or y > KENAR - 2400:
        return "üst koridor"
    if y < 2400 or x > KENAR - 2400:
        return "alt koridor"
    if abs(x - y) < 1300:
        return "orta koridor"
    if abs(x + y - KENAR) < 1800:
        return "nehir"
    return "kendi ormanın" if x + y < KENAR else "rakip orman"


uzaklik = lambda a, b: ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** .5
CANAVAR = {"DRAGON": "ejder", "BARON_NASHOR": "Baron", "RIFTHERALD": "Alamet", "HORDE": "larva", "ATAKHAN": "Atakhan"}


DOVUS_SURE = 90  # kazanılan dövüşten sonra hedefe dönmek için bakılan süre, saniye


SEVIYE = [0, 280, 660, 1140, 1720, 2400, 3180, 4060, 5040, 6120, 7300, 8580, 9960, 11440, 13020, 14700, 16480, 18360]  # gereken deneyim
CANLANMA = [10, 10, 12, 12, 14, 16, 20, 25, 28, 32.5, 35, 37.5, 40, 42.5, 45, 47.5, 50, 52.5]  # seviyeye göre saniye
EKSIK_DK, EKSIK_ARA = 14, 15  # takım eksikken ölme: koridor evresinden sonra ve son 15 saniyede kimse ölmemişken (yeni dövüş)


def seviye(xp):
    return sum(xp >= s for s in SEVIYE)


def canlanma(sv, dk):
    """Ölen oyuncunun kaç saniye sonra döneceği; 15. dakikadan sonra süre giderek uzar"""
    ek = 0 if dk < 15 else (dk - 15) * .0085 if dk < 30 else .1275 + (dk - 30) * .006 if dk < 45 else min(.5, .2175 + (dk - 45) * .029)
    return CANLANMA[max(1, min(sv, 18)) - 1] * (1 + ek)


def olu_mu(mac, k, t):
    """k olayında ölen oyuncu t anında (ms) hâlâ ölü mü? Canlanma süresi ölümden önceki dakikanın seviyesinden hesaplanır."""
    if not 0 < t - k["timestamp"] < 80000:
        return False
    dk = k["timestamp"] / 60000
    return k["timestamp"] + 1000 * canlanma(seviye(mac["kareler"][min(int(dk), len(mac["kareler"]) - 1)][str(k["victimId"])][1]), dk) > t


def eksikler(mac, kesim, e, takim):
    """Yeni başlayan bir dövüşte ölen oyuncunun o an ölü takım arkadaşları; takım rakipten daha eksik değilse boş"""
    t = e["timestamp"]
    once = [k for k in kesim if k["timestamp"] < t and k["victimId"] != e["victimId"]]
    if t < EKSIK_DK * 60000 or any(t - k["timestamp"] <= EKSIK_ARA * 1000 for k in once):
        return []
    yok = {k["victimId"] for k in once if olu_mu(mac, k, t)}
    biz = [i for i in yok if takim[i] == takim[e["victimId"]]]
    return sorted(biz) if len(biz) > len(yok) - len(biz) else []


DOVUS_YAKIN, DOVUS_UZAK = 2500, 5000  # iki ölüm yakınsa aynı dövüştür; bu ikisi arasındaysa ortak oyuncu aranır, daha uzaksa değildir


def ayni_dovus(a, b, sure=15):
    """İki ölüm aynı dövüşten mi? Arada en çok sure saniye olmalı; biraz uzaktaki ölümlerde ikisinde de yer alan bir oyuncu aranır,
    yoksa yan yana süren iki ayrı dövüş birleşirdi."""
    if abs(a["timestamp"] - b["timestamp"]) > sure * 1000:
        return False
    uzak = uzaklik(a["position"], b["position"])
    kisi = lambda e: {e["victimId"], e["killerId"], *e.get("assistingParticipantIds", [])} - {0}
    return uzak <= DOVUS_YAKIN or uzak <= DOVUS_UZAK and bool(kisi(a) & kisi(b))


def takim_dovusleri(mac, sure=15):
    """Koridor evresinden sonra en az üç kişinin öldüğü dövüşler: [dövüşteki ölüm olayları], oluş sırasıyla.
    Birbirine ayni_dovus ile bağlanan ölümler aynı dövüştür; bir ölüm iki grubu bağlıyorsa gruplar birleşir. İlk ölümü bir üste olanlar girmez:
    üssünü savunan takım zaten kaybetmektedir, orada önce ölmek yenilginin nedeni sayılamaz."""
    grup = []
    for e in mac["olaylar"]:
        if e["type"] == "CHAMPION_KILL":
            bagli = [g for g in grup if any(ayni_dovus(e, k, sure) for k in g)]
            grup = [g for g in grup if g not in bagli] + [sorted([k for g in bagli for k in g] + [e], key=lambda k: k["timestamp"])]
    return [g for g in sorted(grup, key=lambda g: g[0]["timestamp"]) if len(g) >= 3 and g[0]["timestamp"] >= 14 * 60000
            and bolge(g[0]["position"]["x"], g[0]["position"]["y"]) not in ("kendi üssün", "rakip üs")]


def skor(dovus, takim):
    """Dövüşte (rakipten ölen, takımdan ölen). takim: takımın oyuncu numaraları"""
    olen = sum(e["victimId"] in takim for e in dovus)
    return len(dovus) - olen, olen


SAVAS_ARA = 30  # maç dökümünde iki ölümün arası: takım peş peşe eriyorsa tek savaştır, geç kalan ancak böyle görünür
KACAN_UZAK, KACAN_CS = 4000, 6  # dövüşe bundan uzakta olan orada değildir; o dakikada en az bir dalga ya da kamp kadar CS alan toplamaktadır


def dovus_anlari(mac, ben):
    """Takım dövüşlerinde oyuncunun ne yaptığı, oluş sırasıyla. durum: ilk (herkesten önce öldü), oldu, girdi (payı var, sağ çıktı),
    yakin (oradaydı, ölümlerde payı yok), minyon (uzakta minyon ya da kamp topluyordu), uzak, olu (dövüş başlarken ölüydü), belirsiz (eski kayıtta konum yok).
    Konum dakikada bir yazılır: iki kayıt arasındaki yer orantıyla bulunur. pay: katkı verdiği öldürme, hasar: ölmeden önce verdiği."""
    pid, biz, sonuc = ben["pid"], {p["pid"] for p in mac["oyuncular"] if p["takim"] == ben["takim"]}, []
    yerler, kareler, olum = mac.get("yerler") or [], mac["kareler"], [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL" and e["victimId"] == pid]
    for g in takim_dovusleri(mac, SAVAS_ARA):
        t, yer, i = g[0]["timestamp"], g[0]["position"], int(g[0]["timestamp"] // 60000)
        alinan, olen = skor(g, biz)
        benim = next((e for e in g if e["victimId"] == pid), None)
        x = {"ms": t, "zaman": saat(t), "bolge": bolge(*cevir(yer["x"], yer["y"], ben["takim"])), "alinan": alinan, "olen": olen, "yer": None, "cs": None, "dk": i,
             "pay": sum(e["victimId"] not in biz and pid in (e["killerId"], *e.get("assistingParticipantIds", [])) for e in g),
             "hasar": _hasar(benim.get("victimDamageDealt", []))[0] if benim else None}
        vurdu = any(h["participantId"] == pid for e in g for h in e.get("victimDamageReceived", []))
        if benim:
            x["durum"] = "ilk" if benim is g[0] else "oldu"
        elif x["pay"] or vurdu:
            x["durum"] = "girdi"
        elif any(olu_mu(mac, k, t) for k in olum):
            x["durum"] = "olu"
        elif i + 1 >= min(len(yerler), len(kareler)) or not all(str(pid) in yerler[j] for j in (i, i + 1)):
            x["durum"] = "belirsiz"
        else:
            a, b = yerler[i][str(pid)], yerler[i + 1][str(pid)]
            ben_yer = {k: a[j] + (b[j] - a[j]) * (t / 60000 - i) for j, k in enumerate("xy")}
            x["yer"], x["cs"] = bolge(*cevir(ben_yer["x"], ben_yer["y"], ben["takim"])), kareler[i + 1][str(pid)][2] - kareler[i][str(pid)][2]
            x["durum"] = "yakin" if uzaklik(ben_yer, yer) <= KACAN_UZAK else "minyon" if x["cs"] >= KACAN_CS and x["yer"] != "kendi üssün" else "uzak"
        sonuc.append(x)
    return sonuc


def kacanlar(anlar):
    """Minyon ya da kamp toplarken kaçırılan ve takımın kaybettiği dövüşler. anlar: dovus_anlari()"""
    return [x for x in anlar if x["durum"] == "minyon" and x["olen"] > x["alinan"]]


def olumler(mac, ben):
    """Her ölümü bağlamıyla sınıflandırır (yalnızca API kaydında)."""
    takim = {p["pid"]: p["takim"] for p in mac["oyuncular"]}
    rol = {p["pid"]: p["rol"] for p in mac["oyuncular"]}
    kesim = [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL"]
    acilis = {g[0]["timestamp"]: skor(g, {i for i, t in takim.items() if t == ben["takim"]}) for g in takim_dovusleri(mac) if g[0]["victimId"] == ben["pid"]}
    sonuc = []
    for e in (e for e in kesim if e["victimId"] == ben["pid"]):
        t = e["timestamp"]
        dusman = [i for i in [e["killerId"], *e.get("assistingParticipantIds", [])]
                  if takim.get(i, ben["takim"]) != ben["takim"]]
        yakin = [k for k in kesim if k is not e and abs(k["timestamp"] - t) <= 15000]
        if len(yakin) >= 2:
            tur = "takım savaşı"
        elif t < 14 * 60000 and ben["rol"] != "JUNGLE" and any(rol[i] == "JUNGLE" for i in dusman):
            tur = "gank"
        elif len(dusman) >= 2:
            tur = "yalnız yakalanma"
        elif len(dusman) == 1:
            tur = "1v1"
        else:
            tur = "kule/orman"
        # Harita köşegeni: mavi üs (0,0), kırmızı üs (~15000,15000)
        toplam = e["position"]["x"] + e["position"]["y"]
        derin = toplam > 16500 if ben["takim"] == 100 else toplam < 13500
        yer = cevir(e["position"]["x"], e["position"]["y"], ben["takim"])
        giden = []  # ölümden sonraki bir dakikada kaybedilenler: [(ad, kaç saniye sonra)]
        for o in mac["olaylar"]:
            # Üssünü savunurken ölmek kaybın nedeni sayılmaz; yapı yalnızca ölüm yerinin yakınındaysa ölümle ilişkilendirilir
            if not t < o["timestamp"] <= t + 60000 or bolge(*yer) == "kendi üssün":
                continue
            if o["type"] == "ELITE_MONSTER_KILL" and o.get("killerTeamId") not in (0, ben["takim"]):
                ad = CANAVAR.get(o["monsterType"], o["monsterType"].lower())
            elif o["type"] == "BUILDING_KILL" and o["teamId"] == ben["takim"] and uzaklik(o["position"], e["position"]) < 6000:
                ad = "kule" if o["buildingType"] == "TOWER_BUILDING" else "inhibitör"
            else:
                continue
            giden.append((ad, round((o["timestamp"] - t) / 1000)))
        sonuc.append({"zaman": saat(t), "tur": tur, "dusman": len(dusman), "derin": derin, "bedel": [ad for ad, _ in giden], "giden": giden,
                      "dk": t / 60000, "yer": yer, "bolge": bolge(*yer), "acilis": acilis.get(t), "eksik": [] if bolge(*yer) == "kendi üssün" else eksikler(mac, kesim, e, takim)})
    return sonuc


def _hasar(liste, takim=None):
    """(toplam, {(şampiyon, kaynak): hasar}) yalnızca şampiyonlardan; takim verilirse {numara: takım} içindekiler sayılır"""
    kaynak = {}
    for h in liste:
        if h.get("type") in ("MINION", "MONSTER", "TOWER") or takim is not None and h["participantId"] not in takim:
            continue
        ad = "düz vuruş" if h.get("basic") else {0: "Q", 1: "W", 2: "E", 3: "R", 4: "sihirdar büyüsü", 5: "sihirdar büyüsü"}.get(h["spellSlot"], "pasif ve eşyalar")
        k = (h["name"], ad)
        kaynak[k] = kaynak.get(k, 0) + h["magicDamage"] + h["physicalDamage"] + h["trueDamage"]
    return sum(kaynak.values()), kaynak


HEDEFLER = {"DRAGON", "BARON_NASHOR", "RIFTHERALD", "ATAKHAN"}  # larvalar üçlü geldiği için girmez
HEDEF_YAKIN = 4000  # hedefe bundan yakın olan oradadır


def hedef_yerleri(mac, ben):
    """Ejder, Baron, Alamet ve Atakhan alınırken oyuncu neredeydi: [{ms, ad, aldik, durum: olu|uzak|yakin, bolge, once}], oluş sırasıyla.
    Konum dakikada bir yazılır; en yakın kayıtta uzakta görünse de hedefin alınmasına ya da 30 saniye içinde yanındaki bir ölüme
    katılan oyuncu orada sayılır. once: ölüyse kaç saniye önce öldüğü. Konumu olmayan eski kayıtlarda boş: yalnız ölümler
    sayılsaydı oranlar yanlış çıkardı."""
    yerler, pid = mac.get("yerler") or [], str(ben["pid"])
    kesim = [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL"]
    olum = [e for e in kesim if e["victimId"] == ben["pid"]]
    katildi = lambda e: ben["pid"] in (e.get("killerId"), e.get("victimId"), *e.get("assistingParticipantIds", []))
    sonuc = []
    for e in mac["olaylar"]:
        t, kare = e["timestamp"], round(e["timestamp"] / 60000)
        if e["type"] != "ELITE_MONSTER_KILL" or e["monsterType"] not in HEDEFLER or e.get("killerTeamId") not in (100, 200) or "position" not in e:
            continue
        if ben["rol"] == "TOP" and t < 14 * 60000 and e["monsterType"] == "DRAGON":  # koridor evresinde üsttekinin ejdere gelmesi beklenmez
            continue
        kare = min(kare, len(yerler) - 1)
        if kare < 0 or pid not in yerler[kare]:
            continue
        yer, son = yerler[kare][pid], next((k for k in reversed(olum) if olu_mu(mac, k, t)), None)
        yakin = katildi(e) or uzaklik(dict(zip("xy", yer)), e["position"]) <= HEDEF_YAKIN \
            or any(katildi(k) and abs(k["timestamp"] - t) <= 30000 and uzaklik(k["position"], e["position"]) <= HEDEF_YAKIN for k in kesim)
        x, y = (son["position"]["x"], son["position"]["y"]) if son else yer[:2]
        sonuc.append({"ms": t, "ad": CANAVAR[e["monsterType"]], "aldik": e["killerTeamId"] == ben["takim"], "bolge": bolge(*cevir(x, y, ben["takim"])),
                      "durum": "olu" if son else "yakin" if yakin else "uzak",
                      "once": round((t - son["timestamp"]) / 1000) if son else None})
    return sonuc


def inceleme(mac, ben, olum, adet=6, isim=str):
    """Maçın en pahalı hataları: [{zaman, tur: mekanik|makro, baslik, kanit: [...], oneri, onem, olum}], oluş sırasıyla.
    Yalnızca Riot'un kaydettiği hasar, altın, konum ve olaylara dayanır; ıskalanan yetenek kayıtta yoktur.
    isim: Riot adını ekrandaki ada çevirir. Ölümlerin önerisi boştur, onu ders.py o anın verisinden yazar."""
    pid, takim = ben["pid"], {p["pid"]: p["takim"] for p in mac["oyuncular"]}
    kesim = [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL"]
    benim, yerler, kareler = [e for e in kesim if e["victimId"] == pid], mac.get("yerler") or [], mac["kareler"]
    dusman = {i for i, t in takim.items() if t != ben["takim"]}
    bin_ = lambda x: f"{x:,.0f}".replace(",", ".")
    sonuc = []
    for e, o in zip(benim, olum):
        t, kare = e["timestamp"], min(int(e["timestamp"] // 60000), len(kareler) - 1)
        aldi, kaynak = _hasar(e.get("victimDamageReceived", []), dusman)
        verdi, _ = _hasar(e.get("victimDamageDealt", []))
        kanit, onem, tur = [], 1 + 1.5 * len(o["bedel"]) + (e.get("shutdownBounty", 0) > 0), "makro"
        katil = e["killerId"]
        fark = kareler[kare][str(pid)][0] - kareler[kare][str(katil)][0] if katil in dusman else 0
        en = max(kaynak.items(), key=lambda x: x[1]) if aldi else None
        karsiliksiz = aldi >= 500 and verdi < aldi * (.3 if o["tur"] == "1v1" else .1)
        ilk = o["tur"] == "takım savaşı" and not any(k is not e and takim.get(k["victimId"]) == ben["takim"] and 0 <= t - k["timestamp"] <= 15000 for k in kesim)
        if o["tur"] == "1v1":
            if fark >= -300:
                tur, onem, baslik = "mekanik", onem + 1, "Başa baş bire biri kaybettin" if fark < 500 else "Öndeyken bire bir kaybettin"
            else:
                baslik = "Gerideyken bire bir dövüştün"
            kanit.append(f"Seni öldürenle altın farkın {'+' if fark > 0 else '−' if fark < 0 else ''}{bin_(abs(fark))}")
        elif o["tur"] == "gank":
            baslik = "Baskına yakalandın"
        elif o["tur"] == "yalnız yakalanma":
            baslik = f"Tek başına {o['dusman']} kişiye yakalandın"
        elif ilk:
            tur, baslik = "mekanik", "Takım savaşında takımından ilk ölen sendin"
            onem += .5
        elif o["tur"] == "takım savaşı":
            baslik = "Takım savaşında öldün"
        else:
            baslik = "Kuleye ya da ormana öldün"
            onem += .5
        if aldi:
            kanit.append(f"{bin_(aldi)} hasar aldın, {bin_(verdi)} verdin")
            if en[1] >= aldi * .4:
                kanit.append(f"En büyük pay: {isim(en[0][0])} {en[0][1]} (%{100 * en[1] / aldi:.0f})")
        if karsiliksiz and o["tur"] != "kule/orman":
            onem += .5
            kanit.append("Neredeyse karşılık veremedin: yeteneklerin ıskaladı, beklemedeydi ya da kontrol altındaydın")
        if o["derin"]:
            kanit.append("Rakip yarı sahadaydın")
        altin = yerler[kare].get(str(pid), [0, 0, 0])[2] if kare < len(yerler) else 0
        if altin >= 1300:
            onem += .5
            kanit.append(f"Üstünde harcanmamış yaklaşık {bin_(altin)} altın vardı")
        if o["bedel"]:
            kanit.append("Ardından giden: " + ", ".join(dict.fromkeys(o["bedel"])))
        sonuc.append({"ms": t, "tur": tur, "baslik": baslik, "kanit": kanit, "oneri": "", "onem": onem, "olum": True})

    uzak_mi = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
    for e in mac["olaylar"]:  # takım hedef için dövüşürken uzakta kalmak
        if e["type"] != "ELITE_MONSTER_KILL" or e["monsterType"] not in CANAVAR or e.get("killerTeamId") in (0, ben["takim"]):
            continue
        t, kare = e["timestamp"], round(e["timestamp"] / 60000)
        if ben["rol"] == "TOP" and t < 14 * 60000 and e["monsterType"] == "DRAGON":  # koridor evresinde üsttekinin ejdere gelmesi beklenmez
            continue
        if kare >= len(yerler) or str(pid) not in yerler[kare] or any(-30000 <= t - k["timestamp"] <= 60000 for k in benim) \
                or any(abs(t - k["timestamp"]) <= 30000 and pid in (k["killerId"], *k.get("assistingParticipantIds", [])) for k in kesim):
            continue
        yer = (e["position"]["x"], e["position"]["y"])
        yakin = sum(uzak_mi(yerler[kare][str(i)], yer) < 3500 for i, x in takim.items() if x == ben["takim"] and i != pid and str(i) in yerler[kare])
        uzak = uzak_mi(yerler[kare][str(pid)], yer)
        if uzak > 6000 and yakin >= 2:
            ad = CANAVAR[e["monsterType"]]
            sonuc.append({"ms": t, "tur": "makro", "baslik": f"Takımın {ad} için oradayken sen uzaktaydın", "onem": 3 if ad == "Baron" else 2, "olum": False,
                          "kanit": [f"{yakin} takım arkadaşın hedefin yakınındaydı, senin konumun: {bolge(*cevir(*yerler[kare][str(pid)][:2], ben['takim']))}", f"Rakip {ad} aldı"],
                          "oneri": "Hedef çıkmadan bir dakika önce dalganı itip o tarafa yürümeye başla."})
    for d in dovusler(mac, ben["takim"]):
        if d["biz"] or pid in d["olen"]:
            continue
        kare = int(d["ms"] // 60000) + 1
        evde = sum(bolge(*cevir(*yerler[kare][str(i)][:2], ben["takim"])) == "kendi üssün" for i, x in takim.items() if x == ben["takim"] and i not in d["olen"] and str(i) in yerler[kare]) if kare < len(yerler) else 0
        sonuc.append({"ms": d["ms"], "tur": "makro", "baslik": "Kazandığınız dövüş boşa gitti", "onem": 1.5, "olum": False,
                      "kanit": [f"Rakipten {d['alinan']} kişi öldü, takımından {len(d['olen']) or 'kimse'} {'öldü' if d['olen'] else 'ölmedi'} ({d['bolge']})", f"Sonraki {DOVUS_SURE} saniyede kule, ejder ya da Baron alamadınız",
                                *([f"Bir sonraki dakika başında hayatta kalanların {evde} tanesi üsteydi"] if evde >= 2 else []), *([f"Bu sırada rakip {', '.join(dict.fromkeys(d['rakip']))} aldı"] if d["rakip"] else [])],
                      "oneri": "Dövüş biter bitmez en yakın kuleyi, ejderi ya da Baron'u işaretle; üsse hedeften sonra dön."})
    if ben["rol"] != "UTILITY":  # koridor evresinden sonra ne CS ne dövüş ne hedef
        var = {int(e["timestamp"] // 60000) for e in mac["olaylar"] if pid in (e.get("killerId"), e.get("victimId"), *e.get("assistingParticipantIds", []))}
        olu = var | {x + 1 for x in (int(e["timestamp"] // 60000) for e in benim)}
        cs, i = [k[str(pid)][2] for k in kareler], 14
        while i + 3 < len(cs):
            j = i
            while j + 1 < len(cs) and cs[j + 1] - cs[i] <= 3 * (j + 1 - i) and j not in olu:
                j += 1
            if j - i >= 3:
                sonuc.append({"ms": i * 60000, "tur": "makro", "baslik": f"{j - i} dakika neredeyse boşa geçti", "onem": .5 * (j - i), "olum": False,
                              "kanit": [f"{i}–{j}. dakikalar arasında {cs[j] - cs[i]} CS aldın; öldürme, asist ya da hedef yok"],
                              "oneri": "Hedef yokken boş kalan yan koridor dalgasını ya da kampları topla."})
            i = max(j, i + 1)
    secili = sorted(sorted(sonuc, key=lambda x: -x["onem"])[:adet], key=lambda x: x["ms"])
    return [{**x, "zaman": saat(x.pop("ms"))} for x in secili]


def en_cok_hasar(mac, ben):
    """Bütün ölümlerinde canını en çok yakan üç kaynak: [[şampiyon, yetenek, hasar]]"""
    dusman, top = {p["pid"] for p in mac["oyuncular"] if p["takim"] != ben["takim"]}, {}
    for e in mac["olaylar"]:
        if e["type"] == "CHAMPION_KILL" and e["victimId"] == ben["pid"]:
            for k, v in _hasar(e.get("victimDamageReceived", []), dusman)[1].items():
                top[k] = top.get(k, 0) + v
    return [[*k, v] for k, v in sorted(top.items(), key=lambda x: -x[1])[:3]]


def altin_farki(mac, takim):
    """Takımın dakika başlarındaki altın farkı"""
    biz = [str(p["pid"]) for p in mac["oyuncular"] if p["takim"] == takim]
    return [sum(v[0] * (1 if p in biz else -1) for p, v in k.items()) for k in mac["kareler"]]


def pencere(mac, takim, bas, son):
    """İki dakika arasında ölen takım arkadaşları, alınan canlar ve iki tarafın aldığı hedefler"""
    biz = {p["pid"] for p in mac["oyuncular"] if p["takim"] == takim}
    olan = {"olum": [], "kesim": 0, "biz": [], "rakip": []}
    for o in mac["olaylar"]:
        if not bas * 60000 <= o["timestamp"] < son * 60000:
            continue
        if o["type"] == "CHAMPION_KILL":
            if o["victimId"] in biz:
                olan["olum"].append(o["victimId"])
            else:
                olan["kesim"] += 1
        elif o["type"] == "ELITE_MONSTER_KILL" and o.get("killerTeamId"):
            olan["biz" if o["killerTeamId"] == takim else "rakip"].append(CANAVAR.get(o["monsterType"], o["monsterType"].lower()))
        elif o["type"] == "BUILDING_KILL":  # teamId: yapıyı kaybeden takım
            olan["rakip" if o["teamId"] == takim else "biz"].append("kule" if o["buildingType"] == "TOWER_BUILDING" else "inhibitör")
    return olan


def dovusler(mac, takim):
    """Koridor evresinden sonra en az iki kişi farkla kazanılan dövüşler ve hemen ardından iki tarafın aldıkları.
    Aralarında 15 saniyeden az olan ölümler aynı dövüş sayılır; maçın bitişine denk gelenler girmez."""
    taraf, grup, sonuc = {p["pid"]: p["takim"] for p in mac["oyuncular"]}, [], []
    for e in mac["olaylar"]:
        if e["type"] == "CHAMPION_KILL" and e["victimId"] in taraf:
            if grup and e["timestamp"] - grup[-1][-1]["timestamp"] <= 15000:
                grup[-1].append(e)
            else:
                grup.append([e])
    for g in grup:
        t, olen = g[-1]["timestamp"], [e["victimId"] for e in g if taraf[e["victimId"]] == takim]
        if len(g) - 2 * len(olen) < 2 or t < 14 * 60000 or mac["dk"] * 60000 - t < (DOVUS_SURE + 30) * 1000:
            continue
        olan = pencere(mac, takim, t / 60000 - 1 / 12, t / 60000 + DOVUS_SURE / 60)
        yer = g[-1]["position"]
        sonuc.append({"ms": t, "alinan": len(g) - len(olen), "olen": olen, "biz": olan["biz"], "rakip": olan["rakip"], "bolge": bolge(*cevir(yer["x"], yer["y"], takim))})
    return sonuc


def donum(mac, takim, adet=3, sure=3, esik=1500):
    """Takım altın farkının `sure` dakikada en çok değiştiği, çakışmayan anlar ve o sırada olanlar, zaman sırasıyla."""
    fark = altin_farki(mac, takim)
    secilen = []
    for i in sorted(range(len(fark) - sure), key=lambda i: -abs(fark[i + sure] - fark[i])):
        if abs(fark[i + sure] - fark[i]) < esik or len(secilen) == adet:
            break
        if all(abs(i - j) >= sure for j in secilen):
            secilen.append(i)
    return [{"dk": i, "son": i + sure, "altin": fark[i + sure] - fark[i], "once": fark[i], **pencere(mac, takim, i, i + sure)} for i in sorted(secilen)]


def incele(mac, ben):
    """Bir maçın ölçümleri ve tetiklenen hata kodları -> kanıt metni."""
    dk, rol = mac["dk"], ben["rol"]
    takim = [p for p in mac["oyuncular"] if p["takim"] == ben["takim"]]
    rakip = next((p for p in mac["oyuncular"] if p["takim"] != ben["takim"] and p["rol"] == rol), None)
    cs_h, gorus_h, kontrol_h = HEDEF[rol]
    kp = (ben["o"] + ben["a"]) / max(1, sum(p["o"] for p in takim))
    pay = ben["hasar"] / max(1, sum(p["hasar"] for p in takim))
    cs, gorus, olu = ben["cs"] / dk, ben["gorus"] / dk, ben["olu_sn"] / 60 / dk
    hata = {}
    if ben["d"] / dk > 0.2:
        hata["olum"] = f"{ben['d']} ölüm, maçın %{olu * 100:.0f}'i ölü geçti"
    if cs < cs_h:
        hata["cs"] = f"{cs:.1f} cs/dk (hedef {cs_h})"
    if gorus < gorus_h:
        hata["gorus"] = f"{gorus:.2f} görüş/dk (hedef {gorus_h})"
    if ben["kontrol"] < kontrol_h:
        hata["kontrol"] = f"{ben['kontrol']} kontrol totemi (hedef {kontrol_h})"
    if kp < 0.45:
        hata["kp"] = f"skor katılımı %{kp * 100:.0f}"
    if rol in ("TOP", "MIDDLE", "BOTTOM") and pay < 0.18:
        hata["hasar"] = f"takım hasarının %{pay * 100:.0f}'i"
    if rakip and ben["altin"] < rakip["altin"] * 0.9:
        hata["altin"] = f"rakip {rakip['sampiyon']} {rakip['altin'] - ben['altin']} altın önde bitirdi"
    r = {"id": mac["id"], "tarih": mac["tarih"], "ben": ben, "rakip": rakip, "dk": dk, "cs": cs,
         "gorus": gorus, "kp": kp, "hata": hata, "olumler": None, "dovus": [], "mac": mac}
    if mac["kaynak"] == "api":
        r["olumler"] = o = olumler(mac, ben)
        r["dovus"] = dovus_anlari(mac, ben)
        if kacan := kacanlar(r["dovus"]):
            hata["kacan"] = f"{len(kacan)} kez ({', '.join(x['zaman'] for x in kacan)})"
        if rakip and len(mac["kareler"]) > 15:
            a, b = (mac["kareler"][15][str(p["pid"])] for p in (ben, rakip))
            r["fark15"] = [x - y for x, y in zip(a, b)]
            if r["fark15"][0] < -500:
                hata["erken"] = f"15. dk'da {-r['fark15'][0]} altın geride"
        for kod, sec in (("1v1", [x for x in o if x["tur"] == "1v1"]),
                         ("yakalanma", [x for x in o if x["tur"] == "yalnız yakalanma"]),
                         ("gank", [x for x in o if x["tur"] == "gank"]),
                         ("bedel", [x for x in o if x["bedel"]]),
                         ("acilis", [x for x in o if x["acilis"]]),
                         ("eksik", [x for x in o if x["eksik"]])):
            if len(sec) >= (1 if kod == "eksik" else 2):
                hata[kod] = f"{len(sec)} kez ({', '.join(x['zaman'] for x in sec)})"
    return r


def mac_notlari(mac):
    """{oyuncu sırası: 0-10 not}. Herkes yalnızca aynı roldeki rakibiyle kıyaslanır; 5 başa baş demektir.
    Lig ya da MMR tahmini değildir, o maçtaki sayıların özetidir."""
    hepsi, sonuc = mac["oyuncular"], {}
    oldurme = {t: max(1, sum(p["o"] for p in hepsi if p["takim"] == t)) for t in (100, 200)}
    olcu = [(3, lambda p: (p["o"] + p["a"] + 1) / (p["d"] + 1)), (2, lambda p: p["hasar"]), (2, lambda p: p["altin"]),
            (1, lambda p: (p["o"] + p["a"]) / oldurme[p["takim"]]), (1, lambda p: p["gorus"])]
    for i, p in enumerate(hepsi):
        r = next((x for x in hepsi if x["takim"] != p["takim"] and x["rol"] == p["rol"]), None)
        if not r or p["rol"] not in HEDEF:
            continue
        # Destekte görüş, diğer rollerde CS ağır basar
        ol = olcu + ([(2, lambda p: p["gorus"])] if p["rol"] == "UTILITY" else [(1, lambda p: p["cs"])])
        pay = sum(a * (f(p) / (f(p) + f(r)) if f(p) + f(r) else 0.5) for a, f in ol) / sum(a for a, _ in ol)
        sonuc[i] = round(min(10, max(0, 5 + (pay - 0.5) * 20)), 1)
    return sonuc


def takim_ozeti(mac):
    """{takım: {öldürme, altın, hasar, kule, ejder, baron}}"""
    t = {k: {"oldurme": 0, "altin": 0, "hasar": 0, "kule": 0, "ejder": 0, "baron": 0} for k in (100, 200)}
    for p in mac["oyuncular"]:
        t[p["takim"]]["oldurme"] += p["o"]
        t[p["takim"]]["altin"] += p["altin"]
        t[p["takim"]]["hasar"] += p["hasar"]
    for e in mac["olaylar"]:
        if e["type"] == "BUILDING_KILL" and e["buildingType"] == "TOWER_BUILDING":
            t[300 - e["teamId"]]["kule"] += 1  # teamId kulesini kaybeden takımdır
        elif e["type"] == "ELITE_MONSTER_KILL" and e.get("killerTeamId") in t:
            ad = {"DRAGON": "ejder", "BARON_NASHOR": "baron"}.get(e["monsterType"])
            if ad:
                t[e["killerTeamId"]][ad] += 1
    return t


def rozetler(r):
    """Maçta iyi yaptıkların; herkes o maçtaki on oyuncuyla kıyaslanır."""
    b, hepsi = r["ben"], r["mac"]["oyuncular"]
    kda = lambda p: (p["o"] + p["a"]) / max(1, p["d"])
    enler = lambda f, grup: f(b) > 0 and f(b) == max(map(f, grup))
    return [ad for ad, var in (
        ("Hiç ölmedin", b["d"] == 0),
        ("Koridoru kazandın", b["rol"] != "JUNGLE" and r.get("fark15", [0])[0] >= 500),
        ("Ormanda öndeydin", b["rol"] == "JUNGLE" and r.get("fark15", [0])[0] >= 500),
        ("En çok hasar", enler(lambda p: p["hasar"], hepsi)),
        ("En çok CS", enler(lambda p: p["cs"], hepsi)),
        ("En iyi görüş", enler(lambda p: p["gorus"], hepsi)),
        ("Takımın en iyi KDA'sı", enler(kda, [p for p in hepsi if p["takim"] == b["takim"]]))) if var]


COZUM = {
    "olum": ("Çok ölüyorsun", "İlk hedef maç başına en fazla 5 ölüm. Bire bir dövüşe girmeden önce can, seviye ve eşya farkına bak; her ölümden sonra \"hangi bilgi eksikti?\" diye sor."),
    "1v1": ("Bire bir dövüşleri kaybediyorsun", "Dövüşten önce can, seviye ve eşya farkına bak. Aynı rakibe bir kez öldüysen, eşya alana kadar yalnızca CS topla."),
    "yakalanma": ("Yalnız yakalanıyorsun", "Koridor evresi bitince görüşsüz alana tek başına girme; yan koridoru ancak rakiplerin yeri belliyse it."),
    "gank": ("Gank'lere düşüyorsun", "2:45-3:30 arası ilk gank penceresi: koridoru ittiysen önce nehre totem koy, rakip ormancı görünmüyorsa geri çekil."),
    "bedel": ("Ölümlerin hedef kaybettiriyor", "Ejder/Baron çıkmadan 60 sn önce riskli dövüşü bırak, üsse dönüp totemle hedefe erken git."),
    "eksik": ("Takımın eksikken dövüşüyorsun", "Arkadaşın ölünce önce geri çekil: o dönene kadar yalnız kendi tarafındaki dalgayı al, hedefi ya da dövüşü bekletebiliyorsan beklet."),
    "acilis": ("Dövüşte herkesten önce ölüyorsun", "Dövüşe ilk giren sen olma: rakibin ana yetenekleri harcanana kadar menzilin dışında bekle. Dövüşü başlatmak senin işinse, girmeden önce takımının hemen arkanda olduğuna bak."),
    "kacan": ("CS toplarken savaşı kaçırıyorsun", "20. dakikadan sonra takımından uzakta tek dalga ya da kamp al, sonra haritaya bak: takımın toplanıyorsa ikincisini bırakıp ona yürü."),
    "erken": ("Erken oyunda geri düşüyorsun", "Kötü eşleşmede takas değil CS ve deneyim öncelikli; dalgayı kulene yakın dondur, dönüşü dalga rakip kuleye çarpınca yap."),
    "cs": ("CS'in düşük", "Her gün 10 dk alıştırma aracında son vuruş; maçta dövüş sonrası ilk iş en yakın dalga ya da kamp."),
    "gorus": ("Görüş katkın düşük", "Totem hakkın dolu beklemesin; her üs dönüşünde bir totem, 9. seviyeden sonra uygunsa uzak görüş/süpürücü."),
    "kontrol": ("Kontrol totemi almıyorsun", "Her üs dönüşünde 75 altını ayır; bir tanesi hep sıradaki hedefin yakınında dursun."),
    "kp": ("Takım dövüşlerinden uzaksın", "Dalgayı ittikten sonra haritaya bak: ejder/Alamet öncesi takıma doğru hareket et."),
    "hasar": ("Hasar katkın düşük", "Dövüşe geç ya da yanlış açıdan giriyor olabilirsin; tank oynuyorsan bu maddeyi önemseme."),
    "altin": ("Rakibinin gerisinde kalıyorsun", "Ölüm ve kaçan dalga toplamına bak; geri düştüğünde bire bir yerine güvenli kaynak topla."),
}


CIZELGE = {"1v1", "yakalanma", "gank", "bedel", "acilis", "eksik", "kacan", "erken"}  # yalnızca API kaydında ölçülebilen hatalar


def ciftler(sonuc):
    """(oyuncu incelemesi, rol rakibi incelemesi); yalnızca API maçları."""
    return [(x, incele(x["mac"], x["rakip"])) for x in sonuc if x["olumler"] is not None and x["rakip"]]


def kiyas_veri(r):
    """Oyuncu ve rol rakipleri: [(ölçüm, sen, rakip)], [(rol, maç, galibiyet, ölüm, 15. dk altın farkı)]"""
    if not r:
        return [], []
    olc = [("Ölüm/maç", lambda x: x["ben"]["d"]), ("CS/dk", lambda x: x["cs"]),
           ("Görüş/dk", lambda x: x["gorus"]), ("Kontrol totemi/maç", lambda x: x["ben"]["kontrol"]),
           ("14. dk öncesi ölüm/maç", lambda x: sum(int(o["zaman"].split(":")[0]) < 14 for o in x["olumler"])),
           ("1v1 ölüm/maç", lambda x: sum(o["tur"] == "1v1" for o in x["olumler"])),
           ("Yalnız yakalanma/maç", lambda x: sum(o["tur"] == "yalnız yakalanma" for o in x["olumler"])),
           ("Rakip yarı sahada ölüm/maç", lambda x: sum(o["derin"] for o in x["olumler"]))]
    olcumler = [(ad, sum(f(a) for a, _ in r) / len(r), sum(f(b) for _, b in r) / len(r)) for ad, f in olc]
    roller = []
    for rol, ad in ROL.items():
        g = [a for a, _ in r if a["ben"]["rol"] == rol]
        f15 = [a["fark15"][0] for a in g if "fark15" in a]
        if g:
            roller.append((ad, len(g), sum(a["ben"]["kazandi"] for a in g), sum(a["ben"]["d"] for a in g) / len(g),
                           sum(f15) / len(f15) if f15 else 0))
    return olcumler, roller


def kiyas(sonuc):
    r = ciftler(sonuc)
    olcumler, roller = kiyas_veri(r)
    if not r:
        return []
    return [f"## Sen ve rol rakiplerin ({len(r)} maç)", "", "| Ölçüm | Sen | Rakip |", "|---|---|---|",
            *(f"| {ad} | {a:.2f} | {b:.2f} |" for ad, a, b in olcumler),
            "", "| Rol | Maç | Galibiyet | Ölüm/maç | 15. dk altın farkı |", "|---|---|---|---|---|",
            *(f"| {ad} | {n} | {g} | {o:.1f} | {f:+.0f} |" for ad, n, g, o, f in roller), ""]


def etkiler(r):
    """Her hata maç sonucuyla ne kadar ilişkili? kod -> (etki, hata varken kazanma, yokken kazanma).
    Oyuncu ve rol rakipleri birlikte sayılır; örnek azsa etki sıfıra yaklaştırılır."""
    kisiler, sonuc = [x for cift in r for x in cift], {}
    for kod in COZUM:
        var, yok = ([x["ben"]["kazandi"] for x in kisiler if (kod in x["hata"]) == v] for v in (True, False))
        if var and yok:
            a, b, az = sum(var) / len(var), sum(yok) / len(yok), min(len(var), len(yok))
            sonuc[kod] = ((b - a) * az / (az + 10), a, b)
    return sonuc


def oncelikler(r):
    """Maça en çok mal olan hatalar önce (sıklık x etki); belirgin etkisi olmayanlar girmez.
    [(kod, sen, rakip, hata varken kazanma, yokken kazanma)]"""
    sen, rakip = (Counter(h for cift in r for h in cift[i]["hata"]) for i in (0, 1))
    e = etkiler(r)
    return [(k, sen[k], rakip[k], *e[k][1:]) for k in sorted(e, key=lambda k: -sen[k] * e[k][0])
            if sen[k] >= 2 and e[k][0] >= 0.1]


HEDEF_MAC, HEDEF_ROL = 30, 8  # maçın hedefi son kaç maçtan çıkar; bu rolde en az kaç maç varsa yalnız o role bakılır


def hedef_sec(cift, rol):
    """Oyuncunun bu roldeki (az maç varsa bütün rollerdeki) son maçlarında maça en çok mal olan hatası:
    (oncelikler() satırı ya da None, bakılan çiftler, yalnız bu rol mü). cift: ciftler(), yeniden eskiye"""
    rolde = [c for c in cift if c[0]["ben"]["rol"] == rol]
    yalniz = len(rolde) >= HEDEF_ROL
    L = (rolde if yalniz else cift)[:HEDEF_MAC]
    return next(iter(oncelikler(L)), None), L, yalniz


def gelisim(r, kod, son=10):
    """Hatanın son maçlardaki ve daha önceki sıklığı: (son maçlarda kaç kez, önceden aynı sayıda maçta kaç kez, yön).
    Daha önce de en az `son` maç yoksa None. Yön yalnızca fark en az 2 maçsa söylenir."""
    if len(r) < 2 * son:
        return None
    var = [kod in a["hata"] for a, _ in r]
    yeni, eski = sum(var[:son]), sum(var[son:]) / (len(var) - son) * son
    return yeni, eski, "azalıyor" if eski - yeni >= 2 else "artıyor" if yeni - eski >= 2 else "aynı"


def kayitlar(kimlik=None, aram=False):
    """Oyuncunun (verilmezse program sahibinin bütün hesaplarının) kayıtlı maçları: (maç, oyuncunun satırı)"""
    aranan = {tuple(k.lower().split("#")) for k in ([kimlik] if kimlik else hesaplar())}
    puuidler = {v["puuid"] for k, v in bilinenler().items() if tuple(k.split("#")) in aranan}  # adını değiştirenlerin eski maçları için
    for yol in VERI.glob("*.json"):
        metin = yol.read_text(encoding="utf-8")
        kucuk = metin.lower()
        if (f'"harita": {ARAM},' in metin) != aram:
            continue
        if not any(ad in kucuk for ad, _ in aranan) and not any(p in metin for p in puuidler):  # başka oyuncuların maçlarını çözmeden geç
            continue
        mac = json.loads(metin)
        ben = next((p for p in mac["oyuncular"] if (p["ad"].lower(), p["etiket"].lower()) in aranan
                    or p.get("puuid") in puuidler), None)
        if ben:
            yield mac, ben


def yukle(adet, kimlik=None):
    """Sihirdar Vadisi maçlarının incelemeleri, yeniden eskiye."""
    sonuc = [incele(mac, ben) for mac, ben in kayitlar(kimlik) if ben["rol"] in HEDEF and mac["dk"] >= 10]  # remake ve özel modlar hariç
    return sorted(sonuc, key=lambda r: -r["tarih"])[:adet]


def rapor(adet):
    sonuc = yukle(adet)
    if not sonuc:
        raise Hata("Analiz edilecek maç yok. Önce 'replay' ya da 'api' komutunu çalıştır.")
    n = len(sonuc)
    c = [f"# LoL Koçu: son {n} maç", "",
         f"{sum(r['ben']['kazandi'] for r in sonuc)} galibiyet, {sum(not r['ben']['kazandi'] for r in sonuc)} mağlubiyet. "
         "Eşikler kaba hedeflerdir; rol ve şampiyona göre yorumla.", "", *kiyas(sonuc), "## En sık tekrar eden hatalar", ""]
    for kod, k in Counter(h for r in sonuc for h in r["hata"]).most_common():
        # Zaman çizelgesi gerektiren hatalar yalnızca API maçları üzerinden oranlanır
        payda = sum(r["olumler"] is not None for r in sonuc) if kod in CIZELGE else n
        baslik, cozum = COZUM[kod]
        c += [f"### {baslik} ({k}/{payda} maç)", "", f"**Düzeltme:** {cozum}", ""]
        c += [f"- {r['ben']['sampiyon']} ({r['id']}): {r['hata'][kod]}" for r in sonuc if kod in r["hata"]] + [""]
    c += ["## Maçlar", "", "| Tarih | Sonuç | Rol | Şampiyon | Rakip | K/D/A | CS/dk | Görüş/dk | Katılım |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in sonuc:
        b = r["ben"]
        c.append(f"| {datetime.fromtimestamp(r['tarih']):%d.%m.%Y} | {'G' if b['kazandi'] else 'M'} | {ROL[b['rol']]} | "
                 f"{b['sampiyon']} | {r['rakip']['sampiyon'] if r['rakip'] else '-'} | {b['o']}/{b['d']}/{b['a']} | "
                 f"{r['cs']:.1f} | {r['gorus']:.2f} | %{r['kp'] * 100:.0f} |")
    c += ["", "## İzlenecek ölüm anları", ""]
    cizelgeli = [r for r in sonuc if r["olumler"] is not None]
    if not cizelgeli:
        c.append("Bu maçlarda zaman çizelgesi yok; ölüm anları için `api` komutu gerekiyor.")
    for r in cizelgeli:
        c += [f"### {r['ben']['sampiyon']} ({r['id']})", ""]
        c += [f"- **{o['zaman']}** {o['tur']}, {o['dusman']} rakip{', rakip yarı sahada' if o['derin'] else ''}"
              f"{'; ardından kaybedilen: ' + ', '.join(o['bedel']) if o['bedel'] else ''}" for o in r["olumler"]] + [""]
    (KOK / "rapor.md").write_text("\n".join(c) + "\n", encoding="utf-8")
    print("rapor.md yazıldı:", n, "maç")


# --- Video -----------------------------------------------------------------

def kare(video, bas, sure):
    """Aralığı 12 karelik 3x4 tabloya döker; Claude bu görüntüyü inceler."""
    (KOK / "kareler").mkdir(exist_ok=True)
    cikti = KOK / "kareler" / f"{Path(video).stem}_{bas}s.jpg"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(bas), "-t", str(sure), "-i", video, "-vf",
                    f"fps=12/{sure},scale=960:-2,tile=3x4", "-frames:v", "1", "-q:v", "3", str(cikti)], check=True)
    print(cikti)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        match sys.argv[1:]:
            case ["replay"]: replay_topla()
            case ["api"]: api_topla(20)
            case ["api", adet]: api_topla(int(adet))
            case ["rapor"]: rapor(20)
            case ["rapor", adet]: rapor(int(adet))
            case ["kare", video, bas, sure]: kare(video, float(bas), float(sure))
            case _: sys.exit(__doc__)
    except Hata as e:
        sys.exit(str(e))
