"""Hangi ligde hangi hata ne sıklıkla yapılıyor ve maç sonucuyla ne kadar ilişkili?

  py lig.py topla 45 ham.jsonl.gz na1    45 dakika, Demir-Elmas arası Tek/Çift maçları sırayla toplar
  py lig.py ozet ham.jsonl.gz ...        özeti (lig_hatalari.json) yazar

Kuzey Amerika ve Okyanusya'dan toplar: programın kullandığı Avrupa sınırına dokunmaz. Oyuncu adı ve kimliği saklanmaz.
Bir maçtaki on oyuncu da sayılır; maçın ligi, listesinden gelinen oyuncunun ligidir.
"""
import gzip
import json
import random
import sys
import time
import urllib.error
from collections import Counter
from pathlib import Path

import ders
import kayip
import lolkoc

LIGLER = lolkoc.LIG[:7]
OZET = lolkoc.KOD / "lig_hatalari.json"
YERLER = {"na1": "americas", "oc1": "sea"}
EN_AZ = 100  # bir ligde, seçilen rolde en az bu kadar kazanan ve kaybeden oyuncu
ONDE = 1500  # 15. dakikada takım bu kadar altın farkla önde ya da geride sayılır
EN_AZ_DAKIKA = 60  # bir aşamada oyuncunun toplam süresi bundan azsa kıyaslanmaz
OLCU = (("Ölüm", 10), ("CS", 1), ("Öldürme + asist", 10))  # olculer() sırası, kaç dakikada bir
ARALIK = 1.25  # saniye; sınır 120 saniyede 100 istek


DURUM = ("yakin", "uzak", "olu")  # lolkoc.hedef_yerleri

# kod: (ad, ne sayılıyor, yerine ne yapılmalı)
HATA = {
    "erken": ("Koridorda geri düşmek", "15. dakikada rol rakibinden en az 500 altın geride olmak", "Kötü eşleşmede takas yerine dalgayı kulene yakın tut; ilk hedef kazanmak değil, farkı küçük tutmak."),
    "ilk": ("Erken üst üste ölmek", "İlk 10 dakikada en az 2 kez ölmek", "İlk ölümden sonra eşyan gelene kadar yalnızca güvenli dalgayı al; ikinci ölüm farkı katlar."),
    "1v1": ("Bire bir dövüş kaybetmek", "En az 2 ölümün bire bir olması", "Dövüşten önce seviye, eşya ve can farkına bak; üçünden ikisi rakipteyse dövüşme."),
    "yakalanma": ("Tek başına yakalanmak", "En az 2 kez, yanında dövüş yokken birden çok rakibe ölmek", "Haritada görünmeyen rakip sayısı arttığında ileri çıkma; önce takımının yerine bak."),
    "derin": ("Rakip sahada tek ölmek", "En az 2 kez, takım savaşı dışında rakip yarı sahada ölmek", "Dalgayı ittikten sonra kal değil, dön: rakip görünmüyorsa nehrin karşısına tek geçme."),
    "tekrar": ("Aynı rakibe tekrar tekrar ölmek", "Aynı rakibin seni en az 3 kez öldürmesi", "Seni iki kez öldüren rakip artık daha güçlü: onunla yalnız kalma, takımınla karşıla."),
    "harcanmamis": ("Altını harcamadan ölmek", "En az 2 kez, üstünde 1000 ve üstü altınla ölmek", "Bir eşya parçasına altının yettiyse ilk güvenli anda üsse dön."),
    "bedel": ("Hedef öncesi ölmek", "En az 2 ölümün ardından bir dakika içinde yakındaki kulenin, ejderin ya da Baron'un gitmesi", "Ejder ve Baron çıkmadan bir dakika önce riskli dövüşe girme; ölüysen hedef de gider."),
    "eksik": ("Takımı eksikken dövüşmek", "14. dakikadan sonra, takımından rakipten daha çok kişi ölüyken başlayan bir dövüşte, kendi üssü dışında ölmek", "Arkadaşın ölünce geri çekil; o dönene kadar yalnız kendi tarafındaki dalgayı al."),
    "acilis": ("Dövüşte herkesten önce ölmek", "14. dakikadan sonra, en az üç kişinin öldüğü en az 2 dövüşte ilk ölen olmak", "Rakibin ana yetenekleri harcanana kadar menzilin dışında bekle; başlatan sensen önce takımının arkanda olduğuna bak."),
    "kacan": ("CS toplarken savaşı kaçırmak", "14. dakikadan sonra, en az üç kişinin öldüğü ve takımın kaybettiği bir dövüş sürerken uzakta en az 6 CS toplamak", "Takımından uzakta tek dalga ya da kamp al, sonra haritaya bak: takımın toplanıyorsa ikincisini bırak."),
    "gec": ("Geç oyunda tek yakalanmak", "25. dakikadan sonra takım savaşı dışında ölmek", "Geç oyunda tek ölüm maçı bitirebilir: dalgaya giderken de takımının yetişeceği yerde kal."),
    "harita": ("Erken oyunda haritaya katılmamak", "Orman ya da orta koridorda, ilk 15 dakikada rol rakibin dışındakilere en fazla 1 öldürme ya da asist", "Kampını ya da dalganı bitirince en yakın koridora bak: rakip öne çıktıysa git, çıkmadıysa zorlamadan dön."),
    "cs": ("Düşük CS", "Dakikada rol hedefinin altında CS toplamak (üst ve orta 6,5; alt 7)", "Dövüş yokken en yakın dalga ya da kamp; geçen her boş dalga yaklaşık bir can değerindedir."),
    "gorus": ("Az görüş", "Dakikada rol hedefinin altında görüş puanı", "Totem hakkın dolu beklemesin; her üsse dönüşte bir totem koy."),
    "kontrol": ("Kontrol totemi almamak", "Maç boyunca rol hedefinin altında kontrol totemi", "Üsse her dönüşte 75 altını ayır, sıradaki hedefin yanına koy."),
    "kp": ("Dövüşlerden uzak kalmak", "Takımın aldığı canların %45'inden azında yer almak", "Dalganı ittikten sonra haritaya bak ve sıradaki hedefe doğru yürü."),
}


