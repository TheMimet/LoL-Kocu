"""Maç öncesi önerileri: bilgi.py + oyuncunun kendi geçmişi + Riot'un güncel şampiyon/rün listesi."""
import itertools
import json
import urllib.request
from collections import Counter

import lolkoc
from bilgi import ETIKET, GUVENLI, HAVUZ, IPUCU, KALIP, KALIP_SAMPIYON, KALIP_SINIF, KARSI, RAKIP

DDRAGON = "https://ddragon.leagueoflegends.com"
RIOT_ETIKET = {"Tank": ["tank"], "Mage": ["buyu", "menzil"], "Marksman": ["menzil", "atak", "fiziksel"],
               "Assassin": ["dalis", "mobil"], "Fighter": ["fiziksel"]}
ZOR = {"erken", "dalis", "menzil", "kanca"}  # bu rakiplere karşı önce güvenli sayfa


# Not yoksa bakılacak diğer rol: alt koridorda iki rakip birlikte oynar, üst ve orta sık yer değiştirir
YEDEK = {"TOP": "MIDDLE", "MIDDLE": "TOP", "BOTTOM": "UTILITY", "UTILITY": "BOTTOM"}


# Rün parçaları (Riot'un açık verisinde yok; kimlikler istemciden okundu)
PARCA = {5008: ("Değişken Kuvvet", "AdaptiveForce"), 5005: ("Saldırı Hızı", "AttackSpeed"),
         5007: ("Yetenek Hızı", "CDRScaling"), 5001: ("Zamanla Can Artışı", "HealthScaling"),
         5011: ("Can", "HealthPlus"), 5013: ("Sıvışma ve Yavaşlatma Direnci", "Tenacity")}
VURUSCU = {"Diana", "JarvanIV", "Volibear", "Gwen", "Teemo"}  # temel rünü ne olursa olsun düz vuruşa dayananlar


def parcalar(sampiyon, temel, etiketler):
    dayanikli = temel in {"GraspOfTheUndying", "Aftershock", "Guardian"}
    hiz = sampiyon in VURUSCU or temel in {"PressTheAttack", "LethalTempo", "HailOfBlades", "FleetFootwork"}
    return [5005 if hiz else 5007 if dayanikli else 5008, 5001 if dayanikli else 5008,
            5013 if "cc" in etiketler else 5011]


def _al(yol):
    r = urllib.request.Request(DDRAGON + yol, headers={"User-Agent": "lolkoc/1.0"})
    with urllib.request.urlopen(r, timeout=20) as y:
        return json.load(y)


def oyun_verisi(yenile=False):
    """Güncel yamanın şampiyon ve rün adları; yama değişmediyse yerel kopya."""
    dosya = lolkoc.KOK / "oyun_verisi.json"
    eski = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else None
    if eski and "esya" not in eski:  # eski sürümün kaydı
        eski = None
    if eski and not yenile:
        return eski
    yama = _al("/api/versions.json")[0]
    if eski and eski["yama"] == yama:
        return eski
    sampiyon = _al(f"/cdn/{yama}/data/tr_TR/champion.json")["data"]
    agac = _al(f"/cdn/{yama}/data/tr_TR/runesReforged.json")
    esya = _al(f"/cdn/{yama}/data/tr_TR/item.json")["data"]
    buyu = _al(f"/cdn/{yama}/data/tr_TR/summoner.json")["data"]
    veri = {"yama": yama, "sampiyon": {k: [d["name"], d["tags"]] for k, d in sampiyon.items()},
            "esya": {k: d["name"] for k, d in esya.items()}, "buyu": {d["key"]: [d["name"], k] for k, d in buyu.items()},
            "no": {d["key"]: k for k, d in sampiyon.items()},
            "run": {a["key"]: {"ad": a["name"], "sira": [{r["key"]: r["name"] for r in s["runes"]} for s in a["slots"]]}
                    for a in agac},
            "id": {x["key"]: x["id"] for a in agac for x in [a, *(r for s in a["slots"] for r in s["runes"])]},
            "ikon": {x["key"]: x["icon"] for a in agac for x in [a, *(r for s in a["slots"] for r in s["runes"])]}}
    dosya.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
    return veri


def sayfa_coz(sayfa, etiketler, veri, sampiyon=""):
    """Rün sayfasını Türkçe adlarla döndürür; güncel yamada geçersizse None."""
    run, ikon = veri["run"], veri["ikon"]
    ad, zaman, ana, anar, yan, yanr = sayfa
    koruma = "SecondWind" if "menzil" in etiketler else "BonePlating"
    anar, yanr = (x.replace("{K}", koruma).split() for x in (anar, yanr))
    try:
        ana_ad = [run[ana]["sira"][i][k] for i, k in enumerate(anar)]
        yan_yer = [next((i, s[k]) for i, s in enumerate(run[yan]["sira"]) if i and k in s) for k in yanr]
    except (KeyError, StopIteration):
        return None
    if ana == yan or len(anar) != 4 or len({i for i, _ in yan_yer}) != 2:
        return None
    parca = parcalar(sampiyon, anar[0], etiketler)
    return {"ad": ad, "zaman": zaman, "parca": [[PARCA[p][0], f"perk-images/StatMods/StatMods{PARCA[p][1]}Icon.png"] for p in parca],
            "istemci": [veri["id"][ana], veri["id"][yan], [veri["id"][k] for k in (*anar, *yanr)] + parca], "ana": [run[ana]["ad"], ikon[ana]], "anaRun": [[n, ikon[k]] for n, k in zip(ana_ad, anar)],
            "yan": [run[yan]["ad"], ikon[yan]], "yanRun": [[n, ikon[k]] for (_, n), k in zip(yan_yer, yanr)]}


