"""Güncel yamanın rün ve eşleşme istatistikleri, üst liglerin Tek/Çift maçlarından.

  py meta.py topla 60    60 dakika maç toplar (meta_ham.jsonl, ARAM için aram_ham.jsonl), sonra özeti yazar
  py meta.py ozet        yalnızca özeti (meta.json) yeniden yazar

Riot'un istek sınırı bölge başınadır: Kore ve Kuzey Amerika'dan toplandığı için programın kullandığı
Avrupa sınırına dokunmaz. ARAM maçları için de Güneydoğu Asya'nın ayrı sınırı kullanılır. Oyuncu kimliği saklanmaz. Program özeti kurulumla alır, sonra depodaki yenisini indirir.
Depodaki özeti her gün .github/workflows/meta.yml yeniler.
"""
import itertools
import json
import math
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import lolkoc

HAM, OZET, ARAM_HAM = lolkoc.KOK / "meta_ham.jsonl", lolkoc.KOK / "meta.json", lolkoc.KOK / "aram_ham.jsonl"
YERLER = (("kr", "asia"), ("na1", "americas"))
ARAM_YERI, ARAM_KUYRUK = ("sg2", "sea"), 450
ARALIK = 1.25  # saniye; sınır 120 saniyede 100 istek
ADRES = "https://raw.githubusercontent.com/TheMimet/LoL-Kocu/main/meta.json"
EN_AZ_SAYFA, EN_AZ_ESLESME = 10, 20
EN_AZ_IKILI = 40
EN_AZ_SANS = 2000  # dakika başına ölçüm
EN_AZ_DONANIM = 20  # eşya bilgisi olan maç
EN_AZ_CIZELGE = 20  # yetenek sırası bilinen maç
EN_AZ_ADIM = 15  # eşya yolunun bir adımı için maç
EN_AZ_TARAF = 20  # büyü ve fiziksel ağırlıklı rakiplerin her birine karşı maç
TOTEM = {3340, 3363, 3364, 2055}
EN_AZ_YAMA = 1500  # yeni yamaya bu kadar maç birikince geçilir
EN_AZ_ARAM = 2500  # ARAM'da roller olmadığı için şampiyon başına maç daha çoktur, ama ortalamalar yama başında oynamasın
EN_AZ_SEVIYE = 40  # bir seviye dilimini gören maç
CIZELGE_PAYI = 1 / 3  # her maçın çizelgesi ayrı bir istek; yetenek ve alış sırası için bu kadarı yeter
DONUSEN = {3042: 3004, 3040: 3003, 3121: 3119}  # maçta kendiliğinden dönüşen eşya -> satın alınan hali
KIRILIM = threading.Lock()


YENILIK = lambda v: (v["tarih"], v["mac"], len(v))  # aynı gün daha çok maçla ya da yeni bir ölçümle yeniden özetlenebilir


def yukle():
    """İndirilmiş ve kurulumla gelen özetin yenisi; hiçbiri yoksa boş özet"""
    veri = {"yama": "", "mac": 0, "tarih": "", "roller": {}}
    for dosya in {OZET, lolkoc.KOD / "meta.json"}:
        if dosya.exists():
            try:
                veri = max(veri, json.loads(dosya.read_text(encoding="utf-8")), key=YENILIK)
            except (ValueError, KeyError):  # yarım kalmış dosya
                pass
    return veri


def indir():
    """Depoda daha yeni özet varsa alır (üç saatte bir bakar)."""
    im = lolkoc.KOK / "meta.bakildi"
    if im.exists() and time.time() - im.stat().st_mtime < 3 * 3600:
        return
    with urllib.request.urlopen(urllib.request.Request(ADRES, headers={"User-Agent": "lolkoc/1.0"}), timeout=20) as r:
        yeni = json.load(r)
    im.touch()
    if YENILIK(yeni) > YENILIK(yukle()):
        lolkoc.yaz("meta.json", yeni)