def harita(mac, p):
    """İlk 15 dakikada rol rakibi dışındaki rakiplerin ölümlerine katkı (öldürme + asist)"""
    haric = {q["pid"] for q in mac["oyuncular"] if q["takim"] == p["takim"] or q["rol"] == p["rol"]}
    return sum(e["type"] == "CHAMPION_KILL" and e["timestamp"] < 900000 and e["victimId"] not in haric
               and (e.get("killerId") == p["pid"] or p["pid"] in e.get("assistingParticipantIds", ())) for e in mac["olaylar"])


def hatalar(r):
    """Bir oyuncunun maçtaki hataları. r: çizelgesi olan bir maçın lolkoc.incele() sonucu"""
    O = ders.olum_verisi(r["mac"], r["ben"], r["olumler"])
    tek = [x for x in O if x["tur"] != "takım savaşı"]
    ek = {"ilk": sum(x["ms"] < 600000 for x in O) >= 2, "derin": sum(x["derin"] for x in tek) >= 2, "tekrar": any(len(x["tekrar"]) >= 2 for x in O),
          "harcanmamis": sum(x["altin"] >= 1000 for x in O) >= 2, "gec": any(x["ms"] > 1500000 for x in tek),
          "harita": r["ben"]["rol"] in ("JUNGLE", "MIDDLE") and harita(r["mac"], r["ben"]) <= 1}
    return {k for k in HATA if k in r["hata"] or ek.get(k)}


