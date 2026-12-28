"""Neden kaybediyorsun: kayıpların nasıl geldiği, koptuğu an ve hataların azalıp azalmadığı.

Kazanma şansı yalnızca dakika ve takım altın farkından gelir; katsayılar üst lig maçlarından ölçülür (meta.sans_katsayilari).
"""
import math
from collections import Counter

import lolkoc
import meta

SANS = [.3] * 36  # özet eskiyse
SURE = 3  # kırılma anı kaç dakikalık bir aralıkta aranır
ASAMA = (("Koridor", 0, 14), ("Orta oyun", 14, 25), ("Geç oyun", 25, 999))
TUR = {
    "onde": ("Öndeyken kaybedilenler", "Kazanma şansın en az bir kez %70 ya da üstüne çıkmıştı."),
    "koridor": ("Koridorunda geri düştüklerin", "15. dakikada rakibinden en az 500 altın gerideydin."),
    "takim": ("Takımın erken geri düştüğü maçlar", "Sen rakibinle başa baş ya da öndeydin, ama 15. dakikada takımın gerideydi."),
    "basabas": ("Başa baş giderken kopanlar", "15. dakikaya kadar iki taraf da belirgin öne geçmemişti."),
}


def sans(fark, dk, katsayi):
    """Bu dakikada bu altın farkıyla kazanma oranı. katsayi: dakika başına, 1000 altının etkisi"""
    return 1 / (1 + math.exp(-katsayi[min(int(dk), len(katsayi) - 1)] * fark / 1000))


def seyir(mac, takim, katsayi):
    return [sans(f, dk, katsayi) for dk, f in enumerate(lolkoc.altin_farki(mac, takim))]


def kirilma(s):
    """Kazanma şansının SURE dakikada en çok düştüğü an: (başlangıç dakikası, önce, sonra)"""
    i = max(range(len(s) - SURE), key=lambda i: s[i] - s[i + SURE])
    return i, s[i], s[i + SURE]


def asamalar(r, s):
    """Koridor, orta oyun ve geç oyun: kazanma şansı nereden nereye geldi, o sırada ölümlerin ve iki tarafın hedefleri"""
    n = len(s) - 2  # son kare maçın bittiği andır, grafikte de gösterilmez
    sonuc = []
    for ad, bas, son in ASAMA:
        if bas >= n:
            break
        bit = min(son, n)
        olan = lolkoc.pencere(r["mac"], r["ben"]["takim"], bas, bit)
        sonuc.append({"ad": ad, "bas": bas, "son": bit, "once": s[bas], "sonra": s[bit], "olum": sum(bas <= o["dk"] < bit for o in r["olumler"] or []),
                      "kesim": olan["kesim"], "takimOlum": len(olan["olum"]), "biz": Counter(olan["biz"]).most_common(), "rakip": Counter(olan["rakip"]).most_common()})
    return sonuc


def tur(r, s):
    if max(s[10:], default=0) >= .7:
        return "onde"
    if r.get("fark15", [0])[0] <= -500:
        return "koridor"
    return "takim" if s[min(15, len(s) - 1)] < .4 else "basabas"