def ayikla(mac, kuyruk=420):
    """Maçtan yalnızca gerekenler: [şampiyon, rol, kazandı, [ana ağaç, 4 rün], [yan ağaç, 2 rün], [3 parça], [eşyalar], [büyüler]] x10
    ve yasaklananlar; ARAM'da rol boştur, h: kişi başına [hasar, ölüm]. Geçersizse None"""
    b, aram = mac["info"], kuyruk == ARAM_KUYRUK
    if b.get("queueId") != kuyruk or b["gameDuration"] < (360 if aram else 600):
        return None
    kisiler = []
    for p in b["participants"]:
        ana, yan = p["perks"]["styles"]
        s = p["perks"]["statPerks"]
        kisiler.append([p["championId"], p["teamPosition"], int(p["win"]), [ana["style"], *(x["perk"] for x in ana["selections"])],
                        [yan["style"], *sorted(x["perk"] for x in yan["selections"])], [s["offense"], s["flex"], s["defense"]],
                        sorted({p[f"item{i}"] for i in range(6)} | {p.get("roleBoundItem", 0)}), sorted((p["summoner1Id"], p["summoner2Id"]))])
    if len(kisiler) != 10 or not aram and sorted(k[1] for k in kisiler) != sorted([*lolkoc.ROL] * 2):
        return None
    return {**({"h": [[p["totalDamageDealtToChampions"], p["deaths"]] for p in b["participants"]]} if aram else {}),
            "id": mac["metadata"]["matchId"], "yama": ".".join(b["gameVersion"].split(".")[:2]), "sure": b["gameDuration"] // 60, "k": kisiler,
            "yasak": sorted({y["championId"] for t in b["teams"] for y in t["bans"]} - {-1})}