def olculer(mac, pid):
    """Her aşamada (kayip.ASAMA) oyuncunun [dakika, ölüm, CS, öldürme + asist] toplamı"""
    son, sonuc = len(mac["kareler"]) - 1, []
    for _, bas, bit in kayip.ASAMA:
        a, b = min(bas, son), min(bit, son)
        olan = [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL" and a * 60000 <= e["timestamp"] < b * 60000]
        sonuc.append([b - a, sum(e["victimId"] == pid for e in olan), mac["kareler"][b][str(pid)][2] - mac["kareler"][a][str(pid)][2],
                      sum(pid == e.get("killerId") or pid in e.get("assistingParticipantIds", ()) for e in olan)])
    return sonuc


def durum(mac, p):
    """15. dakikada takımın durumu (0 önde, 1 başa baş, 2 geride) ve 15-25 arası ölüm (0, 1, 2 ve üstü); 20. dakikadan önce biten maçta None"""
    fark = lolkoc.altin_farki(mac, p["takim"])
    if len(fark) < 21:
        return None
    olum = sum(e["type"] == "CHAMPION_KILL" and e["victimId"] == p["pid"] and 900000 <= e["timestamp"] < 1500000 for e in mac["olaylar"])
    return 0 if fark[15] >= ONDE else 2 if fark[15] <= -ONDE else 1, min(olum, 2)


def bos_durum():
    return [[[0, 0] for _ in range(3)] for _ in range(3)]


def durum_say(tablo, mac, p):
    if d := durum(mac, p):
        t = tablo[d[0]][d[1]]
        t[0] += 1
        t[1] += p["kazandi"]


def ekle(toplam, olcu):
    for t, o in zip(toplam, olcu):
        t[:] = [x + y for x, y in zip(t, o)]


def asama_kiyasi(L, roller):
    """Oyuncunun her aşamadaki ölüm, CS ve katkısı, aynı rolleri aynı ağırlıkta oynayan lig ortalaması ve kazananlarla.
    L: çizelgesi olan inceleme sonuçları, roller: bir ligin özeti"""
    benim = {}
    for r in L:
        ekle(benim.setdefault(r["ben"]["rol"], [[0] * 4 for _ in kayip.ASAMA]), olculer(r["mac"], r["ben"]["pid"]))
    sonuc = []
    for i, (ad, bas, son) in enumerate(kayip.ASAMA):
        dakika = sum(t[i][0] for t in benim.values())
        if dakika < EN_AZ_DAKIKA:
            continue
        satir = []
        for j, (olcu, carpan) in enumerate(OLCU, 1):
            beklenen = [sum(t[i][0] * roller[rol]["asama"][k][i][j] / max(roller[rol]["asama"][k][i][0], 1) for rol, t in benim.items()) / dakika * carpan for k in (0, 1)]
            satir.append([olcu, sum(t[i][j] for t in benim.values()) / dakika * carpan, *beklenen])
        sonuc.append({"ad": ad, "bas": bas, "son": son, "olcu": satir})
    return sonuc


def hedef_kiyasi(L):
    """Hedefler alınırken oyuncunun ölü, uzakta ya da orada olma payı için, aynı rolleri aynı ağırlıkta oynayan lig ortalaması ve
    o durumda takımın hedefi alma oranı: {durum: [pay, alma oranı]}. Özet eskiyse None."""
    say, roller = Counter(r["ben"]["rol"] for r in L for _ in lolkoc.hedef_yerleri(r["mac"], r["ben"])), {}
    for d in yukle()["ligler"].values():
        for rol, t in d["roller"].items():
            for k, (n, g) in t.get("hedef", {}).items():
                x = roller.setdefault(rol, {k: [0, 0] for k in DURUM})[k]
                x[:] = [x[0] + n, x[1] + g]
    if not say or any(rol not in roller or not all(n for n, _ in roller[rol].values()) for rol in say):
        return None
    n = sum(say.values())
    pay = {k: sum(a * roller[rol][k][0] / sum(x for x, _ in roller[rol].values()) for rol, a in say.items()) / n for k in DURUM}
    alma = {k: sum(a * roller[rol][k][1] / roller[rol][k][0] for rol, a in say.items()) / n for k in DURUM}
    return {k: [pay[k], alma[k]] for k in DURUM}


def ozetle(maclar):
    """maclar: (lig, maç). {lig: {"mac", "durum": [önde, başa baş, geride][0, 1, 2+ ölüm] = [n, galibiyet], "roller": {rol: {"n", "g", "hata": {kod: [kaç oyuncuda, kaçı kazandı]},
    "asama": [herkesin, kazananların olculer() toplamı], "hedef": {durum: [hedef, kaçını takımı aldı]}}}}}"""
    sonuc = {k: {"mac": 0, "durum": bos_durum(), "roller": {r: {"n": 0, "g": 0, "hata": {h: [0, 0] for h in HATA}, "asama": [[[0] * 4 for _ in kayip.ASAMA] for _ in range(2)], "hedef": {k: [0, 0] for k in DURUM}} for r in lolkoc.ROL}} for k in LIGLER}
    for kume, mac in maclar:
        sonuc[kume]["mac"] += 1
        for p in mac["oyuncular"]:
            t = sonuc[kume]["roller"][p["rol"]]
            t["n"] += 1
            t["g"] += p["kazandi"]
            durum_say(sonuc[kume]["durum"], mac, p)
            o = olculer(mac, p["pid"])
            ekle(t["asama"][0], o)
            if p["kazandi"]:
                ekle(t["asama"][1], o)
            for h in lolkoc.hedef_yerleri(mac, p):
                t["hedef"][h["durum"]][0] += 1
                t["hedef"][h["durum"]][1] += h["aldik"]
            for h in hatalar(lolkoc.incele(mac, p)):
                t["hata"][h][0] += 1
                t["hata"][h][1] += p["kazandi"]
    return sonuc


def yukle():
    return json.loads(OZET.read_text(encoding="utf-8")) if OZET.exists() else {"tarih": "", "ligler": {}}


def sayfa(maclar, rol="", kume=""):
    """Her ligde, kaybedenlerin kazananlardan en sık yaptığı hatalar ve oyuncunun kendi sıklığı.
    maclar: lolkoc.incele() sonuçları (yalnız bu rol), kume: oyuncunun ligi"""
    veri = yukle()
    L = [r for r in maclar if r["olumler"] is not None]
    benim = Counter(h for r in L for h in hatalar(r))
    benim_durum = bos_durum()
    for r in L:
        durum_say(benim_durum, r["mac"], r["ben"])
    oranlar = {}
    for k, d in veri["ligler"].items():
        T = [t for r, t in d["roller"].items() if not rol or r == rol]
        n, g = sum(t["n"] for t in T), sum(t["g"] for t in T)
        if min(g, n - g) >= EN_AZ:
            say = {h: [sum(t["hata"][h][i] for t in T) for i in (0, 1)] for h in HATA}
            oranlar[k] = {"n": n, "mac": d["mac"], "hata": {h: {"hepsi": v / n, "kazanan": w / g, "kaybeden": (v - w) / (n - g), "var": w / v if v else None, "yok": (g - w) / (n - v) if n > v else None} for h, (v, w) in say.items()}}
    ligler = {}
    for k, d in oranlar.items():
        ust = next((u for u in LIGLER[LIGLER.index(k) + 1:] if u in oranlar), None)
        satir = [{"kod": h, "ad": HATA[h][0], "ne": HATA[h][1], "yerine": HATA[h][2], **x, "ust": oranlar[ust]["hata"][h]["hepsi"] if ust else None} for h, x in d["hata"].items()]
        hata = 1.96 / d["n"] ** .5  # iki oran farkının yaklaşık %95 payı; altındaki fark gösterilmez
        ligler[k] = {"n": d["n"], "mac": d["mac"], "ust": ust, "asama": asama_kiyasi(L, veri["ligler"][k]["roller"]), "liste": sorted((s for s in satir if s["kaybeden"] - s["kazanan"] > hata), key=lambda s: s["kazanan"] - s["kaybeden"]),
                     "fark": sorted((s for s in satir if s["ust"] is not None and s["hepsi"] - s["ust"] > hata), key=lambda s: s["ust"] - s["hepsi"])}
    return {"tarih": veri["tarih"], "kume": kume, "benimMac": len(L), "benimDurum": benim_durum, "durum": [[[sum(d["durum"][i][j][k] for d in veri["ligler"].values()) for k in (0, 1)] for j in range(3)] for i in range(3)], "benim": {h: benim[h] for h in HATA}, "hedef": hedef_kiyasi(L), "ligler": ligler}


def ozet(dosyalar):
    def oku():
        var = set()  # aynı maç birden çok dosyada olabilir
        for d in dosyalar:
            with gzip.open(d, "rt", encoding="utf-8") as f:
                for x in f:
                    x = json.loads(x)
                    if x["mac"]["id"] not in var:
                        var.add(x["mac"]["id"])
                        yield x["lig"], x["mac"]
    OZET.write_text(json.dumps({"tarih": time.strftime("%Y-%m-%d"), "ligler": ozetle(oku())}, separators=(",", ":")), encoding="utf-8")
    print("Özet yazıldı:", {k: v["mac"] for k, v in yukle()["ligler"].items()}, OZET.stat().st_size, "bayt")


def topla(dakika, dosya, sunucu):
    anahtar, bitis = lolkoc.ayarlar()["RIOT_API_KEY"], time.time() + dakika * 60

    def al(yol, yer):
        t = time.time()
        try:
            return lolkoc.istek(yol, anahtar, yer)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            return None
        finally:
            time.sleep(max(0, ARALIK - (time.time() - t)))

    kita = YERLER[sunucu]
    var, oyuncular, say = set(), {k: [] for k in LIGLER}, dict.fromkeys(LIGLER, 0)
    while time.time() < bitis:
        for kume in LIGLER:
            if not oyuncular[kume]:
                bolum = random.choice(["I", "II", "III", "IV"])
                L = al(f"/lol/league/v4/entries/RANKED_SOLO_5x5/{kume}/{bolum}?page={random.randint(1, 5)}", sunucu) or []
                oyuncular[kume] = random.sample([e["puuid"] for e in L], min(20, len(L)))
            if not oyuncular[kume]:
                continue
            puuid = oyuncular[kume].pop()
            for no in al(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?queue=420&startTime={int(time.time()) - 21 * 86400}&count=2", kita) or []:
                if no in var:
                    continue
                var.add(no)
                m = al(f"/lol/match/v5/matches/{no}", kita)
                if not m or m["info"]["gameDuration"] < 900 or sorted(p["teamPosition"] for p in m["info"]["participants"]) != sorted([*lolkoc.ROL] * 2):
                    continue
                c = al(f"/lol/match/v5/matches/{no}/timeline", kita)
                if c:
                    mac = lolkoc.api_mac(m, c)
                    for p in mac["oyuncular"]:
                        p.update(ad="", etiket="", puuid="")
                    with gzip.open(dosya, "at", encoding="utf-8") as f:
                        f.write(json.dumps({"lig": kume, "mac": mac}, separators=(",", ":")) + "\n")
                    say[kume] += 1
    print(say)


if __name__ == "__main__":
    if sys.argv[1] == "topla":
        topla(float(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    else:
        ozet(sys.argv[2:])