def rakip_tahmin(rol, rakipler):
    """Görünen rakiplerden hangisi bu rolde? İstemci rakip rollerini vermez; en uygun dağılımlar aynı kişide
    birleşmiyorsa tahmin yapmaz ve boş döner."""
    if rol not in RAKIP:
        return ""
    puanli = {}
    for roller in itertools.permutations(RAKIP, len(rakipler)):
        puan = sum(k in RAKIP[r] for k, r in zip(rakipler, roller))
        puanli.setdefault(puan, set()).add(dict(zip(roller, rakipler)).get(rol, ""))
    aday = puanli[max(puanli)]
    return aday.pop() if len(aday) == 1 else ""


def oner(rol, rakip, maclar, veri, kapali=(), ben=""):
    """rakip boşsa (henüz seçmediyse) her rakibe karşı oynanabilir sıralama verir.
    kapali: yasaklanan ya da alınan şampiyonlar; ben: oyuncunun seçtiği şampiyon (havuzdaysa en üste gelir)."""
    kayit = RAKIP[rol].get(rakip) or RAKIP.get(YEDEK.get(rol), {}).get(rakip)
    etiketler, uyari = [], None
    if kayit:
        t, uyari = kayit
        etiketler = t.split()
    elif rakip:
        etiketler = list(dict.fromkeys(e for t in veri["sampiyon"][rakip][1] for e in RIOT_ETIKET.get(t, [])))
    ayni = lambda a, b: a.lower() == b.lower()  # Riot API "FiddleSticks", Data Dragon "Fiddlesticks" yazıyor
    rol_mac = [r for r in maclar if r["ben"]["rol"] == rol]
    ustun = KARSI[rol].get(rakip, [])

    def kart(ad):
        b = HAVUZ[rol].get(ad) or {"iyi": {}, "kotu": {}, "plan": "", "sayfa": [KALIP[KALIP_SAMPIYON.get(ad) or KALIP_SINIF[veri["sampiyon"][ad][1][0]]]]}
        benim = [r for r in rol_mac if ayni(r["ben"]["sampiyon"], ad)]
        karsi = [r for r in benim if rakip and r["rakip"] and ayni(r["rakip"]["sampiyon"], rakip)]
        iyi = [m for e, m in b["iyi"].items() if e in etiketler]
        kotu = [m for e, m in b["kotu"].items() if e in etiketler]
        if ad in ustun:
            iyi.insert(0, f"{veri['sampiyon'][rakip][0]} karşısında genelde iyi bir seçim")
        if rakip in KARSI[rol].get(ad, []):
            kotu.insert(0, f"{veri['sampiyon'][rakip][0]} sana karşı genelde rahat oynar")
        # Tecrübe en fazla iki eşleşme etiketi kadar etkiler; bilinmeyen rakipte güvenli seçimler öne geçer
        puan = len(iyi) - len(kotu) + min(len(benim), 10) / 5 + (not rakip and ad in GUVENLI) + 100 * (ad == ben)
        sayfalar = [s for s in (sayfa_coz(s, etiketler, veri, ad) for s in b["sayfa"]) if s]
        if rakip and not ZOR & set(etiketler):
            sayfalar.reverse()
        return puan, {
            "ad": veri["sampiyon"][ad][0], "anahtar": ad, "iyi": iyi, "kotu": kotu, "plan": b["plan"], "sayfalar": sayfalar,
            "mac": len(benim), "galibiyet": sum(r["ben"]["kazandi"] for r in benim),
            "karsiMac": len(karsi), "karsiGalibiyet": sum(r["ben"]["kazandi"] for r in karsi)}

    # Hazır havuza oyuncunun bu rolde en az iki kez oynadığı ve şu an seçtiği şampiyonlar eklenir
    oynanan = Counter(r["ben"]["sampiyon"].lower() for r in rol_mac)
    adaylar = [ad for ad in veri["sampiyon"] if ad in HAVUZ[rol] or oynanan[ad.lower()] >= 2 or ad == ben]
    uygun = lambda ad: ad in veri["sampiyon"] and ad not in kapali and not (rakip and ayni(ad, rakip))
    sirala = lambda adlar: [k for _, k in sorted(map(kart, filter(uygun, adlar)), key=lambda x: -x[0])]
    karsi_secim = sorted((kart(k)[1] for k in ustun if uygun(k)), key=lambda x: -x["mac"])  # oynadıkların önce
    return {"yama": veri["yama"], "rakip": veri["sampiyon"][rakip][0] if rakip else None, "bilinen": bool(kayit),
            "etiketler": [ETIKET[e] for e in etiketler], "uyari": uyari,
            "ipuclari": [m for e, m in IPUCU[rol].items() if e in etiketler],
            "karsi": karsi_secim, "secenekler": sirala(adaylar)[:3]}
