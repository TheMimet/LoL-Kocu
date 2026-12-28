"""Maç öncesi önerileri: bilgi.py + oyuncunun kendi geçmişi + Riot'un güncel şampiyon/rün listesi."""
import itertools
import json
import urllib.request
from collections import Counter

import lolkoc
import meta
from bilgi import ETIKET, GUVENLI, HAVUZ, IPUCU, KALIP, KALIP_SAMPIYON, KALIP_SINIF, KARSI, RAKIP

DDRAGON = "https://ddragon.leagueoflegends.com"
RIOT_ETIKET = {"Tank": ["tank"], "Mage": ["buyu", "menzil"], "Marksman": ["menzil", "atak", "fiziksel"],
               "Assassin": ["dalis", "mobil"], "Fighter": ["fiziksel"]}
ZOR = {"erken", "dalis", "menzil", "kanca"}  # bu rakiplere karşı önce güvenli sayfa


# Not yoksa bakılacak diğer rol: alt koridorda iki rakip birlikte oynar, üst ve orta sık yer değiştirir
YEDEK = {"TOP": "MIDDLE", "MIDDLE": "TOP", "BOTTOM": "UTILITY", "UTILITY": "BOTTOM"}


# Rün parçaları (Riot'un açık verisinde yok; kimlikler istemciden okundu)
PARCA = {5008: ("Değişken Kuvvet", "AdaptiveForce"), 5005: ("Saldırı Hızı", "AttackSpeed"),
         5007: ("Yetenek Hızı", "CDRScaling"), 5010: ("Hareket Hızı", "MovementSpeed"), 5001: ("Zamanla Can Artışı", "HealthScaling"),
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
    if eski and "fiyat" not in eski:  # eski sürümün kaydı; internet yoksa onunla devam edilir
        try:
            return _oyun_indir(dosya, _al("/api/versions.json")[0])
        except OSError:
            if "esya" in eski and not yenile:
                return eski
            raise
    if eski and not yenile:
        return eski
    yama = _al("/api/versions.json")[0]
    if eski and eski["yama"] == yama:
        return eski
    return _oyun_indir(dosya, yama)


def _oyun_indir(dosya, yama):
    sampiyon = _al(f"/cdn/{yama}/data/tr_TR/champion.json")["data"]
    agac = _al(f"/cdn/{yama}/data/tr_TR/runesReforged.json")
    esya = _al(f"/cdn/{yama}/data/tr_TR/item.json")["data"]
    buyu = _al(f"/cdn/{yama}/data/tr_TR/summoner.json")["data"]
    veri = {"yama": yama, "sampiyon": {k: [d["name"], d["tags"]] for k, d in sampiyon.items()},
            "esya": {k: d["name"] for k, d in esya.items()}, "fiyat": {k: d["gold"]["total"] for k, d in esya.items()}, "buyu": {d["key"]: [d["name"], k] for k, d in buyu.items()},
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


def meta_sayfa(grup, toplam, veri):
    """meta.json'daki rün grubunu sayfa_coz ile aynı biçimde döndürür; güncel yamada geçersizse None."""
    n, g, ana, yan, parca = grup
    ad = {k: a for t in veri["run"].values() for s in t["sira"] for k, a in s.items()} | {k: t["ad"] for k, t in veri["run"].items()}
    anahtar = {i: k for k, i in veri["id"].items()}
    if not all(x in anahtar for x in ana + yan) or not all(p in PARCA for p in parca):
        return None
    bilgi = lambda x: [ad[anahtar[x]], veri["ikon"][anahtar[x]]]
    return {"ad": f"{ad[anahtar[ana[1]]]} + {ad[anahtar[yan[0]]]}", "zaman": "", "n": n, "g": g, "pay": n / toplam,
            "istemci": [ana[0], yan[0], ana[1:] + yan[1:] + parca], "ana": bilgi(ana[0]), "anaRun": [bilgi(x) for x in ana[1:]],
            "yan": bilgi(yan[0]), "yanRun": [bilgi(x) for x in yan[1:]],
            "parca": [[PARCA[p][0], f"perk-images/StatMods/StatMods{PARCA[p][1]}Icon.png"] for p in parca]}


def donanim(m, veri):
    """Üst ligde en sık bitirilen eşyalar, çizmeler ve büyüler: [[ad, resim], maçların kaçta kaçında]"""
    n, esya, bot, buyu = m.get("donanim") or (0, [], [], [])
    ad = lambda L: [[[k, veri["esya"][str(k)]], x / n] for k, x in L if str(k) in veri["esya"]]
    return {"n": n, "esya": ad(esya)[:6], "bot": ad(bot)[:2], "buyu": [[[veri["buyu"][str(b)] for b in ikili], x / n] for ikili, x in buyu if all(str(b) in veri["buyu"] for b in ikili)]}


def oynanis(m, veri):
    """Üst ligde en sık yetenek sırası, ilk alışveriş ve ilk üç eşya; adlarıyla"""
    o = m.get("oynanis")
    if not o:
        return None
    ad = lambda k: [k, veri["esya"].get(str(k), "")]
    return {**o, "ilk": [[ad(k) for k in o["ilk"][0]], o["ilk"][1]], "yollar": [[[ad(k), n, toplam] for k, n, toplam in yol] for yol in o.get("yollar") or [o["yol"]] if yol]}


def rakip_turu(rakipler, istat):
    """Görünen rakiplerin büyü payı ve türü (-1 fiziksel ağırlıklı, 0 karışık, 1 büyü ağırlıklı); dörtten az rakip biliniyorsa None"""
    t, pay = istat.get("tercih"), meta.buyu_payi(rakipler, istat.get("hasar", {}))
    return None if not t or pay is None else {"pay": pay, "tur": (pay >= t["esik"][1]) - (pay <= t["esik"][0])}


def tercih(rol, ad, istat, veri):
    """Üst ligde rakibin hasar türüne göre değişen eşyalar: [[no, ad], fiziksel ağırlıklıda oranı, büyü ağırlıklıda oranı]"""
    k = ((istat.get("tercih") or {}).get("roller", {}).get(rol) or {}).get(ad)
    return k and {"mac": k[:2], "esya": [[[e, veri["esya"][str(e)]], f / k[0], b / k[1]] for e, f, b in k[2] if str(e) in veri["esya"]]}


# Elle yazılmış etiketin seviye dilimlerindeki karşılığı (1-5, 6-10, 11-15, 16+). 1.097 lig maçında sınandı: "erken" olanlar ilk iki
# dilimde öne geçiyor ama sonra geri düşmüyor; "gec" olanlar ilk dilimde geride, 11. seviyeden sonra önde
SEVIYE_NOTU = {"erken": [1, 1, None, None], "gec": [-1, None, 1, 1]}
DAR_PAY = 30  # belirgin farkı olmayan dilime, payı en çok bu kadar altınsa başa baş denir; genişse belirsizdir


def seviye_gucu(rol, ad, istat):
    """Şampiyonun dört seviye dilimindeki durumu: 1 avantajlı, -1 dezavantajlı, 0 başa baş, None belirsiz.
    Ölçüm hiçbir dilimde sonuç vermiyorsa elle yazılmış nottan; o da yoksa None"""
    olcum = ((istat.get("seviye") or {}).get(rol) or {}).get(ad) or [None] * 4
    durum = [None if not x else (x[1] > 0) - (x[1] < 0) if abs(x[1]) > x[2] else 0 if x[2] <= DAR_PAY else None for x in olcum]
    if any(d is not None for d in durum):
        return {"not": False, "durum": durum, "olcum": olcum}
    etiketler = RAKIP[rol].get(ad, ("",))[0].split()
    durum = next((SEVIYE_NOTU[e] for e in etiketler if e in SEVIYE_NOTU), None)
    return durum and {"not": True, "durum": durum, "olcum": [None] * 4}


def ikilileri(rol, istat, veri):
    """Roldeki şampiyonların ölçülmüş takım arkadaşları: (şampiyon, arkadaşın rolü, arkadaş, maç, galibiyet)"""
    for r1, a1, r2, a2, n, g in istat.get("ikili", []):
        for r, a, er, e in ((r1, a1, r2, a2), (r2, a2, r1, a1)):
            if r == rol and a in veri["sampiyon"] and e in veri["sampiyon"]:
                yield a, er, e, n, g


def ortala(n, g, agirlik):
    """Az maçlı oranı %50'ye yaklaştırır"""
    return (g + agirlik / 2) / (n + agirlik)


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


def etiketleri(ad, veri):
    """Şampiyonun özellikleri: elle yazılmışsa o, yoksa Riot'un sınıfından"""
    yazili = next((r[ad][0].split() for r in RAKIP.values() if ad in r), None)
    return set(yazili or [e for t in veri["sampiyon"][ad][1] for e in RIOT_ETIKET.get(t, [])])


def takima_gore(ad, rakipler, takim, veri):
    """(artılar, eksiler): şampiyonun görünen karşı takıma ve kendi takımının eksiğine uygunluğu"""
    o, iyi, kotu = etiketleri(ad, veri), [], []
    grup = [etiketleri(k, veri) for k in rakipler]
    say = lambda *e: sum(bool(g & set(e)) for g in grup)
    if say("tank") >= 2 and "tankkiran" in o:
        iyi.append(f"Rakipte {say('tank')} dayanıklı var, tanklara karşı güçlü")
    if "tank" in o:
        for tur, ad_, zirh in ((("fiziksel", "atak"), "fiziksel", "zırh"), (("buyu",), "büyü", "büyü direnci")):
            if say(*tur) >= 3:
                iyi.append(f"Rakipte {say(*tur)} şampiyon {ad_} hasarı veriyor: {zirh} çok işine yarar")
    if say("dalis") >= 2:
        if o & {"cc", "koruyucu"}:
            iyi.append(f"Üstünüze atlayan {say('dalis')} rakip var, kontrolün onları durdurur")
        elif "menzil" in o and "mobil" not in o:
            kotu.append(f"{say('dalis')} rakip üstüne atlayabilir, konumuna çok dikkat ister")
    if say("menzil") >= 3 and o & {"kanca", "dalis"}:
        iyi.append(f"Rakipte {say('menzil')} menzilli var, onlara ulaşabilirsin")
    if say("cc") >= 3 and "dalis" in o and "tank" not in o:
        kotu.append(f"{say('cc')} rakibin kontrolü bol, içeri girince kilitlenebilirsin")
    grup = [etiketleri(k, veri) for k in takim]
    if len(grup) >= 3:
        if "tank" in o and not say("tank"):
            iyi.append("Takımında ön saf yok, bu açığı kapatır")
        if "buyu" in o and not say("buyu"):
            iyi.append("Takımında büyü hasarı yok, dengeyi sağlar")
        if o & {"fiziksel", "atak"} and "buyu" not in o and not say("fiziksel", "atak"):
            iyi.append("Takımında fiziksel hasar yok, dengeyi sağlar")
    return iyi, kotu


def hasar_dengesi(sampiyonlar, istat):
    """Takımın beklenen hasarının [fiziksel, büyü, gerçek] payları, üst lig ortalamalarından. Üçten az şampiyon biliniyorsa None"""
    H = [istat["hasar"][k][1:] for k in sampiyonlar if k in istat.get("hasar", {})]
    toplam = [sum(x) for x in zip(*H)]
    return [round(x / sum(toplam), 3) for x in toplam] if len(H) >= 3 else None


def basari(maclar):
    """(puan, artılar, eksiler): oyuncunun bu şampiyon ve roldeki sonuçları. Az maçta puan ortaya çekilir."""
    n = len(maclar)
    if not n:
        return 0, [], []
    g = sum(r["ben"]["kazandi"] for r in maclar)
    notlar = [x for r in maclar if "mac" in r and (x := lolkoc.mac_notlari(r["mac"]).get(r["mac"]["oyuncular"].index(r["ben"]))) is not None]
    altin = [r["fark15"][0] for r in maclar if r.get("fark15")]
    puan = min(n, 10) / 5 + 6 * ((g + 3) / (n + 6) - .5) + .6 * sum(x - 5 for x in notlar) / (len(notlar) + 4)
    iyi, kotu, ort = [], [], lambda x: sum(x) / len(x)
    if len(notlar) >= 3 and ort(notlar) >= 5.5:
        iyi.append(f"Ortalama maç notun {ort(notlar):.1f}, rol rakiplerinden iyisin".replace(".", ",", 1))
    if len(notlar) >= 3 and ort(notlar) <= 4:
        kotu.append(f"Ortalama maç notun {ort(notlar):.1f}, rol rakiplerinin gerisindesin".replace(".", ",", 1))
    if len(altin) >= 3 and abs(ort(altin)) >= 300:
        (iyi if ort(altin) > 0 else kotu).append(f"15. dakikada ortalama {abs(ort(altin)):.0f} altın {'öndesin' if ort(altin) > 0 else 'geridesin'}")
    if n >= 3 and g / n <= .4:
        kotu.append(f"Onunla {n} maçın {n - g} tanesini kaybettin")
    return puan, iyi, kotu


def oner(rol, rakip, maclar, veri, kapali=(), ben="", rakipler=(), takim=()):
    """rakip boşsa (henüz seçmediyse) her rakibe karşı oynanabilir sıralama verir.
    kapali: yasaklanan ya da alınan şampiyonlar; ben: oyuncunun seçtiği şampiyon (en üste gelir);
    rakipler, takim: seçimde görünen karşı takım ve takım arkadaşları."""
    rakipler, takim = ([k for k in x if k in veri["sampiyon"]] for x in (rakipler, takim))
    kayit = RAKIP[rol].get(rakip) or RAKIP.get(YEDEK.get(rol), {}).get(rakip)
    etiketler, uyari = [], None
    if kayit:
        t, uyari = kayit
        etiketler = t.split()
    elif rakip:
        etiketler = list(dict.fromkeys(e for t in veri["sampiyon"][rakip][1] for e in RIOT_ETIKET.get(t, [])))
    ayni = lambda a, b: a.lower() == b.lower()  # Riot API "FiddleSticks", Data Dragon "Fiddlesticks" yazıyor
    istat = meta.yukle()
    ust_lig = istat["roller"].get(rol, {})
    rol_mac = [r for r in maclar if r["ben"]["rol"] == rol]
    ustun = KARSI[rol].get(rakip, [])
    uyum = {}  # takım arkadaşlarının seçtikleriyle birlikte oynanınca; aynı ikili iki rolde görülürse maçı çok olan
    for a, _, e, n, g in ikilileri(rol, istat, veri):
        if e in takim and n > uyum.get((a, e), (0, 0))[0]:
            uyum[a, e] = n, g

    def kart(ad):
        b = HAVUZ[rol].get(ad) or {"iyi": {}, "kotu": {}, "plan": "", "sayfa": [KALIP[KALIP_SAMPIYON.get(ad) or KALIP_SINIF[veri["sampiyon"][ad][1][0]]]]}
        benim = [r for r in rol_mac if ayni(r["ben"]["sampiyon"], ad)]
        karsi = [r for r in benim if rakip and r["rakip"] and ayni(r["rakip"]["sampiyon"], rakip)]
        iyi = [m for e, m in b["iyi"].items() if e in etiketler]
        kotu = [m for e, m in b["kotu"].items() if e in etiketler]
        # Koridor eşleşmesi: yeterli üst lig maçı varsa ölçülen oran, yoksa elle yazılmış bilgi
        m = ust_lig.get(ad, {"n": 0, "g": 0, "sayfa": [], "rakip": {}})
        en, eg = m["rakip"].get(rakip, (0, 0))
        esles = 25 * (ortala(en, eg, 50) - .5)
        olculen = en >= 40
        iyi_esles = ad in ustun and not (olculen and eg / en < .5) or olculen and esles >= .5
        kotu_esles = rakip in KARSI[rol].get(ad, []) and not (olculen and eg / en > .5) or olculen and esles <= -.5
        if olculen and (iyi_esles or kotu_esles):
            (iyi if iyi_esles else kotu).insert(0, f"{veri['sampiyon'][rakip][0]} karşısında üst liglerde %{100 * eg / en:.0f} kazanıyor ({en} maç)")
        elif iyi_esles:
            iyi.insert(0, f"{veri['sampiyon'][rakip][0]} karşısında genelde iyi bir seçim")
        elif kotu_esles:
            kotu.insert(0, f"{veri['sampiyon'][rakip][0]} sana karşı genelde rahat oynar")
        genel = 15 * (ortala(m["n"], m["g"], 100) - .5)
        if m["n"] >= 50 and abs(genel) >= .25:
            (iyi if genel > 0 else kotu).append(f"Bu yamada üst liglerde %{100 * m['g'] / m['n']:.0f} kazanıyor ({m['n']} maç)")
        if not rakip and ad in GUVENLI and ad in RAKIP[rol]:
            iyi.append("Çoğu rakibe karşı rahat oynanır")
        for hedef, ek in zip((iyi, kotu), takima_gore(ad, rakipler, takim, veri)):
            hedef += ek
        for (a, e), (n, g) in uyum.items():
            if a == ad and abs(ortala(n, g, 50) - .5) >= .02:
                (iyi if g * 2 > n else kotu).append(f"Takımındaki {veri['sampiyon'][e][0]} ile üst liglerde %{100 * g / n:.0f} kazanıyor ({n} maç)")
        # Koridor eşleşmesi iki kat sayılır, bu rolde hiç oynanmamış şampiyon bir geriden başlar; bu rakibe karşı kendi sonucun da eklenir
        puan = len(iyi) - len(kotu) + iyi_esles - kotu_esles + esles + genel + 100 * (ad == ben) - (bool(rol_mac) and not benim)
        kk = sum(r["ben"]["kazandi"] for r in karsi)
        sonuc, arti, eksi = basari(benim)
        puan += sonuc + 4 * ((kk + 1) / (len(karsi) + 2) - .5)
        iyi, kotu = iyi + arti, kotu + eksi
        sayfalar = [s for s in (sayfa_coz(s, etiketler, veri, ad) for s in b["sayfa"]) if s]
        if rakip and not ZOR & set(etiketler):
            sayfalar.reverse()
        olculen_sayfa = [s for s in (meta_sayfa(g, m["n"], veri) for g in m["sayfa"]) if s]
        # Ölçülen sayfalar önde; elle yazılanlardan yalnızca bu şampiyona özel olanlar kalır
        sayfalar = olculen_sayfa + (sayfalar if ad in HAVUZ[rol] or not olculen_sayfa else [])
        return puan, {
            "ad": veri["sampiyon"][ad][0], "anahtar": ad, "ustun": iyi_esles, "ust": [m["n"], m["g"]], "iyi": iyi, "kotu": kotu, "plan": b["plan"], "sayfalar": sayfalar, "donanim": donanim(m, veri), "oynanis": oynanis(m, veri), "tercih": tercih(rol, ad, istat, veri), "seviye": seviye_gucu(rol, ad, istat),
            "mac": len(benim), "galibiyet": sum(r["ben"]["kazandi"] for r in benim),
            "karsiMac": len(karsi), "karsiGalibiyet": kk}

    # Adaylar: bu rolde oynanan bütün şampiyonlar. Önermek için bir neden (artı, kendi maçın ya da hazır notum) gerekir
    oynanan = Counter(r["ben"]["sampiyon"].lower() for r in rol_mac)
    adaylar = {*RAKIP[rol], *HAVUZ[rol], *ustun, *(k for k, m in ust_lig.items() if m["n"] >= 50), ben, *(ad for ad in veri["sampiyon"] if oynanan[ad.lower()])}
    uygun = lambda ad: ad in veri["sampiyon"] and ad not in kapali and not (rakip and ayni(ad, rakip))
    sirali = [k for _, k in sorted(map(kart, sorted(filter(uygun, adaylar))), key=lambda x: -x[0])]
    sirali = [k for k in sirali if k["iyi"] or k["mac"] or k["anahtar"] in HAVUZ[rol] or k["anahtar"] == ben]
    return {"yama": veri["yama"], "rakip": veri["sampiyon"][rakip][0] if rakip else None, "bilinen": bool(kayit),
            "etiketler": [ETIKET[e] for e in etiketler], "uyari": uyari,
            "ipuclari": [m for e, m in IPUCU[rol].items() if e in etiketler],
            "rakipSeviye": seviye_gucu(rol, rakip, istat) if rakip else None, "takimda": len(rakipler), "rakipTuru": rakip_turu(rakipler, istat), "denge": {"rakip": hasar_dengesi(rakipler, istat), "takim": hasar_dengesi({*takim, ben}, istat)}, "istat": {k: istat[k] for k in ("yama", "mac", "tarih")},
            "secenekler": [k for i, k in enumerate(sirali) if i < 12 or k["ustun"] or k["mac"] > 1]}


def guclular(rol, maclar, veri, ben="", kac=5):
    """Meta sayfası: roldeki şampiyonların üst lig oranları, oyuncunun havuzuna göre ban ve havuza ekleme önerileri.
    ben: bu maçta oynamak istediği şampiyon; biliniyorsa banlar havuza değil ona göre seçilir. kac: en çok kaç ban adayı"""
    istat = meta.yukle()
    lig, toplam = istat["roller"].get(rol, {}), max(1, istat["mac"])
    ad = lambda k: veri["sampiyon"][k][0]
    asil = {k.lower(): k for k in veri["sampiyon"]}  # Riot API "FiddleSticks", Data Dragon "Fiddlesticks" yazıyor
    benim, karsi = {}, {}
    for r in (r for r in maclar if r["ben"]["rol"] == rol):
        for p, kayit in ((r["ben"], benim), (r["rakip"], karsi)):
            if p and (k := asil.get(p["sampiyon"].lower())):
                s = kayit.setdefault(k, [0, 0])
                s[0] += 1
                s[1] += r["ben"]["kazandi"]
    lig = {k: m for k, m in lig.items() if k in veri["sampiyon"]}
    guc = lambda k: ortala(lig[k]["n"], lig[k]["g"], 100) - .5
    esles = lambda k, e: lig[k]["rakip"].get(e, (0, 0)) if k in lig else (0, 0)
    yuzde = lambda n, g: f"%{100 * g / n:.0f}"
    ana = {k: s[0] for k, s in sorted(benim.items(), key=lambda x: -x[1][0]) if s[0] >= 3}
    pay = {k: n / sum(ana.values()) for k, n in ana.items()}

    liste = []
    for k, m in lig.items():
        if m["n"] < 50:
            continue
        p, hata = m["g"] / m["n"], 1.96 * (.25 / m["n"]) ** .5  # %95 güven aralığı
        iyi_zor = sorted(((e, n, g) for e, (n, g) in m["rakip"].items() if n >= 40 and e in veri["sampiyon"]), key=lambda x: -ortala(x[1], x[2], 50))
        liste.append({"ad": ad(k), "anahtar": k, "n": m["n"], "oran": p, "hata": hata, "guc": (p - hata > .5) - (p + hata < .5), "pay": m["n"] / toplam, "yasak": istat["yasak"].get(k, 0) / istat["yasakMac"] if istat.get("yasakMac") else None,
                      "iyi": [[e, ad(e), n, g] for e, n, g in iyi_zor if g * 2 > n][:3], "zor": [[e, ad(e), n, g] for e, n, g in iyi_zor[::-1] if g * 2 < n][:3],
                      "benim": benim.get(k, [0, 0])})
    liste.sort(key=lambda x: -guc(x["anahtar"]))

    ban, ban_pay = [], {ben: 1} if ben in lig else pay
    for e in (e for e in lig if e not in ana and e != ben):
        havuz = sum(w * (.5 - ortala(*esles(k, e), 50)) for k, w in ban_pay.items())
        n, g = karsi.get(e, (0, 0))
        tehdit = 2 * havuz + guc(e) + .5 * (.5 - ortala(n, g, 10))
        neden = [f"{ad(k)} oynarken üst liglerde yalnızca {yuzde(en, eg)} kazandırıyor ({en} maç)" for k in ban_pay for en, eg in [esles(k, e)] if en >= 40 and eg / en <= .48][:2]
        if n >= 3 and g * 2 < n:
            neden.append(f"Ona karşı {n} maçın {n - g} tanesini kaybettin")
        if lig[e]["n"] >= 50 and guc(e) >= .01:
            neden.append(f"Bu yamada {yuzde(lig[e]['n'], lig[e]['g'])} kazanıyor ({lig[e]['n']} maç)")
        if tehdit > 0 and neden:
            ban.append((tehdit * lig[e]["n"] / toplam, {"ad": ad(e), "anahtar": e, "pay": lig[e]["n"] / toplam, "neden": neden}))

    ekle = []
    zorlar = [e for e in lig if sum(w * (.5 - ortala(*esles(k, e), 50)) for k, w in pay.items()) >= .01]
    sinif = Counter(t for k, n in ana.items() for t in veri["sampiyon"][k][1][:1] * n)
    for k in (k for k in lig if ana and lig[k]["n"] >= 50 and benim.get(k, [0])[0] < 3 and guc(k) > -.01):
        kapatir = [e for e in zorlar if esles(k, e)[0] >= 40 and esles(k, e)[1] * 2 > esles(k, e)[0]]
        benzer = next((t for t in veri["sampiyon"][k][1][:1] if sinif[t]), None)
        neden = []
        if kapatir:
            kapatir.sort(key=lambda e: -lig[e]["n"])
            neden.append("Havuzunun zorlandığı " + ", ".join(map(ad, kapatir[:3])) + " karşısında kazanıyor")
        if guc(k) >= .01:
            neden.append(f"Bu yamada {yuzde(lig[k]['n'], lig[k]['g'])} kazanıyor ({lig[k]['n']} maç)")
        if neden and benzer:
            neden.append(f"{ad(next(c for c in ana if veri['sampiyon'][c][1][0] == benzer))} ile aynı sınıftan, tarzı tanıdık gelir")
        if neden:
            ekle.append((guc(k) + .01 * len(kapatir) + .015 * bool(benzer), {"ad": ad(k), "anahtar": k, "neden": neden}))
    ikili = [{"anahtar": a, "ad": ad(a), "esRol": lolkoc.ROL[er], "es": e, "esAd": ad(e), "n": n, "oran": g / n, "hata": 1.96 * (.25 / n) ** .5}
             for a, er, e, n, g in sorted(ikilileri(rol, istat, veri), key=lambda x: -ortala(x[3], x[4], 100)) if g * 2 > n][:10]
    for x in ikili:
        x["guc"] = int(x["oran"] - x["hata"] > .5)
    ilk = lambda x, n=5: [v for _, v in sorted(x, key=lambda y: -y[0])[:n]]
    return {"istat": {k: istat[k] for k in ("yama", "mac", "tarih")}, "havuz": [ad(k) for k in ana], "liste": liste, "ikili": ikili, "ban": ilk(ban, kac), "ekle": ilk(ekle)}