def olum_bedeli(r, katsayi):
    """Ölümlerin rakibe verdiği altının, o anki kazanma şansından götürdüğü toplam (0-1)"""
    fark, toplam = lolkoc.altin_farki(r["mac"], r["ben"]["takim"]), 0
    for e in r["mac"]["olaylar"]:
        if e["type"] == "CHAMPION_KILL" and e["victimId"] == r["ben"]["pid"]:
            dk = min(e["timestamp"] // 60000, len(fark) - 1)
            toplam += sans(fark[dk], dk, katsayi) - sans(fark[dk] - e.get("bounty", 0) - e.get("shutdownBounty", 0), dk, katsayi)
    return toplam


def baronlar(L):
    """Takımın aldığı her Baron'dan sonraki SURE dakikada (güçlendirme de bu kadar sürer) yıkılan yapılar ve ölümler, yeniden eskiye"""
    sonuc = []
    for r in L:
        for e in r["mac"]["olaylar"]:
            if e["type"] == "ELITE_MONSTER_KILL" and e["monsterType"] == "BARON_NASHOR" and e.get("killerTeamId") == r["ben"]["takim"]:
                dk = e["timestamp"] / 60000
                p = lolkoc.pencere(r["mac"], r["ben"]["takim"], dk, dk + SURE)
                sonuc.append({"id": r["id"], "dk": int(dk), "yapi": sum(x in ("kule", "inhibitör") for x in p["biz"]),
                              "olum": p["olum"].count(r["ben"]["pid"]), "takimOlum": len(p["olum"]), "kazandi": r["ben"]["kazandi"]})
    return sonuc


def dovusler(L):
    """Takımın kazandığı dövüşler ve ardından hedef alınıp alınmadığı, yeniden eskiye"""
    return [{"id": r["id"], "zaman": lolkoc.saat(d["ms"]), "alinan": d["alinan"], "olen": len(d["olen"]), "bolge": d["bolge"], "hedef": bool(d["biz"]),
             "rakip": list(dict.fromkeys(d["rakip"])), "kazandi": r["ben"]["kazandi"]} for r in L for d in lolkoc.dovusler(r["mac"], r["ben"]["takim"])]


def acilislar(L):
    """Takım dövüşlerinde herkesten önce kimin öldüğü ve dövüşün sonucu, yeniden eskiye. kim: sen, arkadas ya da rakip.
    Oyuncunun katılmadığı dövüşler de girer: yalnız can ya da asist alınanlar sayılsaydı, sağ çıkılıp kaybedilen dövüşler eksik kalırdı."""
    sonuc = []
    for r in L:
        ben, biz = r["ben"], {p["pid"] for p in r["mac"]["oyuncular"] if p["takim"] == r["ben"]["takim"]}
        for g in reversed(lolkoc.takim_dovusleri(r["mac"])):
            ilk, yer = g[0]["victimId"], g[0]["position"]
            alinan, olen = lolkoc.skor(g, biz)
            sonuc.append({"id": r["id"], "zaman": lolkoc.saat(g[0]["timestamp"]), "kim": "sen" if ilk == ben["pid"] else "arkadas" if ilk in biz else "rakip",
                          "esin": bool(r["rakip"]) and ilk == r["rakip"]["pid"], "alinan": alinan, "olen": olen,
                          "bolge": lolkoc.bolge(*lolkoc.cevir(yer["x"], yer["y"], ben["takim"])), "kazandi": ben["kazandi"]})
    return sonuc


def hedefler(L):
    """Ejder, Baron, Alamet ve Atakhan alınırken oyuncunun nerede olduğu ve hedefi kimin aldığı, yeniden eskiye"""
    return [{"id": r["id"], "zaman": lolkoc.saat(h.pop("ms")), "rol": r["ben"]["rol"], **h, "kazandi": r["ben"]["kazandi"]}
            for r in L for h in reversed(lolkoc.hedef_yerleri(r["mac"], r["ben"]))]


def seri(var):
    """var: yeniden eskiye, hata o maçta var mı. (şu anki hatasız seri, en uzun hatasız seri)"""
    simdi = next((i for i, v in enumerate(var) if v), len(var))
    en, n = 0, 0
    for v in var:
        n = 0 if v else n + 1
        en = max(en, n)
    return simdi, en


def iz(kod, L):
    """Hatanın oyuncunun kendi kayıtlarındaki izi: nerede, ne zaman, neyle birlikte. Ölçülemiyorsa genel öneri."""
    olan = [r for r in L if kod in r["hata"]]
    secim = {"olum": lambda o: True, "bedel": lambda o: o["bedel"], "eksik": lambda o: o["eksik"], "acilis": lambda o: o["acilis"], "1v1": lambda o: o["tur"] == "1v1", "gank": lambda o: o["tur"] == "gank", "yakalanma": lambda o: o["tur"] == "yalnız yakalanma"}.get(kod)
    if secim:
        O = [o for r in olan for o in r["olumler"] if secim(o)]
        en = lambda f: Counter(map(f, O)).most_common(1)[0]
        yer, n = en(lambda o: o["bolge"])
        evre, m = en(lambda o: "ilk 14 dakikada" if o["dk"] < 14 else "14–25. dakikalarda" if o["dk"] < 25 else "25. dakikadan sonra")
        giden = Counter(x for o in O for x in o["bedel"]).most_common(3)
        t, k = en(lambda o: o["tur"])
        if kod == "acilis":
            return f"Bu maçlarda {len(O)} dövüşte herkesten önce öldün, {sum(o['acilis'][0] < o['acilis'][1] for o in O)} tanesini takımın kaybetti. En sık yer {yer} ({n}), en çok {evre} ({m})."
        return ((f"{len(O)} ölümünün ardından {', '.join(f'{v} {a}' for a, v in giden)} gitti." if kod == "bedel" else f"Bu maçlardaki {len(O)} ölümün {k} tanesi {t}." if kod == "olum" else f"Bu maçlarda böyle {len(O)} ölüm var.")
                + f" En sık yer {yer} ({n}), en çok {evre} ({m}).")
    if kod == "kacan":
        K = [x for r in olan for x in lolkoc.kacanlar(r["dovus"])]
        yer, n = Counter(x["yer"] for x in K).most_common(1)[0]
        return f"Bu maçlarda takımın {len(K)} savaşı sen uzakta CS toplarken kaybetti. En sık olduğun yer {yer} ({n}). {lolkoc.COZUM[kod][1]}"
    if kod in ("erken", "altin"):
        ort = lambda D, f: sum(map(f, D)) / len(D) if D else None
        erken = lambda r: sum(o["dk"] < 15 for o in r["olumler"])
        diger = [r for r in L if kod not in r["hata"]]
        f15 = ort([r for r in olan if r.get("fark15")], lambda r: r["fark15"][0])
        cs = ort([r for r in olan if r.get("fark15")], lambda r: r["fark15"][2])
        if f15 is not None and diger:
            v = lambda x: f"{x:.1f}".replace(".", ",")
            return (f"Bu maçlarda 15. dakikada ortalama {abs(f15):.0f} altın ve {abs(cs):.0f} CS {'geridesin' if f15 < 0 else 'öndesin'}. " if (f15 < 0) == (cs < 0) else f"Bu maçlarda 15. dakikada ortalama altın farkın {f15:+.0f}, CS farkın {cs:+.0f}. ") \
                + f"İlk 15 dakikada {v(ort(olan, erken))} kez ölüyorsun, diğer maçlarında {v(ort(diger, erken))}."
    return lolkoc.COZUM[kod][1]


def gorevler(maclar):
    """Her maç için o maça girerken gösterilen hedef (lolkoc.hedef_sec) ve tutup tutmadığı: {maç: [ad, tuttu mu, ayrıntı]}"""
    cift = lolkoc.ciftler(maclar)
    sonuc = {}
    for i, (r, _) in enumerate(cift):
        if len(cift) - i <= 10:  # öncesinde en az 10 maç olmalı
            break
        o, once, _ = lolkoc.hedef_sec(cift[i + 1:], r["ben"]["rol"])
        if o:
            sonuc[r["id"]] = [lolkoc.COZUM[o[0]][0], o[0] not in r["hata"], r["hata"].get(o[0], ""), o[1], len(once)]
    return sonuc


def katsayilar():
    return meta.yukle().get("sans") or SANS


def analiz(maclar, katsayi):
    """maclar: lolkoc.incele() sonuçları, yeniden eskiye"""
    L = [r for r in maclar if r["olumler"] is not None and len(r["mac"]["kareler"]) > 15]
    kayip, turler, asama = [], {k: [] for k in TUR}, Counter()
    for r in (r for r in L if not r["ben"]["kazandi"]):
        s = seyir(r["mac"], r["ben"]["takim"], katsayi)
        dk, once, sonra = kirilma(s)
        asama[max(asamalar(r, s), key=lambda a: a["once"] - a["sonra"])["ad"]] += 1
        olan = lolkoc.pencere(r["mac"], r["ben"]["takim"], dk, dk + SURE)
        olumun = [{k: o[k] for k in ("zaman", "tur", "bolge")} for o in r["olumler"] if dk <= o["dk"] < dk + SURE]
        k = {"id": r["id"], "tur": tur(r, s), "zirve": max(s[5:]), "dk": dk, "son": dk + SURE, "once": once, "sonra": sonra, "olumun": olumun,
             "takimOlum": len(olan["olum"]), "kesim": olan["kesim"], "giden": Counter(olan["rakip"]).most_common(),
             "beklenen": 1 - math.exp(-SURE * r["ben"]["d"] / r["dk"])}
        kayip.append(k)
        turler[k["tur"]].append(k["id"])
    icinde = [k for k in kayip if k["olumun"]]
    olum = [o for k in icinde for o in k["olumun"]]

    # Hata sayaçları ve hatasız maçların sonucu: maç sonucuyla en ilişkili üç hata
    cift = lolkoc.ciftler(L)
    kodlar = [x[0] for x in lolkoc.oncelikler(cift)[:3]]
    sayac = [{"ad": lolkoc.COZUM[k][0], "cozum": iz(k, L), "seri": seri([k in r["hata"] for r in L])[0], "rekor": seri([k in r["hata"] for r in L])[1],
              "son": [[r["id"], k in r["hata"], r["hata"].get(k, "")] for r in L[:20]]} for k in kodlar]
    temiz = {}
    for r in L:
        n, g = temiz.get(x := sum(k in r["hata"] for k in kodlar), (0, 0))
        temiz[x] = n + 1, g + r["ben"]["kazandi"]
    # Onar maçlık dilimler, eskiden yeniye; dolmayan en eski dilim atılır
    dilim = [L[i:i + 10] for i in range(0, len(L) - 9, 10)][::-1]
    ort = lambda D, f: sum(map(f, D)) / len(D)
    return {"mac": len(L), "kayip": kayip, "turler": [[*TUR[k], ids] for k, ids in sorted(turler.items(), key=lambda x: -len(x[1])) if ids],
            "kirilmada": {"n": len(icinde), "beklenen": sum(k["beklenen"] for k in kayip), "turler": Counter(o["tur"] for o in olum).most_common(), "bolgeler": Counter(o["bolge"] for o in olum).most_common(3)},
            "baron": baronlar(L), "dovus": dovusler(L), "acilis": acilislar(L), "hedef": hedefler(L), "asama": [[ad, bas, son, asama[ad]] for ad, bas, son in ASAMA], "sayac": sayac, "temiz": sorted([x, *v] for x, v in temiz.items()),
            "dilim": [{"tarih": [D[-1]["tarih"], D[0]["tarih"]], "g": sum(r["ben"]["kazandi"] for r in D), "bedel": ort(D, lambda r: olum_bedeli(r, katsayi)), "olum": ort(D, lambda r: r["ben"]["d"]),
                       "hata": ort(D, lambda r: sum(k in r["hata"] for k in kodlar))} for D in dilim]}