def seviye_dilimi(seviye):
    """0: 1-5. seviye, 1: 6-10, 2: 11-15, 3: 16 ve üstü (ultinin geliştiği seviyeler)"""
    return min(3, max(0, seviye - 1) // 5)


def seviye_farklari(kareler, k):
    """Kişi başına, her seviye diliminde [dakika, rol rakibinden ne kadar fazla altın kazandığı]. k: ayikla()'daki on kişi.
    Son kare maçın bitişidir, tam dakika sürmediği için sayılmaz."""
    sonuc = []
    for no, kisi in enumerate(k):
        ben, rakip = str(no + 1), str(1 + next(i for i, x in enumerate(k) if x[1] == kisi[1] and i != no))
        dilim = [[0, 0] for _ in range(4)]
        fark = [kare[ben]["totalGold"] - kare[rakip]["totalGold"] for kare in kareler[:-1]]
        for i in range(1, len(fark) - 1):
            d = dilim[seviye_dilimi(lolkoc.seviye(kareler[i][ben]["xp"]))]
            d[0] += 1
            d[1] += fark[i + 1] - fark[i]
        sonuc.append(dilim)
    return sonuc


def cizelge_ozeti(cizelge, kisiler):
    """z: kişi başına [yetenek sırası, [ilk alışveriş], [sonra alınanlar, ilk alınışına göre], [fiziksel, büyü, gerçek hasar]]
    f: mavi takımın dakika başındaki altın farkı, s: seviye_farklari(); ARAM'da rol rakibi olmadığı için yalnız z
    kisiler: ayikla()'daki on kişi"""
    kareler = cizelge["info"]["frames"]
    sira = lolkoc.siralar([e for kare in kareler for e in kare["events"]])
    sonuc = []
    for k in map(str, range(1, 11)):
        alinan, hasar = sira["alisveris"].get(k, []), kareler[-1]["participantFrames"][k]["damageStats"]
        sonuc.append([sira["yetenek"].get(k, ""), sorted(e for dk, e in alinan if dk < 1.5), list(dict.fromkeys(e for dk, e in alinan if dk >= 1.5)),
                      [hasar[f"{tur}DamageDoneToChampions"] for tur in ("physical", "magic", "true")]])
    if not kisiler[0][1]:
        return {"z": sonuc}
    altin = lambda kare, takim: sum(kare["participantFrames"][str(k)]["totalGold"] for k in takim)
    return {"z": sonuc, "f": [altin(k, range(1, 6)) - altin(k, range(6, 11)) for k in kareler],
            "s": seviye_farklari([kare["participantFrames"] for kare in kareler], kisiler)}


def topla(dakika):
    import aram  # o da bu modülü kullanır
    anahtar = os.environ.get("RIOT_API_KEY") or lolkoc.ayarlar()["RIOT_API_KEY"]
    var = {json.loads(x)["id"] for ham in (HAM, ARAM_HAM) if ham.exists() for x in ham.read_text(encoding="utf-8").splitlines()}
    bitis = time.time() + dakika * 60

    def bolge(sunucu, kita, kuyruk, ham):
        def al(yol, yer):
            t = time.time()
            try:
                return lolkoc.istek(yol, anahtar, yer)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                return None
            finally:
                time.sleep(max(0, ARALIK - (time.time() - t)))
        oyuncular = []
        for lig in ("challenger", "grandmaster", "master"):
            oyuncular += [e["puuid"] for e in (al(f"/lol/league/v4/{lig}leagues/by-queue/RANKED_SOLO_5x5", sunucu) or {}).get("entries", [])]
        random.shuffle(oyuncular)
        bakilan, bulunan = set(), []
        while oyuncular or bulunan:  # ARAM'da önce bulunan maçların oyuncularına bakılır: lig oyuncularının çoğu ARAM oynamaz
            puuid = bulunan.pop(random.randrange(len(bulunan))) if bulunan else oyuncular.pop()
            if puuid in bakilan:
                continue
            bakilan.add(puuid)
            for no in al(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?queue={kuyruk}&startTime={int(time.time()) - 14 * 86400}&count=20", kita) or []:
                if time.time() > bitis:
                    return
                if no in var:
                    continue
                var.add(no)
                tam = al(f"/lol/match/v5/matches/{no}", kita)
                m = tam and ayikla(tam, kuyruk)
                if m:
                    if kuyruk == ARAM_KUYRUK:
                        bulunan += random.sample([p["puuid"] for p in tam["info"]["participants"]], 2)
                    if random.random() < CIZELGE_PAYI and (c := al(f"/lol/match/v5/matches/{no}/timeline", kita)):
                        m |= cizelge_ozeti(c, m["k"])
                        if kuyruk == ARAM_KUYRUK:
                            m["e"] = aram.kodlar(lolkoc.api_mac(tam, c))
                    with KIRILIM, ham.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(m, separators=(",", ":")) + "\n")

    with ThreadPoolExecutor() as havuz:
        list(havuz.map(lambda y: bolge(*y), [*((*y, 420, HAM) for y in YERLER), (*ARAM_YERI, ARAM_KUYRUK, ARAM_HAM)]))  # anahtar reddedilirse hata burada yükselir


def esya_turleri(esyalar):
    """item.json -> {eşya: (asıl eşya, "esya" ya da "bot")}. Yalnız tamamlanmış eşyalar ve çizmeler; Ornn ve üst seviye çizmeler aslına bağlanır."""
    tur = {}
    for k, d in esyalar.items():
        asil = DONUSEN.get(int(k), int(k))
        bot = any("Boots" in esyalar.get(x, d)["tags"] for x in (k, *(d.get("from") or [])))  # üst seviye çizmelerin bazısında etiket yok
        while (kaynak := esyalar.get(str(asil), d).get("from")) and len(kaynak) == 1 and esyalar.get(kaynak[0], {}).get("depth", 1) >= (2 if bot else 3):
            asil = int(kaynak[0])
        if bot and d.get("depth", 1) >= 2 or not bot and d["gold"]["total"] >= 2200:
            tur[int(k)] = (asil, "bot" if bot else "esya")
    return tur


def yetenek_onceligi(sira):
    """İlk 11 seviyede Q, W, E'den hangisi önce dolduruluyor: "QEW" gibi"""
    return "".join(sorted("QWE", key=lambda t: (-sira[:11].count(t), sira[:11].rfind(t))))


def oynanis(kayitlar, turler):
    """Bir şampiyonun zaman çizelgelerinden en sık yetenek sırası, ilk alışveriş, eşya yolu ve hasar dağılımı.
    Eşya yolunun her adımı, önceki adımları aynı sırayla yapanlar içinde sayılır: [eşya, kaçı, kaç maçın içinde]"""
    yetenek = [k[0] for k in kayitlar if len(k[0]) >= 11]
    if len(yetenek) < EN_AZ_CIZELGE:
        return None
    oncelik, kac = Counter(map(yetenek_onceligi, yetenek)).most_common(1)[0]
    ornek = Counter(y[:11] for y in yetenek if yetenek_onceligi(y) == oncelik).most_common(1)[0][0]
    ilk, ilk_kac = Counter(tuple(e for e in k[1] if e not in TOTEM) for k in kayitlar).most_common(1)[0]
    yollar = [list(dict.fromkeys(turler[e][0] for e in k[2] if turler.get(e, "  ")[1] == "esya")) for k in kayitlar]
    ilkler = [y[0] for y in yollar if y]
    secenek = []  # ilk eşyası farklı en sık üç yol
    for e, kac_mac in Counter(ilkler).most_common(3):
        if len(ilkler) < EN_AZ_ADIM or secenek and (kac_mac < EN_AZ_ADIM or kac_mac < .1 * len(ilkler)):
            break
        yol = [[e, kac_mac, len(ilkler)]]
        while len(yol) < 3:
            devam = [y[len(yol)] for y in yollar if y[:len(yol)] == [x[0] for x in yol] and len(y) > len(yol)]
            if len(devam) < EN_AZ_ADIM:
                break
            yol.append([*Counter(devam).most_common(1)[0], len(devam)])
        secenek.append(yol)
    hasar = [sum(k[3][i] for k in kayitlar) for i in range(3)]
    return {"n": len(kayitlar), "yetenek": [oncelik, kac, len(yetenek), ornek], "ilk": [list(ilk), ilk_kac], "yol": secenek[0] if secenek else [], "yollar": secenek, "hasar": [round(h / (sum(hasar) or 1), 3) for h in hasar]}


def ozetle(maclar, no, turler=None, adlar=tuple(lolkoc.ROL)):
    """no: {şampiyon numarası: anahtar}, turler: esya_turleri(), adlar: roller. Rol ve şampiyon başına kazanma, rün sayfaları,
    koridor eşleşmeleri ve [maç, en sık eşyalar, çizmeler, büyüler]. Eşyanın kazanma oranı yazılmaz: önde olan daha çok eşya bitirir."""
    donanim, cizelge = defaultdict(lambda: [0, Counter(), Counter(), Counter()]), defaultdict(list)
    sampiyon, sayfa, esles = defaultdict(lambda: [0, 0]), {}, defaultdict(lambda: [0, 0])
    for m in maclar:
        for k, z in zip(m["k"], m.get("z", ())):
            cizelge[k[1], no.get(str(k[0]))].append(z)
        rolde = defaultdict(list)
        for k in m["k"]:
            rolde[k[1]].append(k)
        for rol, ikisi in rolde.items():
            for (ad, _, g, ana, yan, parca, *ek), rakip in zip(ikisi, ikisi[::-1]):
                ad, rakip = no.get(str(ad)), no.get(str(rakip[0]))
                if not ad or not rakip:
                    continue
                grup = sayfa.setdefault((rol, ad), {}).setdefault((ana[1], yan[0]), [0, 0, Counter(), Counter(), Counter()])
                for sayac in (sampiyon[rol, ad], grup, *([esles[rol, ad, rakip]] if ad != rakip else [])):
                    sayac[0] += 1
                    sayac[1] += g
                for sayac, deger in zip(grup[2:], (ana, yan, parca)):
                    sayac[tuple(deger)] += 1
                if ek:
                    d = donanim[rol, ad]
                    d[0] += 1
                    for asil, tur in {turler[e] for e in ek[0] if e in (turler or {})}:
                        d[1 if tur == "esya" else 2][asil] += 1
                    d[3][tuple(ek[1])] += 1
    roller = {r: {} for r in adlar}
    for (rol, ad), (n, g) in sampiyon.items():
        if n < EN_AZ_SAYFA:
            continue
        # Aynı temel rün + yan ağaç tek sayfa sayılır; içindeki seçimler o grupta en sık görülenlerdir
        gruplar = sorted((x for x in sayfa[rol, ad].values() if x[0] >= EN_AZ_SAYFA), key=lambda x: -x[0])[:5]
        roller[rol][ad] = {"n": n, "g": g, "sayfa": [[x[0], x[1], *(list(c.most_common(1)[0][0]) for c in x[2:])] for x in gruplar],
                           "rakip": {}}
        d = donanim[rol, ad]
        if d[0] >= EN_AZ_DONANIM:
            roller[rol][ad]["donanim"] = [d[0], *([[k, x] for k, x in c.most_common(adet)] for c, adet in zip(d[1:], (8, 3, 2)))]
        if o := oynanis(cizelge[rol, ad], turler or {}):
            roller[rol][ad]["oynanis"] = o
    for (rol, ad, rakip), (n, g) in esles.items():
        if n >= EN_AZ_ESLESME and ad in roller[rol]:
            roller[rol][ad]["rakip"][rakip] = [n, g]
    return roller


def aram_hatalari(maclar, no, sampiyon):
    """{hata: [yapan oyuncu, galibiyeti, yapmayan oyuncu, galibiyeti]}. e: çizelgeli maçlarda aram.kodlar(); düşük hasar burada, ortalamalar belli olunca bulunur"""
    import aram
    sonuc = {k: [0, 0, 0, 0] for k in aram.COZUM}

    def say(kod, var, g):
        s = sonuc[kod]
        s[0 if var else 2] += 1
        s[1 if var else 3] += g

    orta = {k: v["dk"][0] for k, v in sampiyon.items() if v["n"] >= aram.EN_AZ_ORAN}
    for m in maclar:
        for k, kodlar in zip(m["k"], m.get("e", ())):
            for kod in sonuc.keys() - {"hasar"}:
                say(kod, kod in kodlar, k[2])
        bek = [orta.get(no.get(str(k[0]))) for k in m["k"]]
        if all(bek):
            toplam = sum(h for h, _ in m["h"])
            for k, (hasar, _), b in zip(m["k"], m["h"], bek):
                say("hasar", hasar < aram.AZ_HASAR * toplam * b / sum(bek), k[2])
    return {k: v for k, v in sonuc.items() if v[0]}


def aram_ozetle(maclar, no, turler):
    """{şampiyon: {"n", "g", "sayfa", "donanim", "oynanis", "dk": [dakikada hasar, maç başına ölüm]}}"""
    sonuc, h = ozetle(maclar, no, turler, ("",))[""], defaultdict(lambda: [0, 0, 0, 0])
    for m in maclar:
        for k, (hasar, olum) in zip(m["k"], m["h"]):
            for i, x in enumerate((1, m["sure"] + .5, hasar, olum)):  # süre tam dakikaya indirilmiştir
                h[no.get(str(k[0]))][i] += x
    for ad, v in sonuc.items():
        v.pop("rakip")  # ARAM'da koridor eşleşmesi yoktur
        n, sure, hasar, olum = h[ad]
        v["dk"] = [round(hasar / sure), round(olum / n, 1)]
    return sonuc


def oran_hata(L):
    """[[dakika, fark]] -> dakika başına fark ve standart hatası; birim maçtır"""
    dakika = sum(d for d, _ in L)
    oran = sum(f for _, f in L) / dakika
    return oran, sum((f - oran * d) ** 2 for d, f in L) ** .5 / dakika


def seviye_gucu(maclar, no):
    """{rol: {şampiyon: her seviye dilimi için [maç, dakikada rol rakibinden fazla altın, %95 payı] ya da None}}.
    Değerler rolün o dilimdeki ortalamasına göredir: geride kalan daha geç seviye atladığı için ortalama sıfır değildir."""
    kayit = defaultdict(list)
    for m in maclar:
        for k, s in zip(m["k"], m.get("s", ())):
            for i, d in enumerate(s):
                if d[0] >= 2:
                    kayit[k[1], no.get(str(k[0])), i].append(d)
    rolde = defaultdict(list)
    for (rol, _, i), L in kayit.items():
        rolde[rol, i] += L
    orta = {k: oran_hata(L)[0] for k, L in rolde.items()}
    sonuc = {}
    for (rol, ad, i), L in kayit.items():
        if ad and len(L) >= EN_AZ_SEVIYE:
            oran, hata = oran_hata(L)
            sonuc.setdefault(rol, {}).setdefault(ad, [None] * 4)[i] = [len(L), round(oran - orta[rol, i], 1), round(1.96 * hata, 1)]
    return sonuc


def sans_katsayilari(maclar):
    """Dakika başına, takımın 1000 altın farkının kazanma şansına etkisi (sıfırdan geçen lojistik eğri).
    Komşu dakikalar birlikte ölçülür; yeterli maç yoksa None."""
    maclar = [(m["f"], m["k"][0][2]) for m in maclar if m.get("f")]
    sonuc = []
    for dk in range(36):
        L = [(f[i] / 1000, g) for f, g in maclar for i in range(max(1, dk - 2), dk + 3) if i < len(f) - 1]  # son kare maçın bitişidir
        if len(L) < EN_AZ_SANS:
            break
        b = .3
        for _ in range(25):  # Newton
            p = [1 / (1 + math.exp(-b * x)) for x, _ in L]
            b += sum(x * (g - q) for (x, g), q in zip(L, p)) / (sum(x * x * q * (1 - q) for (x, _), q in zip(L, p)) or 1)
        sonuc.append(round(b, 3))
    return sonuc if len(sonuc) >= 25 else None


def yasaklar(maclar, no):
    """Kaç maçta yasak kaydı var, hangi şampiyon kaçında yasaklanmış"""
    kayit = [m["yasak"] for m in maclar if "yasak" in m]
    return {"yasakMac": len(kayit), "yasak": dict(Counter(no[str(k)] for y in kayit for k in y if str(k) in no).most_common())}


def hasarlar(maclar, no):
    """Çizelgesi olan maçlardan, şampiyonun rakip şampiyonlara maç başına ortalama hasarı: [maç, fiziksel, büyü, gerçek]"""
    toplam = defaultdict(lambda: [0, 0, 0, 0])
    for m in maclar:
        for k, z in zip(m["k"], m.get("z", ())):
            t = toplam[no.get(str(k[0]))]
            for i, x in enumerate((1, *z[3])):
                t[i] += x
    return {ad: [n, *(round(x / n) for x in h)] for ad, (n, *h) in toplam.items() if ad and n >= EN_AZ_CIZELGE}


def buyu_payi(sampiyonlar, hasar):
    """Takımın fiziksel ve büyü hasarı içinde büyünün beklenen payı; dörtten az şampiyon biliniyorsa None"""
    H = [hasar[k] for k in sampiyonlar if k in hasar]
    fiziksel, buyu = (sum(h[i] for h in H) for i in (1, 2))
    return buyu / (fiziksel + buyu) if len(H) >= 4 and fiziksel + buyu else None


def tercihler(maclar, no, turler, hasar):
    """Rakibin hasar türüne göre değişen eşyalar. Maçlar rakibin büyü payına göre üçe bölünür, iki uç kıyaslanır.
    esik: [fiziksel ağırlıklı üst sınırı, büyü ağırlıklı alt sınırı]
    roller: {rol: {şampiyon: [fiziksel ağırlıklı maç, büyü ağırlıklı maç, [[eşya, kaçında, kaçında]]]}}, en belirgin fark önde.
    Yalnız şansla açıklanamayacak farklar (3 standart hata) girer: 16.24'te yarı-yarıya sınamada 129 farkın 127'si aynı yönde çıktı."""
    kayit, paylar = defaultdict(list), []
    for m in maclar:
        if len(m["k"][0]) < 8:  # eşyası olmayan eski kayıt
            continue
        ad = [no.get(str(k[0])) for k in m["k"]]
        for i, rakip in ((0, ad[5:]), (5, ad[:5])):
            if (pay := buyu_payi(rakip, hasar)) is not None:
                paylar.append(pay)
                for a, k in zip(ad[i:i + 5], m["k"][i:i + 5]):
                    kayit[k[1], a].append((pay, {turler[e][0] for e in k[6] if e in turler}))
    if not paylar:
        return None
    paylar.sort()
    alt, ust = (round(paylar[len(paylar) * i // 3], 3) for i in (1, 2))
    roller = {r: {} for r in lolkoc.ROL}
    for (rol, ad), L in kayit.items():
        taraf = [[e for p, e in L if p <= alt], [e for p, e in L if p >= ust]]
        n = [*map(len, taraf)]
        if not ad or min(n) < EN_AZ_TARAF:
            continue
        say, bulunan = [Counter(e for esyalar in t for e in esyalar) for t in taraf], []
        for e in sorted(say[0] | say[1]):
            f, b = say[0][e], say[1][e]
            p = (f + b) / sum(n)
            z = abs(f / n[0] - b / n[1]) / ((p * (1 - p) * (1 / n[0] + 1 / n[1])) ** .5 or 1)
            if z >= 3 and max(f / n[0], b / n[1]) >= .1:
                bulunan.append((-z, [e, f, b]))
        if bulunan:
            roller[rol][ad] = [*n, [x for _, x in sorted(bulunan)[:6]]]
    return {"esik": [alt, ust], "roller": roller}


def ikililer(maclar, no):
    """Aynı takımda birlikte oynayan şampiyonlar: [[rol, şampiyon, rol, şampiyon, maç, galibiyet]]"""
    sayac = defaultdict(lambda: [0, 0])
    sira = [*lolkoc.ROL]
    for m in maclar:
        for takim in (m["k"][:5], m["k"][5:]):  # Riot takımları sırayla yazar
            kisiler = sorted((sira.index(k[1]), k[1], no.get(str(k[0]), ""), k[2]) for k in takim)
            for (_, r1, a1, g), (_, r2, a2, _) in itertools.combinations(kisiler, 2):
                s = sayac[r1, a1, r2, a2]
                s[0] += 1
                s[1] += g
    return [[*k, n, g] for k, (n, g) in sayac.items() if n >= EN_AZ_IKILI and k[1] and k[3]]


def yama_sec(maclar, en_az=None):
    """(özetlenecek yama, saklanacak yamalar): yeterli maçı olan en yeni yama, hiçbirinde yoksa en çok maçı olan"""
    say = Counter(m["yama"] for m in maclar)
    sirali = sorted(say, key=lambda y: [*map(int, y.split("."))], reverse=True)
    secili = next((y for y in sirali if say[y] >= (en_az or EN_AZ_YAMA)), max(sirali, key=say.get))
    return secili, sirali[:sirali.index(secili) + 1]


def ham_oku(ham, en_az):
    """(özetlenecek yama, onun maçları); biten yamaların maçlarını dosyadan siler"""
    maclar = [json.loads(x) for x in ham.read_text(encoding="utf-8").splitlines()] if ham.exists() else []
    if not maclar:
        return "", []
    yama, sakla = yama_sec(maclar, en_az)
    print(ham.name, dict(Counter(m["yama"] for m in maclar)), "seçilen yama:", yama)
    if len(sakla) < len({m["yama"] for m in maclar}):
        gecici = ham.with_suffix(".tmp")
        gecici.write_text("".join(json.dumps(m, separators=(",", ":")) + "\n" for m in maclar if m["yama"] in sakla), encoding="utf-8")
        gecici.replace(ham)
    return yama, [m for m in maclar if m["yama"] == yama]


def ozet():
    import oneri
    (yama, secili), (aram_yama, aramlar) = ham_oku(HAM, EN_AZ_YAMA), ham_oku(ARAM_HAM, EN_AZ_ARAM)
    eski = yukle()
    sira = lambda y, mac: ([*map(int, y.split("."))] if y else [], mac)
    yeni = lambda y, L, v: sira(y, len(L)) > sira(v.get("yama", ""), v.get("mac", 0))
    aram, vadi_yeni = eski.get("aram"), yeni(yama, secili, eski)
    aram_yeni = yeni(aram_yama, aramlar, aram or {})
    if not vadi_yeni and not aram_yeni:
        return print(f"Eldeki özet daha zengin ({eski['yama']}, {eski['mac']} maç), değiştirilmedi")
    oyun = oneri.oyun_verisi(yenile=True)
    turler = esya_turleri(oneri._al(f"/cdn/{oyun['yama']}/data/tr_TR/item.json")["data"])
    if aram_yeni:
        aram = {"yama": aram_yama, "mac": len(aramlar), "sampiyon": (s := aram_ozetle(aramlar, oyun["no"], turler)), "hata": aram_hatalari(aramlar, oyun["no"], s)}
    if not vadi_yeni:
        OZET.write_text(json.dumps({**eski, "tarih": time.strftime("%Y-%m-%d"), "aram": aram}, separators=(",", ":")), encoding="utf-8")
        return print("Yalnız ARAM özeti yenilendi:", aram_yama, len(aramlar), "maç")
    hasar = hasarlar(secili, oyun["no"])
    veri = {"yama": yama, "mac": len(secili), "tarih": time.strftime("%Y-%m-%d"), "roller": ozetle(secili, oyun["no"], turler), **yasaklar(secili, oyun["no"]), "sans": sans_katsayilari(secili) or eski.get("sans"), "ikili": ikililer(secili, oyun["no"]), "hasar": hasar, "tercih": tercihler(secili, oyun["no"], turler, hasar), "seviye": seviye_gucu(secili, oyun["no"]), **({"aram": aram} if aram else {})}
    OZET.write_text(json.dumps(veri, separators=(",", ":")), encoding="utf-8")
    print("Özet yazıldı:", yama, len(secili), "maç,", OZET.stat().st_size, "bayt")


if __name__ == "__main__":
    if sys.argv[1] == "topla":
        topla(float(sys.argv[2]))
    ozet()
