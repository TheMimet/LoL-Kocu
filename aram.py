"""ARAM maçlarının incelemesi. Koridor, rol ve ejder olmadığı için Sihirdar Vadisi ölçüleri burada kullanılmaz:
oyuncu, o maçtaki öbür dokuz kişiyle ve şampiyonların ARAM ortalamasıyla kıyaslanır.

Normal ARAM Riot'tan iner. Riot ARAM: Kargaşa (Mayhem) maçlarını yayımlamaz; onlar bu bilgisayardaki istemcinin maç
geçmişinden okunur (yalnız okur). Augmentlerin kazanma oranı Riot kuralı gereği hesaplanmaz ve gösterilmez.
"""
import math
from collections import Counter

import istemci
import lolkoc
import meta
import oneri

KARGASA = 2400
SIRA = {450: "ARAM", KARGASA: "ARAM: Kargaşa"}
EN_AZ_DK = 6  # bundan kısa maç yeniden başlatılmıştır
DOVUS_ARA = 12000  # ms; ARAM'da herkes aynı koridordadır, dövüşleri yer değil zaman ayırır
EN_AZ_ORAN = 100  # şampiyonun ARAM ortalamasını kullanmak için maç
AZ_HASAR = .8  # beklenenin bu kadarının altı düşük hasardır
KULE_SN = 30

# kod: (ad, çözüm)
COZUM = {
    "olum": ("Çok ölüyorsun", "ARAM'da ölmek çoğu zaman kaçınılmazdır, ama her dövüşte öbürlerinden çok ölüyorsan yerin fazla önde. Canın yarının altındaysa önce geri çekil, bir sonraki sağlık paketini bekle."),
    "ilk": ("Dövüşte herkesten önce ölüyorsun", "Rakibin ilk kontrolü ya da kancası harcanana kadar minyonların arkasında kal, sonra gir. Dövüşü başlatmak senin işinse, girmeden önce takımının hemen arkanda olduğuna bak."),
    "eksik": ("Takımın eksikken ölüyorsun", "İki arkadaşın ölüyken dövüşme: kulenin arkasına çekil, dalgayı uzaktan temizle, herkes dönünce ilerle."),
    "kule": ("Ölümün kule kaybettiriyor", "Kulenin önünde ölmek, rakibe serbest yapı demek. Dalga kulene yaklaşırken canını koru; ölmen gerekiyorsa dalga uzaktayken öl."),
    "katilim": ("Dövüşlere az katılıyorsun", "ARAM'da her öldürme aynı koridorda olur. Takımın girdiği anda sen de yeteneklerini kullanabilecek uzaklıkta ol."),
    "hasar": ("Hasarın beklenenin altında", "Ölü geçirdiğin süre hasar vermediğin süredir: önce dövüşlerde daha uzun yaşa. Yeteneklerini tek hedefi beklemeden, dalganın üstünden rakibe sık sık kullan; ilk iki eşyanı hasar veren eşyalardan seç."),
}
EN_AZ_OLCUM = 300  # hatanın etkisini yazmak için, onu yapan oyuncu sayısı
EN_AZ_FARK = .02  # varken ve yokken kazanma oranı bundan az ayrılan "hata" gösterilmez


# --- Toplama ---------------------------------------------------------------

def cevir(oyun, cizelge, no, adlar):
    """İstemcinin maç kaydını Riot API biçimine çevirir. no: şampiyon numarası -> anahtar, adlar: augment numarası -> ad"""
    kim = {k["participantId"]: k["player"] for k in oyun["participantIdentities"]}
    kisiler = []
    for p in oyun["participants"]:
        s, k = p["stats"], kim[p["participantId"]]
        kisiler.append({**s, "participantId": p["participantId"], "teamId": p["teamId"], "teamPosition": "", "championName": no.get(str(p["championId"]), ""),
                        "riotIdGameName": k.get("gameName", ""), "riotIdTagline": k.get("tagLine", ""), "puuid": k.get("puuid", ""), "totalTimeSpentDead": 0,
                        "summoner1Id": p["spell1Id"], "summoner2Id": p["spell2Id"]})
    mac = lolkoc.api_mac({"metadata": {"matchId": f"{oyun['platformId']}_{oyun['gameId']}"},
                          "info": {"queueId": oyun["queueId"], "mapId": oyun["mapId"], "gameStartTimestamp": oyun["gameCreation"], "gameDuration": oyun["gameDuration"],
                                   "participants": kisiler}}, {"info": cizelge})
    alinan = {a for p in mac["oyuncular"] for a in p["augment"]}
    return {**mac, "kaynak": "istemci", "augmentAd": {str(a): adlar[a] for a in alinan if a in adlar}}


