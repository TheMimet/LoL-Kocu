"""Maça özgü değerlendirme: her cümle o maçın hasar, altın, konum ve olay kaydından kurulur.

Riot konumu, altını ve deneyimi dakikada bir yazar; ıskalanan yetenek ve görüş alanı kayıtta yoktur.
"""
from collections import Counter

import lolkoc

DEGER = {"Baron": 1500, "ejder": 800, "Alamet": 500, "kule": 600, "inhibitör": 800}  # yalnız sıralama için yaklaşık altın karşılığı
UZAK = 3500  # bundan uzaktaki takım arkadaşı dövüşe yetişemez
bin_ = lambda x: f"{x:,.0f}".replace(",", ".")
virgul = lambda x, n=1: f"{x:.{n}f}".replace(".", ",")
seviye = lolkoc.seviye
uzaklik = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5


def olum_verisi(mac, ben, olum, isim=str, esya=None):
    """Her ölüm için o ana ait ölçümler. esya: {eşya numarası: (ad, fiyat)}"""
    pid, esya = ben["pid"], esya or {}
    kisi = {p["pid"]: p for p in mac["oyuncular"]}
    dusman = {i for i, p in kisi.items() if p["takim"] != ben["takim"]}
    kareler, yerler = mac["kareler"], mac.get("yerler") or []
    alis = mac.get("alisveris", {}).get(str(pid), [])
    benim = [e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL" and e["victimId"] == pid]
    sonuc, onceki = [], {}
    for e, o in zip(benim, olum):
        t, dk = e["timestamp"], e["timestamp"] / 60000
        kare, yakin_kare = min(int(dk), len(kareler) - 1), min(round(dk), len(yerler) - 1)
        x = {"ms": t, "zaman": o["zaman"], "tur": o["tur"], "bolge": o["bolge"], "derin": o["derin"], "dusman": o["dusman"], "acilis": o["acilis"], "eksik": [isim(kisi[i]["sampiyon"]) for i in o["eksik"]], "katil": None, "tekrar": [],
             "verilen": e.get("bounty", 0) + e.get("shutdownBounty", 0), "odul": e.get("shutdownBounty", 0), "altin": 0, "alinan": None, "dost": None}
        k = e["killerId"]
        if k in dusman:
            ben_k, o_k = kareler[kare][str(pid)], kareler[kare][str(k)]
            x.update(katil=isim(kisi[k]["sampiyon"]), altinFark=ben_k[0] - o_k[0], seviye=(seviye(ben_k[1]), seviye(o_k[1])), tekrar=list(onceki.get(k, [])))
            onceki.setdefault(k, []).append((o["zaman"], x["altinFark"]))
        aldi, kaynak = lolkoc._hasar(e.get("victimDamageReceived", []), dusman)
        if aldi:
            (ad, yetenek), v = max(kaynak.items(), key=lambda y: y[1])
            x["yakan"] = (isim(ad), yetenek, v / aldi, v)
        # Üstündeki altın dakika başında yazılır; o andan ölüme kadar alışveriş olduysa bilinmiyor sayılır
        if kare < len(yerler) and str(pid) in yerler[kare] and not any(kare <= d <= dk for d, _ in alis):
            x["altin"] = yerler[kare][str(pid)][2]
        sonra = [(esya[i][1], esya[i][0], d) for d, i in alis if dk < d <= dk + 1.5 and i in esya and esya[i][1] >= 1000]
        x["alinan"] = max(sonra)[1:] if sonra else None
        if yakin_kare >= 0:
            yer = (e["position"]["x"], e["position"]["y"])
            dostlar = [(uzaklik(yerler[yakin_kare][str(i)], yer), isim(p["sampiyon"]), lolkoc.bolge(*lolkoc.cevir(*yerler[yakin_kare][str(i)][:2], ben["takim"])))
                       for i, p in kisi.items() if p["takim"] == ben["takim"] and i != pid and str(i) in yerler[yakin_kare]]
            x["dost"] = min(dostlar, default=None)
        x["giden"] = [g for g in o["giden"] if g[0] in DEGER]
        sonuc.append(x)
    return sonuc


def say_topla(L):
    return ", ".join(f"{n} {ad}" for ad, n in sorted(Counter(L).items(), key=lambda x: -DEGER.get(x[0], 0) * x[1]))


ve = lambda L: " ve ".join(filter(None, [", ".join(L[:-1]), L[-1]]))
yan = lambda f: f"{bin_(abs(f))} altın {'öndeydin' if f > 0 else 'gerideydin'}" if abs(f) >= 200 else "başa baştınız"


def an_onerisi(x):
    """Bu ölümde ağır basan bir iki nedene göre ne yapılabileceği."""
    aday, teke = [], x["tur"] in ("1v1", "gank")
    yakan = x.get("yakan")
    if x["altin"] >= 1000:
        ek = f" Ölünce, {int(x['alinan'][1])}. dakikada aldığın {x['alinan'][0]} dövüşte yanında olabilirdi." if x["alinan"] else ""
        aday.append((x["altin"] / 700, f"Üstünde {bin_(x['altin'])} altın birikmişti: bu dövüşten önce üsse dönmeliydin.{ek}"))
    buyuk = [g for g in x["giden"] if g[0] in ("Baron", "ejder", "Alamet")]
    if buyuk:
        ad, sn = max(buyuk, key=lambda g: DEGER[g[0]])
        aday.append((DEGER[ad] / 350, f"{sn} saniye sonra rakip {ad} aldı: {ad} yaklaşırken bu riske girmek yerine takımınla hedefe hazırlanmalıydın."))
    elif x["giden"]:
        ad, sn = x["giden"][0]
        aday.append((1.1, f"{sn} saniye sonra yakınındaki {ad} düştü: hayatta kalsaydın orayı savunabilirdin."))
    if x["dusman"] >= 2 and x["tur"] in ("yalnız yakalanma", "gank") and x["dost"] and x["dost"][0] > UZAK:
        aday.append((2.2, f"Karşında {x['dusman']} kişi vardı, sana en yakın arkadaşın {x['dost'][1]} ise uzaktaydı ({x['dost'][2]}). O yaklaşana kadar ileri çıkmamalıydın."))
    if x["eksik"]:
        aday.append((1.2 + .4 * len(x["eksik"]), f"Dövüş başladığında {ve(x['eksik'])} ölüydü: eksikken dövüşmek yerine {'o' if len(x['eksik']) == 1 else 'onlar'} dönene kadar geri çekilmeliydin."))
    if x["katil"]:
        a, b = x["seviye"]
        if teke and b - a >= 2:
            aday.append((1.2 * (b - a), f"{x['katil']} senden {b - a} seviye öndeydi ({b}. seviyeye karşı {a}): bu fark kapanana kadar onunla tek kalmamalıydın."))
        elif teke and x["altinFark"] <= -1000:
            aday.append((1.9, f"{x['katil']} senden {bin_(-x['altinFark'])} altın öndeydi: tek başına değil, yardım gelince dövüşmeliydin."))
        if x["tekrar"]:
            once, simdi = x["tekrar"][-1][1], x["altinFark"]
            sonuc = "fark sana karşı büyürken onunla yeniden dövüşmemeliydin" if simdi < once - 200 and simdi < 0 else "menziline ancak o başkasıyla meşgulken girmeliydin"
            aday.append((.9 + .5 * len(x["tekrar"]), f"{x['katil']} seni {len(x['tekrar']) + 1}. kez öldürdü (önceki: {', '.join(z for z, _ in x['tekrar'])}). Geçen sefer {yan(once)}, bu kez {yan(simdi)}: {sonuc}."))
    if x["odul"] >= 150:
        aday.append((1 + x["odul"] / 300, f"Üstünde ödül vardı, ölümün rakibe {bin_(x['verilen'])} altın verdi: seri yaparken daha güvenli oynamalıydın."))
    if yakan and yakan[2] >= .4 and yakan[1] in ("Q", "W", "E", "R"):
        aday.append((1 + yakan[2], f"Aldığın hasarın %{100 * yakan[2]:.0f} kadarı {yakan[0]} {yakan[1]} yeteneğinden geldi: dövüşe o harcandıktan sonra girmeliydin."))
    elif yakan and yakan[2] >= .5 and yakan[1] == "düz vuruş":
        aday.append((1 + yakan[2], f"Aldığın hasarın %{100 * yakan[2]:.0f} kadarı {yakan[0]} düz vuruşlarından: ona yakın kalıp uzun dövüşmemeliydin."))
    dk, sn = map(int, x["zaman"].split(":"))
    return " ".join(m for _, m in sorted(aday, key=lambda y: -y[0])[:2]) \
        or f"Kayıtta öne çıkan tek bir neden yok. Tekrarı {lolkoc.saat(max(0, dk * 60 + sn - 20) * 1000)} anından aç: {x['katil'] or 'hasar'} nereden geldi, kaçış yeteneğin hazır mıydı?"


def _cs_dilimi(mac, ben, rakip):
    """Rakibe karşı en çok CS kaybedilen dakikalar: (başlangıç, bitiş, fark, öncesindeki fark, en çok bulunulan bölge)"""
    fark = [k[str(ben["pid"])][2] - k[str(rakip["pid"])][2] for k in mac["kareler"]]
    en = min(((fark[j] - fark[i], i, j) for i in range(1, len(fark)) for j in range(i + 4, min(len(fark), i + 13))), default=None)
    if not en or en[0] > -20:
        return None
    f, i, j = en
    yer = Counter(lolkoc.bolge(*lolkoc.cevir(*y[str(ben["pid"])][:2], ben["takim"])) for y in (mac.get("yerler") or [])[i:j + 1] if str(ben["pid"]) in y)
    yer.pop("kendi üssün", None)
    return i, j, -f, fark[i], yer.most_common(1)[0][0] if yer else None


def ders(r, gecmis=(), isim=str, esya=None, anlar=()):
    """Maçın özeti, bu maçtan çıkan en fazla üç iş ve oyuncunun kendi ortalamasıyla kıyası.
    r: lolkoc.incele() sonucu, gecmis: oyuncunun diğer incelemeleri, anlar: lolkoc.inceleme() sonucu"""
    mac, ben, rakip = r["mac"], r["ben"], r["rakip"]
    O = olum_verisi(mac, ben, r["olumler"], isim, esya)
    rad = rakip and isim(rakip["sampiyon"])
    ozet, isler = [], []

    # 1. Koridor evresi, 2. maçın döndüğü an, 3. sonuç
    if r.get("fark15"):
        a, _, c = r["fark15"]
        erken = [x for x in O if x["ms"] < 15 * 60000]
        ozet.append(f"15. dakikada {rad} karşısında {yan(a)}" + (f" ({abs(c)} CS {'fazla' if c > 0 else 'eksik'}" if abs(c) >= 5 else " (CS başa baş") + (f", {len(erken)} ölüm)." if erken else ", hiç ölmeden)."))
    kotu = ben["kazandi"] is False
    donum = [d for d in lolkoc.donum(mac, ben["takim"]) if (d["altin"] < 0) == kotu]
    if donum:
        d = max(donum, key=lambda x: abs(x["altin"]))
        sen, olen = d["olum"].count(ben["pid"]), len(d["olum"])
        once = f"{bin_(abs(d['once']))} altın {'öndeyken' if d['once'] > 0 else 'gerideyken'}" if abs(d["once"]) >= 500 else "maç başa başken"
        hedef = say_topla(d["rakip" if kotu else "biz"])
        aralik = f"{d['dk']}–{d['son']}. dakikalarda"
        bas = f"Fark en çok {aralik} açıldı" if d["once"] * d["altin"] > 0 and abs(d["once"]) >= 500 else f"Maç {aralik} döndü"
        ozet.append(f"{bas}: takımın {once} {bin_(abs(d['altin']))} altın {'kaybetti' if kotu else 'kazandı'}" + (f", {'rakip' if kotu else 'takımın'} {hedef} aldı" if hedef else "") + "."
                    + ((f" Bu sırada {olen} ölümün {sen} tanesi sendin." if sen else f" Bu sırada {olen} arkadaşın öldü, sen hayattaydın." if olen else "") if kotu else ""))
    if O:
        ozet.append(f"{len(O)} ölümün rakibe {bin_(sum(x['verilen'] for x in O))} altın getirdi" + (f"; ardından bir dakika içinde {say_topla([g[0] for x in O for g in x['giden']])} gitti." if any(x["giden"] for x in O) else "."))

    zaman = lambda L: ", ".join(x["zaman"] for x in L)
    # Her iş: (ağırlık, başlık, kanıt, yapılacak). Ağırlık yaklaşık altın kaybıdır, ekrana yazılmaz.
    L = [x for x in O if x["giden"]]
    if sum(DEGER[g[0]] for x in L for g in x["giden"]) >= 800:
        giden = [g[0] for x in L for g in x["giden"]]
        son = max(L, key=lambda x: sum(DEGER[g[0]] for g in x["giden"]))
        isler.append((sum(DEGER[g] for g in giden), f"{len(L) if len(L) > 1 else 'Bir'} ölümünün hemen ardından {say_topla(giden)} gitti",
                      f"En pahalısı {son['zaman']}: {son['bolge']} bölgesinde öldün, bir dakika içinde {say_topla([g[0] for g in son['giden']])} kaybedildi.",
                      "Bu anlarda hayatta kalsaydın takımın bir kişi eksik savunmazdı: " + zaman(L) + "."))
    L = [x for x in O if x["altin"] >= 1000]
    if len(L) >= 2 or L and L[0]["altin"] >= 1800:
        alinan = [f"{x['alinan'][0]} ({x['zaman']} ölümünden sonra)" for x in L if x["alinan"]]
        isler.append((.35 * sum(x["altin"] for x in L), f"Toplam {bin_(sum(x['altin'] for x in L))} altını harcamadan öldün",
                      f"{zaman(L)}: üstünde sırasıyla {', '.join(bin_(x['altin']) for x in L)} altın vardı.",
                      "Dövüşten önce üsse dön." + (f" Öldükten sonra alabildiklerin: {', '.join(alinan[:3])}." if alinan else "")))
    L = [x for x in O if x["dusman"] >= 2 and x["tur"] in ("yalnız yakalanma", "gank") and x["dost"] and x["dost"][0] > UZAK]
    if len(L) >= 2:
        yer, n = Counter(x["bolge"] for x in L).most_common(1)[0]
        isler.append((sum(x["verilen"] + 150 for x in L), f"{len(L)} kez takım arkadaşın yetişemeyecek uzaklıktayken yakalandın",
                      f"{zaman(L)}." + (f" {n} tanesi aynı yerde: {yer}." if n >= 2 else f" Yerler: {', '.join(x['bolge'] for x in L)}."),
                      lolkoc.BOLGE_COZUM.get(yer, "Yanında kimse yokken ileri çıkma.")))
    L = [x for x in O if x["eksik"]]
    if L:
        isler.append((300 * len(L), f"{len(L)} kez takımın eksikken dövüşüp öldün" if len(L) > 1 else "Takımın eksikken dövüşüp öldün",
                      "; ".join(f"{x['zaman']}: {ve(x['eksik'])} ölüydü" for x in L) + ".",
                      "Arkadaşın ölünce geri çekil; o dönene kadar yalnız kendi tarafındaki dalgayı al."))
    L = [x for x in O if x["acilis"] and x["acilis"][0] < x["acilis"][1]]
    if L:
        isler.append((400 * len(L), f"{len(L)} dövüşte herkesten önce öldün, takımın dövüşü kaybetti" if len(L) > 1 else "Bir dövüşte herkesten önce öldün, takımın dövüşü kaybetti",
                      "; ".join(f"{x['zaman']}: takımından {x['acilis'][1]}, rakipten {x['acilis'][0]} kişi öldü" if x["acilis"][0] else f"{x['zaman']}: takımından {x['acilis'][1]} kişi öldü, rakipten kimse ölmedi" for x in L) + ".",
                      "Rakibin ana yetenekleri harcanana kadar geride bekle; dövüşü sen başlatacaksan önce takımının arkanda olduğuna bak."))
    L = lolkoc.kacanlar(r["dovus"])
    if L:
        isler.append((500 * len(L), f"Uzakta CS toplarken takımın {len(L)} savaş kaybetti" if len(L) > 1 else "Uzakta CS toplarken takımın bir savaş kaybetti",
                      "; ".join(f"{x['zaman']}: sen {x['yer']} bölgesinde o dakika {x['cs']} CS aldın, takımından {x['olen']}, rakipten {x['alinan']} kişi öldü" if x["alinan"] else
                                f"{x['zaman']}: sen {x['yer']} bölgesinde o dakika {x['cs']} CS aldın, takımından {x['olen']} kişi öldü, rakipten kimse ölmedi" for x in L) + ".",
                      "Takımından uzakta tek dalga ya da kamp al, sonra haritaya bak. Takımın toplanıyorsa ikincisini bırakıp ona yürü."))
    katil = Counter(x["katil"] for x in O if x["katil"])
    if katil and katil.most_common(1)[0][1] >= 3:
        ad, n = katil.most_common(1)[0]
        L = [x for x in O if x["katil"] == ad]
        y = Counter()
        for x in L:
            if x.get("yakan") and x["yakan"][0] == ad:
                y[x["yakan"][1]] += x["yakan"][3]
        teke = [x for x in L if x["tur"] == "1v1"]
        isler.append((sum(x["verilen"] for x in L), f"{ad} seni {n} kez öldürdü", f"{zaman(L)}." + (f" En çok hasarı {y.most_common(1)[0][0]} ile verdi ({bin_(y.most_common(1)[0][1])})." if y else ""),
                      (f"{len(teke)} tanesi bire birdi: ilkinden sonra onunla tek kalmamalıydın." if len(teke) >= 2 else "Çoğu bire bir değildi: dövüşlerde önce onun nerede olduğuna bakıp menzilinin dışında kalmalıydın.")))
    dilim = rakip and ben["rol"] != "UTILITY" and _cs_dilimi(mac, ben, rakip)
    if dilim:
        i, j, f, once, yer = dilim
        olu = [x for x in O if i <= x["ms"] / 60000 <= j]
        durum = f"{abs(once)} CS {'öndeydin' if once > 0 else 'gerideydin'}" if abs(once) >= 5 else "başa baştınız"
        isler.append((20 * f, f"{i}–{j}. dakikalar arasında {rad} senden {f} CS fazla topladı", f"Yaklaşık {bin_(20 * f)} altın. {i}. dakikada {durum}." + (f" En çok bulunduğun yer: {yer}." if yer else "") + (f" Bu arada {len(olu)} kez öldün." if olu else ""),
                      "Fark ölümlerle açıldı: önce ölmemek, sonra en yakın dalga." if len(olu) >= 2 else "Dövüş ya da hedef yokken en yakın boş dalgayı veya kampları toplamalıydın."))
    uzak = [a for a in anlar if "uzaktaydın" in a["baslik"]]
    if uzak:
        isler.append((900 * len(uzak), f"{len(uzak)} hedefte takımının yanında değildin", "; ".join(f"{a['zaman']}: {a['kanit'][0][0].lower() + a['kanit'][0][1:]}" for a in uzak) + ".",
                      "Hedef çıkmadan bir dakika önce dalganı itip o tarafa yürümeye başla."))
    bosa = [a for a in anlar if a["baslik"] == "Kazandığınız dövüş boşa gitti"]
    if bosa:
        isler.append((600 * len(bosa), f"Kazandığınız {len(bosa)} dövüş hedefe dönmedi" if len(bosa) > 1 else "Kazandığınız bir dövüş hedefe dönmedi", "; ".join(f"{a['zaman']}: {a['kanit'][0][0].lower() + a['kanit'][0][1:]}" for a in bosa) + ".",
                      bosa[0]["oneri"]))
    if rakip and rakip["gorus"] >= 15 and ben["gorus"] < .6 * rakip["gorus"]:
        isler.append((350, f"Görüş puanın {ben['gorus']}, {rad} {rakip['gorus']}", f"{ben['kontrol']} kontrol totemi aldın, o {rakip['kontrol']} aldı.", "Üsse her dönüşünde bir kontrol totemi al ve sıradaki hedefin yanına koy."))

    # Aynı roldeki diğer maçlarıyla kıyas
    diger = [x for x in gecmis if x["id"] != r["id"] and x["ben"]["rol"] == ben["rol"]][:20]
    kiyas = []
    if len(diger) >= 5:
        for ad, f, yon, esik, yaz in (("Ölüm", lambda x: x["ben"]["d"], -1, 2, lambda v: virgul(v, 0) if v == int(v) else virgul(v)), ("CS/dk", lambda x: x["cs"], 1, .7, virgul),
                                      ("Skor katılımı", lambda x: 100 * x["kp"], 1, 10, lambda v: f"%{v:.0f}"), ("Görüş/dk", lambda x: x["gorus"], 1, .25, lambda v: virgul(v, 2))):
            simdi, ort = f(r), sum(map(f, diger)) / len(diger)
            if abs(simdi - ort) >= esik and not (ben["rol"] == "UTILITY" and ad == "CS/dk"):
                kiyas.append([ad, yaz(simdi), yaz(ort), (simdi > ort) == (yon > 0)])
    neden = {x["zaman"]: an_onerisi(x) for x in O}
    return {"anlar": [{**a, "oneri": neden.get(a["zaman"], a["oneri"]) if a["olum"] else a["oneri"]} for a in anlar], "ozet": ozet, "isler": [{"baslik": b, "kanit": k, "yap": y} for _, b, k, y in sorted(isler, key=lambda x: -x[0])[:3]], "kiyas": kiyas, "kiyasMac": len(diger)}
