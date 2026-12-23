"""Güncel yamanın rün ve eşleşme istatistikleri, üst liglerin Tek/Çift maçlarından.

  py meta.py topla 60    60 dakika maç toplar (meta_ham.jsonl), sonra özeti yazar
  py meta.py ozet        yalnızca özeti (meta.json) yeniden yazar

Riot'un istek sınırı bölge başınadır: Kore ve Kuzey Amerika'dan toplandığı için programın kullandığı
Avrupa sınırına dokunmaz. Oyuncu kimliği saklanmaz. Program özeti kurulumla alır, sonra depodaki yenisini indirir.
"""
import json
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict

import lolkoc

HAM, OZET = lolkoc.KOK / "meta_ham.jsonl", lolkoc.KOK / "meta.json"
YERLER = (("kr", "asia"), ("na1", "americas"))
ARALIK = 1.25  # saniye; sınır 120 saniyede 100 istek
ADRES = "https://raw.githubusercontent.com/TheMimet/LoL-Kocu/main/meta.json"
EN_AZ_SAYFA, EN_AZ_ESLESME = 10, 20
KIRILIM = threading.Lock()


YENILIK = lambda v: (v["tarih"], v["mac"])  # aynı gün daha çok maçla yeniden özetlenebilir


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


def ayikla(mac):
    """Maçtan yalnızca gerekenler: [şampiyon, rol, kazandı, [ana ağaç, 4 rün], [yan ağaç, 2 rün], [3 parça]] x10; geçersizse None"""
    b = mac["info"]
    if b.get("queueId") != 420 or b["gameDuration"] < 600:
        return None
    kisiler = []
    for p in b["participants"]:
        ana, yan = p["perks"]["styles"]
        s = p["perks"]["statPerks"]
        kisiler.append([p["championId"], p["teamPosition"], int(p["win"]), [ana["style"], *(x["perk"] for x in ana["selections"])],
                        [yan["style"], *sorted(x["perk"] for x in yan["selections"])], [s["offense"], s["flex"], s["defense"]]])
    if sorted(k[1] for k in kisiler) != sorted([*lolkoc.ROL] * 2):
        return None
    return {"id": mac["metadata"]["matchId"], "yama": ".".join(b["gameVersion"].split(".")[:2]), "k": kisiler}


def topla(dakika):
    anahtar = lolkoc.ayarlar()["RIOT_API_KEY"]
    var = {json.loads(x)["id"] for x in HAM.open(encoding="utf-8")} if HAM.exists() else set()
    bitis = time.time() + dakika * 60

    def bolge(sunucu, kita):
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
        for puuid in oyuncular:
            for no in al(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?queue=420&startTime={int(time.time()) - 14 * 86400}&count=20", kita) or []:
                if time.time() > bitis:
                    return
                if no in var:
                    continue
                var.add(no)
                m = al(f"/lol/match/v5/matches/{no}", kita)
                m = m and ayikla(m)
                if m:
                    with KIRILIM, HAM.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(m, separators=(",", ":")) + "\n")

    isler = [threading.Thread(target=bolge, args=y) for y in YERLER]
    [i.start() for i in isler]
    [i.join() for i in isler]


def ozetle(maclar, no):
    """no: {şampiyon numarası: anahtar}. Rol ve şampiyon başına kazanma, rün sayfaları ve koridor eşleşmeleri."""
    sampiyon, sayfa, esles = defaultdict(lambda: [0, 0]), {}, defaultdict(lambda: [0, 0])
    for m in maclar:
        rolde = defaultdict(list)
        for k in m["k"]:
            rolde[k[1]].append(k)
        for rol, ikisi in rolde.items():
            for (ad, _, g, ana, yan, parca), rakip in zip(ikisi, ikisi[::-1]):
                ad, rakip = no.get(str(ad)), no.get(str(rakip[0]))
                if not ad or not rakip:
                    continue
                grup = sayfa.setdefault((rol, ad), {}).setdefault((ana[1], yan[0]), [0, 0, Counter(), Counter(), Counter()])
                for sayac in (sampiyon[rol, ad], grup, *([esles[rol, ad, rakip]] if ad != rakip else [])):
                    sayac[0] += 1
                    sayac[1] += g
                for sayac, deger in zip(grup[2:], (ana, yan, parca)):
                    sayac[tuple(deger)] += 1
    roller = {r: {} for r in lolkoc.ROL}
    for (rol, ad), (n, g) in sampiyon.items():
        if n < EN_AZ_SAYFA:
            continue
        # Aynı temel rün + yan ağaç tek sayfa sayılır; içindeki seçimler o grupta en sık görülenlerdir
        gruplar = sorted((x for x in sayfa[rol, ad].values() if x[0] >= EN_AZ_SAYFA), key=lambda x: -x[0])[:5]
        roller[rol][ad] = {"n": n, "g": g, "sayfa": [[x[0], x[1], *(list(c.most_common(1)[0][0]) for c in x[2:])] for x in gruplar],
                           "rakip": {}}
    for (rol, ad, rakip), (n, g) in esles.items():
        if n >= EN_AZ_ESLESME and ad in roller[rol]:
            roller[rol][ad]["rakip"][rakip] = [n, g]
    return roller


def ozet():
    import oneri
    maclar = [json.loads(x) for x in HAM.open(encoding="utf-8")]
    yama = max((m["yama"] for m in maclar), key=lambda y: [*map(int, y.split("."))])
    secili = [m for m in maclar if m["yama"] == yama]
    veri = {"yama": yama, "mac": len(secili), "tarih": time.strftime("%Y-%m-%d"), "roller": ozetle(secili, oneri.oyun_verisi()["no"])}
    OZET.write_text(json.dumps(veri, separators=(",", ":")), encoding="utf-8")
    print(yama, len(secili), "maç; bütün yamalar:", Counter(m["yama"] for m in maclar), OZET.stat().st_size, "bayt")


if __name__ == "__main__":
    if sys.argv[1] == "topla":
        topla(float(sys.argv[2]))
    ozet()