def topla():
    """Riot'un yayımlamadığı Kargaşa maçlarını istemciden kaydeder: kaç yeni maç. İstemci kapalıysa ya da başkasının hesabı açıksa 0"""
    if istemci.hesap().lower() not in [k.lower() for k in lolkoc.hesaplar()]:
        return 0
    yeni, adlar, no = 0, None, oneri.oyun_verisi()["no"]
    for g in istemci.mac_gecmisi():
        if g["queueId"] != KARGASA or (lolkoc.VERI / f"{g['platformId']}_{g['gameId']}.json").exists():
            continue
        try:
            oyun, cizelge = istemci.mac_kaydi(g["gameId"])
        except lolkoc.Hata:  # istemci çok eski maçların ayrıntısını tutmaz
            continue
        if adlar is None:
            adlar = istemci.augmentler()
        lolkoc.kaydet(cevir(oyun, cizelge, no, adlar))
        yeni += 1
    return yeni


# --- Tek maç ---------------------------------------------------------------

def dovusler(mac):
    """En az üç kişinin öldüğü dövüşler: [[ölüm olayları]]"""
    grup = []
    for e in sorted((e for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL"), key=lambda e: e["timestamp"]):
        if grup and e["timestamp"] - grup[-1][-1]["timestamp"] <= DOVUS_ARA:
            grup[-1].append(e)
        else:
            grup.append([e])
    return [g for g in grup if len(g) >= 3]


CANLANMA_KATI = .77  # ARAM'da canlanma Vadi'den kısa: 110 oyuncu-maçta (450) gerçek ölü süresi / seviyeden hesaplanan


def olu_araliklari(mac):
    """{oyuncu: [(öldüğü an, döndüğü an)]} ms. Süre seviyeden tahmindir; toplam ölü süresi biliniyorsa (Riot kaydı) ona ölçeklenir"""
    sonuc = {}
    for p in mac["oyuncular"]:
        L = []
        for t in (e["timestamp"] for e in mac["olaylar"] if e["type"] == "CHAMPION_KILL" and e["victimId"] == p["pid"]):
            sv = lolkoc.seviye(mac["kareler"][min(int(t // 60000), len(mac["kareler"]) - 1)][str(p["pid"])][1])
            L.append((t, 1000 * lolkoc.CANLANMA[max(1, min(sv, 18)) - 1]))
        olcek = 1000 * p["olu_sn"] / sum(s for _, s in L) if L and p["olu_sn"] else CANLANMA_KATI
        sonuc[p["pid"]] = [(t, t + s * olcek) for t, s in L]
    return sonuc


def olumler(mac, ben, dovus=None, olu=None):
    """Oyuncunun her ölümü. ilk: dövüşte herkesten önce; eksik: takımında rakipten kaç kişi fazla ölüydü; kule: ardından KULE_SN içinde kaç yapı gitti"""
    dovus, olu = dovus if dovus is not None else dovusler(mac), olu or olu_araliklari(mac)
    takim = {p["pid"]: p["takim"] for p in mac["oyuncular"]}
    ilkler = {(g[0]["timestamp"], g[0]["victimId"]) for g in dovus}
    icinde = {(e["timestamp"], e["victimId"]) for g in dovus for e in g}
    sonuc = []
    for e in mac["olaylar"]:
        if e["type"] != "CHAMPION_KILL" or e["victimId"] != ben["pid"]:
            continue
        t, k = e["timestamp"], (e["timestamp"], ben["pid"])
        yok = Counter(takim[i] == ben["takim"] for i, L in olu.items() if i != ben["pid"] and any(a < t < b for a, b in L))
        sonuc.append({"zaman": lolkoc.saat(t), "dk": t / 60000, "ilk": k in ilkler, "dovus": k in icinde, "eksik": max(0, yok[True] - yok[False]),
                      "dusman": sum(i > 0 for i in {e["killerId"], *e.get("assistingParticipantIds", [])}),
                      "kule": sum(o["type"] == "BUILDING_KILL" and o["teamId"] == ben["takim"] and t < o["timestamp"] <= t + KULE_SN * 1000 for o in mac["olaylar"])})
    return sonuc


def ortalamalar():
    """{küçük harfli şampiyon: ARAM'da dakikada ortalama hasarı}"""
    return {k.lower(): v["dk"][0] for k, v in (meta.yukle().get("aram") or {}).get("sampiyon", {}).items() if v["n"] >= EN_AZ_ORAN}


def beklenen(mac, orta):
    """{oyuncu: beklenen hasar}: maçtaki toplam hasar, şampiyonların ARAM ortalamalarıyla orantılı dağıtılırsa.
    Maçın temposundan ve moddan etkilenmez. Ortalaması bilinmeyen şampiyon bilinenlerin ortası sayılır."""
    L = {p["pid"]: orta.get(p["sampiyon"].lower()) for p in mac["oyuncular"]}
    bilinen = [x for x in L.values() if x]
    yerine = sum(bilinen) / len(bilinen) if bilinen else 1
    toplam = sum(p["hasar"] for p in mac["oyuncular"])
    return {k: toplam * (x or yerine) / sum(y or yerine for y in L.values()) for k, x in L.items()}


def katilim(p, takim):
    return (p["o"] + p["a"]) / max(1, sum(y["o"] for y in takim))


def hatalar(mac, p, O, dovus, bek, bilinen=True):
    """Bir oyuncunun bu maçtaki hataları: {kod: kanıt}. bek: beklenen(), bilinen: şampiyonunun ortalaması var mı"""
    dk, hepsi = mac["dk"], mac["oyuncular"]
    takim = [x for x in hepsi if x["takim"] == p["takim"]]
    ort_olum, ort_kp = sum(x["d"] for x in hepsi) / len(hepsi), sum(katilim(x, takim) for x in takim) / len(takim)
    say = lambda f: (len(L := [x["zaman"] for x in O if f(x)]), ", ".join(L))
    hata = {}
    if p["d"] >= 1.25 * ort_olum and p["d"] >= 4:
        hata["olum"] = f"{p['d']} ölüm, maçın ortalaması {ort_olum:.0f}"
    n, ne = say(lambda x: x["ilk"])
    if n >= 2 and n >= .25 * len(dovus):
        hata["ilk"] = f"{len(dovus)} dövüşün {n} tanesinde ({ne})"
    n, ne = say(lambda x: x["eksik"] >= 2)
    if n >= 2:
        hata["eksik"] = f"{n} kez ({ne})"
    n, ne = say(lambda x: x["kule"])
    if n >= 2:
        hata["kule"] = f"{n} kez ({ne})"
    if katilim(p, takim) < ort_kp - .1:
        hata["katilim"] = f"%{100 * katilim(p, takim):.0f}, takımının ortalaması %{100 * ort_kp:.0f}"
    if bilinen and p["hasar"] < AZ_HASAR * bek[p["pid"]]:
        hata["hasar"] = f"dakikada {p['hasar'] / dk:.0f}, şampiyonundan bu maçta beklenen {bek[p['pid']] / dk:.0f}"
    return hata


def kodlar(mac):
    """Maçtaki her oyuncunun hata kodları; şampiyon ortalaması gerektiren hasar dışında. Günlük toplama etkilerini bununla ölçer"""
    dovus, olu = dovusler(mac), olu_araliklari(mac)
    return [sorted(hatalar(mac, p, olumler(mac, p, dovus, olu), dovus, {}, False)) for p in mac["oyuncular"]]


def sayimlar():
    """{kod: (yapan oyuncu, galibiyeti, yapmayan oyuncu, galibiyeti)}: toplanan maçlarda, ölçmeye yetenler"""
    return {k: (n, g, yn, yg) for k, (n, g, yn, yg) in (meta.yukle().get("aram") or {}).get("hata", {}).items() if n >= EN_AZ_OLCUM and yn}


def olcum():
    """Toplanan maçlarda hatayı yapan ve yapmayan oyuncuların kazanma oranı: {kod: (varken, yokken)}"""
    return {k: (g / n, yg / yn) for k, (n, g, yn, yg) in sayimlar().items()}


def tipik(maclar):
    """{kod: aynı sayıda maç kazanıp kaybeden oyuncularda hatanın görüldüğü ortalama maç sayısı}. Kaybeden takımda hata
    kendiliğinden artar (kuleler zaten düşer); kazanılan ve kaybedilen maçlar bu yüzden ayrı sayılır"""
    G = sum(r["ben"]["kazandi"] for r in maclar)
    return {k: G * g / max(1, g + yg) + (len(maclar) - G) * (n - g) / max(1, n - g + yn - yg) for k, (n, g, yn, yg) in sayimlar().items()}


def notlar(mac, bek, hasarla=True):
    """{oyuncu: 0-10 not}. Hasar şampiyonundan beklenene, ölüm maçın, katılım takımın ortalamasına göredir; 5 ortalamadır.
    Dayanıklı ve destek şampiyonlar az hasar verdiği için cezalandırılmaz; ortalamalar yoksa (hasarla=False) hasar nota girmez."""
    hepsi, sonuc = mac["oyuncular"], {}
    ort_olum = sum(p["d"] for p in hepsi) / len(hepsi)
    for p in hepsi:
        takim = [x for x in hepsi if x["takim"] == p["takim"]]
        ort_kp = sum(katilim(x, takim) for x in takim) / len(takim)
        puan = hasarla * math.log2((p["hasar"] + 1) / (bek[p["pid"]] + 1)) + math.log2((ort_olum + 3) / (p["d"] + 3)) + math.log2((katilim(p, takim) + .1) / (ort_kp + .1))
        sonuc[p["pid"]] = round(min(10, max(0, 5 + 2.5 * puan)), 1)
    return sonuc


def incele(mac, ben, orta=None):
    orta = ortalamalar() if orta is None else orta
    dovus, bek = dovusler(mac), beklenen(mac, orta)
    O = olumler(mac, ben, dovus)
    return {"id": mac["id"], "tarih": mac["tarih"], "dk": mac["dk"], "mac": mac, "ben": ben, "olumler": O, "dovus": len(dovus),
            "beklenen": bek[ben["pid"]] if ben["sampiyon"].lower() in orta else None, "notlar": notlar(mac, bek, bool(orta)),
            "hata": hatalar(mac, ben, O, dovus, bek, ben["sampiyon"].lower() in orta)}


def yukle(adet=100, kimlik=None):
    """Kayıtlı ARAM maçlarının incelemeleri, yeniden eskiye. Beşe beş olmayan özel maçlar girmez."""
    orta = ortalamalar()
    sonuc = [incele(mac, ben, orta) for mac, ben in lolkoc.kayitlar(kimlik, aram=True)
             if mac["dk"] >= EN_AZ_DK and mac["kuyruk"] in SIRA and len(mac["oyuncular"]) == 10]
    return sorted(sonuc, key=lambda r: -r["tarih"])[:adet]


# --- Bütün maçlar ----------------------------------------------------------

def oncelikler(maclar):
    """Oyuncunun ARAM hataları: (kod, kaç maçta, o maçlarda galibiyet, tipik() ya da None). Başkalarından en çok fazlası olan önce;
    başkalarından sık yapmadığı hata girmez. Henüz ölçülmemişler öbürlerinin ortası kadar olağan sayılır"""
    fark, olagan = {k: yok - var for k, (var, yok) in olcum().items()}, tipik(maclar)
    orta = sum(olagan.values()) / len(olagan) if olagan else 0
    say = {k: [r["ben"]["kazandi"] for r in maclar if k in r["hata"]] for k in COZUM if fark.get(k, 1) >= EN_AZ_FARK}
    return sorted(((k, len(L), sum(L), olagan.get(k)) for k, L in say.items() if len(L) > olagan.get(k, 0)), key=lambda x: olagan.get(x[0], orta) - x[1])


HEDEF = {"olum": "Canın azalınca geri çekil", "ilk": "Dövüşe ilk giren sen olma", "eksik": "İki kişi eksikken dövüşme", "kule": "Dalga kulendeyken ölme",
         "katilim": "Takımın girince sen de gir", "hasar": "Uzun yaşa, yeteneklerini boş bekletme"}


def hedef(maclar):
    """Sıradaki maç için tek hedef; en az 5 maç gerekir"""
    o = oncelikler(maclar) if len(maclar) >= 5 else []
    return o[0][0] if o else None


def ust_liste(veri, maclar):
    """Bu yamanın ARAM şampiyonları, en çok kazanan önce; benim: [maç, galibiyet]"""
    a, benim = meta.yukle().get("aram") or {}, {}
    for r in maclar:
        s = benim.setdefault(r["ben"]["sampiyon"].lower(), [0, 0])
        s[0] += 1
        s[1] += r["ben"]["kazandi"]
    L = []
    for k, m in a.get("sampiyon", {}).items():
        if k not in veri["sampiyon"] or m["n"] < 50:
            continue
        p, hata = m["g"] / m["n"], 1.96 * (.25 / m["n"]) ** .5  # %95 güven aralığı
        L.append({"anahtar": k, "ad": veri["sampiyon"][k][0], "n": m["n"], "oran": p, "hata": hata, "guc": (p - hata > .5) - (p + hata < .5), "hasar": m["dk"][0], "olum": m["dk"][1],
                  "benim": benim.get(k.lower(), [0, 0])})
    return {"yama": a.get("yama", ""), "mac": a.get("mac", 0), "liste": sorted(L, key=lambda x: -oneri.ortala(x["n"], x["oran"] * x["n"], 100))}


def adaylar(s, maclar, veri):
    """ARAM seçiminde elindeki ve değiştirebileceğin şampiyonlar, uygun olan önce. s: uygulama.secim_adlari()"""
    istat, sonuc = (meta.yukle().get("aram") or {}).get("sampiyon", {}), []
    for ad in dict.fromkeys(k for k in (s["ben"], *s["yedek"]) if k and (k == s["ben"] or k not in s["takim"])):
        m = istat.get(ad, {"n": 0, "g": 0})
        benim = [r["ben"]["kazandi"] for r in maclar if r["ben"]["sampiyon"].lower() == ad.lower()]
        iyi, kotu = oneri.takima_gore(ad, s["rakipler"], s["takim"], veri)
        genel, kendi = oneri.ortala(m["n"], m["g"], 100) - .5, oneri.ortala(len(benim), sum(benim), 10) - .5
        puan = 15 * genel + 6 * kendi + len(iyi) - len(kotu)
        if len(benim) >= 3 and sum(benim) * 2 != len(benim):
            (iyi if sum(benim) * 2 > len(benim) else kotu).append(f"Onunla {len(benim)} ARAM maçının {sum(benim)} tanesini kazandın")
        if m["n"] >= 50 and abs(genel) >= .015:
            (iyi if genel > 0 else kotu).append(f"ARAM'da %{100 * m['g'] / m['n']:.0f} kazanıyor ({m['n']} maç)")
        # Kargaşa'da rün seçilmez
        sayfalar = [] if s["aram"] == KARGASA else [x for x in (oneri.meta_sayfa(g, m["n"], veri) for g in m.get("sayfa", [])) if x]
        sonuc.append((puan, {"anahtar": ad, "ad": veri["sampiyon"][ad][0], "sende": ad == s["ben"], "iyi": iyi, "kotu": kotu, "n": m["n"], "g": m["g"], "hasar": m["dk"][0] if m["n"] else None,
                             "mac": len(benim), "galibiyet": sum(benim), "sayfalar": sayfalar, "donanim": oneri.donanim(m, veri), "oynanis": oneri.oynanis(m, veri)}))
    return [x for _, x in sorted(sonuc, key=lambda x: -x[0])]


def sayfa(maclar, veri, bul, kisi):
    """Programdaki ARAM bölümü. bul: oyuncu -> (görsel anahtarı, ad), kisi: skor tablosu satırı (oyuncu, ben, not)"""
    liste, etki = [], olcum()
    for r in maclar:
        b, m = r["ben"], r["mac"]
        takim, n = [p for p in m["oyuncular"] if p["takim"] == b["takim"]], r["notlar"]
        liste.append({"id": r["id"], "tarih": r["tarih"], "dk": r["dk"], "kazandi": b["kazandi"], "mod": SIRA[m["kuyruk"]], "sampiyon": bul(b)[1], "anahtar": bul(b)[0],
                      "kda": [b["o"], b["d"], b["a"]], "kp": katilim(b, takim), "not": n[b["pid"]], "notSira": 1 + sum(x > n[b["pid"]] for x in n.values()),
                      "hasarDk": b["hasar"] / r["dk"], "beklenenDk": r["beklenen"] and r["beklenen"] / r["dk"], "pay": b["hasar"] / max(1, sum(p["hasar"] for p in takim)),
                      "olumler": r["olumler"], "dovus": r["dovus"], "hatalar": [[COZUM[k][0], v, COZUM[k][1]] for k, v in r["hata"].items() if k not in etki or etki[k][1] - etki[k][0] >= EN_AZ_FARK],
                      "augment": [m.get("augmentAd", {}).get(str(a), "") for a in b.get("augment", [])],
                      "kisiler": [kisi(p, b, n[p["pid"]]) | {"alinan": p.get("alinan", 0)} for p in m["oyuncular"]], "takimlar": lolkoc.takim_ozeti(m)})
    return {"maclar": liste, "hatalar": [{"kod": k, "ad": COZUM[k][0], "cozum": COZUM[k][1], "n": n, "g": g, "etki": etki.get(k), "tipik": t} for k, n, g, t in oncelikler(maclar)],
            "meta": ust_liste(veri, maclar) if veri else {"yama": "", "mac": 0, "liste": []}}
