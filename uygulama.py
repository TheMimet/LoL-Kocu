"""LoL Koçu penceresi: yalnızca bu bilgisayardan erişilen küçük bir sunucu + Edge uygulama penceresi."""
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aram
import canli
import ders
import kayip
import guncelleme
import istemci
import lig as lig_verisi
import lolkoc
import meta
import oneri

PORT = 47653
KILIT = threading.Lock()  # aynı anda tek indirme; diğer istekler beklemez
OYUN_KILIT = threading.Lock()
NOT_KILIT = threading.Lock()
EDGE = next((y for k in ("ProgramFiles(x86)", "ProgramFiles")
             if os.path.exists(y := os.path.join(os.environ.get(k, ""), r"Microsoft\Edge\Application\msedge.exe"))), "msedge.exe")
# Pencerenin açık olduğu, sayfanın kendi bağlantısından anlaşılır. Edge süreci ölçü değildir: pencere kapansa da
# arkada çalışır, yeni açılışta da pencereyi eski sürece devredip hemen çıkar.
BAGLI = set()  # açık sayfaların /api/acik bağlantıları
SON_ISTEK = [0.0]
BOSTA = 30  # hiçbir sayfa bağlı değilken program kaç saniye daha açık kalır (yenileme ve yavaş açılış için)
NABIZ = 3


def kod_ani():
    if lolkoc.PAKET:  # kurulu programı güncelleme yeniler, dosya tarihi değil
        return 0
    return max(y.stat().st_mtime for y in Path(__file__).parent.glob("*.py") if not y.name.startswith("test_"))


SURUM = kod_ani()
SIRA = {420: "Dereceli Tek/Çift", 440: "Dereceli Esnek", 400: "Normal", 430: "Normal", 480: "Hızlı oyun", 490: "Hızlı oyun",
        700: "Clash", 0: "Özel maç", **aram.SIRA}
SARF = {2003, 2055, 2138, 2139, 2140, 3340, 3363, 3364}  # iksir ve totemler alışveriş sırasını kalabalıklaştırır
KUME = dict(zip(lolkoc.LIG, ("Demir", "Bronz", "Gümüş", "Altın", "Platin", "Zümrüt", "Elmas", "Ustalık", "Üstatlık", "Şampiyonluk")))


def oyun_verisi(yenile=False):
    with OYUN_KILIT:
        return oneri.oyun_verisi(yenile)


def sampiyonlar():
    """küçük harfli Riot adı -> (görsel anahtarı, Türkçe ad); liste yoksa program görselsiz de çalışır"""
    try:
        veri = oyun_verisi()
    except OSError:
        return None, {}, {}
    return veri["yama"], {k.lower(): (k, v[0]) for k, v in veri["sampiyon"].items()}, veri


def durum(rol="", kimlik=""):
    if not lolkoc.ayarlar().get("RIOT_ID"):
        return {"kurulum": True, "eski": False}
    yama, sampiyon, veri = sampiyonlar()
    esya, buyu = veri.get("esya", {}), veri.get("buyu", {})
    run = {n: [veri["run"][k]["ad"] if k in veri["run"] else next(s[k] for a in veri["run"].values() for s in a["sira"] if k in s),
               veri["ikon"][k]] for k, n in veri.get("id", {}).items() if k in veri["ikon"]}
    bul = lambda p: sampiyon.get(p["sampiyon"].lower(), (p["sampiyon"],) * 2) if p else (None, None)
    tum = lolkoc.yukle(100, kimlik or lolkoc.ayarlar()["RIOT_ID"])  # lig ve maç listesi hesaba özgü
    sahip, bilinen = lolkoc.ayarlar()["RIOT_ID"], lolkoc.bilinenler()
    sonuc = [r for r in tum if not rol or r["ben"]["rol"] == rol]
    cift = lolkoc.ciftler(sonuc)
    olcumler, roller = lolkoc.kiyas_veri(cift)
    rakip_olum = {a["id"]: [[o["bolge"], o["dk"]] for o in b["olumler"]] for a, b in cift}
    etki, katsayi = lolkoc.etkiler(cift), kayip.katsayilar()
    lp = lolkoc.mac_lp(tum, lolkoc.lig_gecmisi(kimlik or sahip))
    maclar, gorev = [], kayip.gorevler(tum)
    isim, bedel = lambda ad: bul({"sampiyon": ad})[1], {int(k): (ad, veri["fiyat"][k]) for k, ad in esya.items()} if "fiyat" in veri else {}

    def kisi(p, ben, puan):
        """Skor tablosu satırı"""
        return {"not": puan, "ad": p["ad"], "etiket": p["etiket"], "ben": p is ben, "takim": p["takim"], "rol": lolkoc.ROL.get(p["rol"], ""), "sampiyon": bul(p)[1], "anahtar": bul(p)[0],
                "kda": [p["o"], p["d"], p["a"]], "cs": p["cs"], "hasar": p["hasar"], "gorus": p["gorus"], "altin": p["altin"],
                "seviye": p.get("seviye"), "esya": [[e, esya.get(str(e), "")] for e in p.get("esya", [])],
                "buyu": [buyu[str(x)] for x in p.get("buyu", []) if str(x) in buyu], "run": [run[x] for x in p.get("run", []) if x in run]}

    for r in sonuc:
        b, m = r["ben"], r["mac"]
        puanlar = lolkoc.mac_notlari(m)
        benim, ben_no = puanlar.get(m["oyuncular"].index(b)), str(b.get("pid", ""))
        fark = [k[str(b["pid"])][0] - k[str(r["rakip"]["pid"])][0] for k in m["kareler"]] \
            if r["olumler"] is not None and r["rakip"] else None
        seyir = kayip.seyir(m, b["takim"], katsayi) if m["kaynak"] == "api" else None
        maclar.append({
            "id": r["id"], "tarih": r["tarih"], "dk": r["dk"], "kazandi": b["kazandi"], "rol": lolkoc.ROL[b["rol"]],
            "sampiyon": bul(b)[1], "anahtar": bul(b)[0], "rakip": bul(r["rakip"])[1], "rakipAnahtar": bul(r["rakip"])[0],
            "fark15": r.get("fark15", [None])[0], "lp": lp.get(r["id"]),
            "csSeyir": [[k[str(p["pid"])][2] for p in (b, r["rakip"])] for k in m["kareler"]] if fark and len(fark) > 5 else None,
            "kda": [b["o"], b["d"], b["a"]], "cs": r["cs"], "gorus": r["gorus"], "kp": r["kp"],
            "sira": SIRA.get(m.get("kuyruk"), "Diğer") if m.get("kuyruk") is not None else "", "dereceli": m.get("kuyruk") in (420, 440),
            "rozet": lolkoc.rozetler(r), "kisiler": [kisi(p, b, puanlar.get(i)) for i, p in enumerate(m["oyuncular"])],
            "not": benim, "notSira": benim is not None and 1 + sum(x > benim for x in puanlar.values()),
            "yetenek": m.get("yetenek", {}).get(ben_no, ""),
            "alisveris": [[dk, e, esya.get(str(e), "")] for dk, e in m.get("alisveris", {}).get(ben_no, []) if e not in SARF],
            "takimlar": lolkoc.takim_ozeti(m) if m["kaynak"] == "api" else None,
            "donum": [{**d, "sen": d["olum"].count(b["pid"]), "olum": len(d["olum"])} for d in lolkoc.donum(m, b["takim"])] if m["kaynak"] == "api" else [],
            "ders": ders.ders(r, tum, isim, bedel, lolkoc.inceleme(m, b, r["olumler"], isim=isim)) if r["olumler"] is not None else None,
            "yakan": [[bul({"sampiyon": ad})[0], bul({"sampiyon": ad})[1], y, v] for ad, y, v in lolkoc.en_cok_hasar(m, b)] if r["olumler"] else [],
            "sans": seyir, "asama": kayip.asamalar(r, seyir) if seyir and len(seyir) > 5 else [],
            "gorev": gorev.get(r["id"]), "kontrol": b["kontrol"], "fark": fark, "olumler": r["olumler"], "rakipOlum": rakip_olum.get(r["id"]),
            "hatalar": [[lolkoc.COZUM[k][0], v, lolkoc.COZUM[k][1]] for k, v in
                        sorted(r["hata"].items(), key=lambda x: -etki.get(x[0], (0,))[0])]})  # maça en çok mal olan önce
    lig = [{"ad": ad, "kod": g[-1][1], "amblem": g[-1][1].lower(), "kume": KUME[g[-1][1]] + ("" if g[-1][1] in lolkoc.LIG[7:] else " " + g[-1][2]), "lp": g[-1][3], "g": g[-1][4], "m": g[-1][5],
            "gecmis": [[x[0], lolkoc.lig_puani(*x[1:4]), f"{KUME[x[1]]} {x[2]}, {x[3]} LP"] for x in g[-60:]]}
           for sira, ad in (("RANKED_SOLO_5x5", "Tek/Çift"), ("RANKED_FLEX_SR", "Esnek"))
           if (g := lolkoc.lig_gecmisi(kimlik or sahip).get(sira))]
    return {"eski": kod_ani() != SURUM, "davetli": not lolkoc.ayarlar().get("RIOT_API_KEY"), "bolgeler": lolkoc.BOLGE_COZUM, "profil": lolkoc.lig_gecmisi(kimlik or sahip).get("profil"),
            "yama": yama, "lig": lig, "oyuncu": bilinen.get(kimlik.lower(), {}).get("kimlik", kimlik) or sahip, "sahip": sahip, "hesaplar": lolkoc.hesaplar(),
            "aranan": [v["kimlik"] for v in bilinen.values()][:20], "kiyasMac": len(cift), "olcumler": olcumler, "roller": roller,
            "oncelikler": [[*lolkoc.COZUM[k], a, b, lolkoc.gelisim(cift, k), var, yok] for k, a, b, var, yok in lolkoc.oncelikler(cift)],
            "rolSecenek": [[k, v] for k, v in lolkoc.ROL.items() if any(r["ben"]["rol"] == k for r in tum)],
            "maclar": maclar, "aram": aram.sayfa(aram.yukle(100, kimlik or sahip), veri, bul, kisi), "kayip": kayip.analiz(sonuc, katsayi),
            "ligHata": {**lig_verisi.sayfa(sonuc, rol, next((l["kod"] for l in lig), "")), "ad": KUME}}


def kimlik(metin):
    """Sorgudaki oyuncu; biçimi bozuksa program sahibi."""
    return metin if metin and re.fullmatch(r"[^#]+#[^#]+", metin) else ""


def hedef(maclar, rol):
    """Bu maç için tek hedef: oyuncunun bu rolde (az maç varsa bütün rollerde) maça en çok mal olan hatası."""
    cift = lolkoc.ciftler(maclar)
    rolde = [c for c in cift if c[0]["ben"]["rol"] == rol]
    if len(rolde) >= 8:
        cift = rolde
    o = lolkoc.oncelikler(cift)
    return o and {"kod": o[0][0], "ad": lolkoc.COZUM[o[0][0]][0], "cozum": lolkoc.COZUM[o[0][0]][1],
                  "rol": lolkoc.ROL[rol] if cift is rolde else "", "mac": len(cift), "kez": o[0][1],
                  "son": [[a["ben"]["sampiyon"], a["ben"]["kazandi"], a["hata"].get(o[0][0])] for a, _ in cift[:5]]} or None


def ikili_sec(ikililer, ben, o, sampiyon):
    """Arkadaşınla gösterilecek ikili: şu anki şampiyonlarınız, birlikte oynamadıysanız en iyi (en az 2 maçlık) ikiliniz."""
    L = [[*(sampiyon.get(x.lower(), (x, x)) for x in i[:2]), *i[2:]] for i in ikililer]
    simdi = next((i for i in L if (i[0][0], i[1][0]) == (ben, o)), None)
    en_iyi = max((i for i in L if i[3] >= 2 and i[2]), key=lambda i: (i[2] / i[3], i[3]), default=None)
    i = simdi or en_iyi
    return i and {"ad": f"{i[0][1]} + {i[1][1]}", "g": i[2], "n": i[3], "simdi": bool(simdi)}


def canli_mac(m):
    """canli.mac() sonucuna ad, görsel, rol ve (rolü bilinen Sihirdar Vadisi maçlarında) koridor sırası ekler."""
    if not m or m.get("bekle"):
        return m
    veri = oyun_verisi()
    run = {n: k for k, n in veri["id"].items() if k in veri["ikon"]}
    adlar = {k: v["ad"] for k, v in veri["run"].items()} | {k: ad for v in veri["run"].values() for s in v["sira"] for k, ad in s.items()}
    sampiyon = {k.lower(): (k, v[0]) for k, v in veri["sampiyon"].items()}
    ben = next((veri["no"].get(str(p["no"]), "") for p in m["kisiler"] if p["ben"]), "")
    kisiler = []
    for takim in (100, 200):
        grup = [p for p in m["kisiler"] if p["takim"] == takim]
        anahtarlar = [veri["no"].get(str(p["no"]), "") for p in grup]
        vadi = m["harita"] == 11 and len(grup) == 5
        roller = canli.rolleri_bul([(a, p["buyu"]) for a, p in zip(anahtarlar, grup)]) if vadi else [""] * len(grup)
        yeni = [{**p, "anahtar": a, "sampiyon": veri["sampiyon"][a][0] if a else "?", "rol": r, "rolAd": lolkoc.ROL.get(r, ""),
                 "tanisik": {**p["tanisik"], "ikili": ikili_sec(p["tanisik"]["ikili"], ben, a, sampiyon)},
                 "buyu": [veri["buyu"][str(b)] for b in p["buyu"] if str(b) in veri["buyu"]],
                 "run": [[adlar[run[x]], veri["ikon"][run[x]]] for x in p["run"] if x in run],
                 "lig": p["lig"] and {s: e and {**e, "ad": KUME[e["kume"]] + ("" if e["kume"] in lolkoc.LIG[7:] else " " + e["bolum"])}
                                      for s, e in p["lig"].items()}}
                for p, a, r in zip(grup, anahtarlar, roller)]
        kisiler += sorted(yeni, key=lambda p: list(lolkoc.ROL).index(p["rol"])) if vadi else yeni
    return {**m, "kisiler": kisiler, "sira": SIRA.get(m["kuyruk"], "Diğer")}


def secim_adlari(s, no):
    """istemci.secim() sonucunun şampiyon numaraları yerine adlarıyla yazılmış hali; no: numara -> ad"""
    ad = lambda n: no.get(str(n), "")
    adlar = lambda L: [ad(n) for n in L if ad(n)]
    rol, rakipler = s["rol"] if s["rol"] in lolkoc.ROL else "", adlar(s["rakipler"])
    return {"rol": rol, "ben": ad(s["ben"]), "secebilir": s["secebilir"], "yasakta": s["yasakta"], "sira": s["sira"], "yasaklanan": ad(s["yasaklanan"]),
            "aram": s["aram"], "yedek": adlar(s["yedek"]), "yasakVar": s["yasakVar"], "buyuler": s["buyuler"], "niyet": adlar(s["niyet"]), "rakipler": rakipler,
            "rakip": oneri.rakip_tahmin(s["rol"], rakipler), "takim": adlar(s["takim"]),
            # sende boşsa istemci listeyi henüz hazırlamamıştır
            "kapali": sorted({ad(n) for n in s["kapali"]} - {""} | ({k for n, k in no.items() if int(n) not in s["sende"]} if s["sende"] else set()))}


def serit_durumu():
    import secim  # ikisi de bu modülü kullanır
    import serit
    return {"acik": serit.acik(), "tamEkran": serit.tam_ekran(), "secim": secim.acik()}


def notlar():
    """{"ROL/Şampiyon": metin}; yalnızca bu bilgisayarda durur"""
    dosya = lolkoc.KOK / "notlar.json"
    return json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}


def not_yaz(rol, rakip, metin):
    if rol not in oneri.HAVUZ or rakip not in oyun_verisi()["sampiyon"] or len(metin) > 1000:
        raise lolkoc.Hata("Not kaydedilemedi: en fazla 1000 karakter olabilir.")
    with NOT_KILIT:
        n = notlar()
        n.pop(f"{rol}/{rakip}", None)
        lolkoc.yaz("notlar.json", {**n, f"{rol}/{rakip}": metin.strip()} if metin.strip() else n)


def gecmis(maclar, rol, rakip, veri):
    """Bu rolde bu rakibe karşı oynanan maçlar, yeniden eskiye"""
    ad = {k.lower(): v[0] for k, v in veri["sampiyon"].items()}
    return [{"id": r["id"], "tarih": r["tarih"], "kazandi": r["ben"]["kazandi"], "fark15": r.get("fark15", [None])[0],
             "sampiyon": ad.get(r["ben"]["sampiyon"].lower(), r["ben"]["sampiyon"]), "kda": [r["ben"][k] for k in "oda"]}
            for r in maclar if r["ben"]["rol"] == rol and r["rakip"] and r["rakip"]["sampiyon"].lower() == rakip.lower()]


def anahtar_yaz(anahtar):
    if not re.fullmatch(r"RGAPI-[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", anahtar):
        raise lolkoc.Hata("Bu bir Riot API anahtarına benzemiyor. RGAPI- ile başlayan metnin tamamını kopyala.")
    lolkoc.ayar_yaz(RIOT_API_KEY=anahtar)


KODSUZ = "herkese-acik"  # kod yerine yazılır; sunucu herkese açıkken koda bakmaz, kapanırsa kod ister


def kurulum(kimlik, davet):
    """İlk açılış ve hesap değiştirme: kod ve oyuncu gerçekten çalışıyorsa kaydeder."""
    davet = davet or lolkoc.ayarlar().get("DAVET", "") or (KODSUZ if lolkoc.herkese_acik() else "")
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", davet):
        raise lolkoc.Hata("Davet kodunu eksiksiz yaz.")
    tam = lolkoc.oyuncu_bul(kimlik, davet)[0]
    a = lolkoc.ayarlar()
    baska = a.get("RIOT_ID") and tam.lower() not in [k.lower() for k in lolkoc.hesaplar()]  # başka kişi: eski hesaplar bırakılır
    lolkoc.ayar_yaz(RIOT_ID=tam, DAVET=davet, **{k: "" for k in ("HESAPLAR", "HESAP_DEGIL") if baska and k in a})


def hesap_durumu():
    """İstemcide açık olan hesap ve onunla ne yapılacağı: "benim", "sor" ya da "yok" """
    k, a = istemci.hesap(), lolkoc.ayarlar()
    if not k or not a.get("RIOT_ID") or k.lower() in a.get("HESAP_DEGIL", "").lower().split("|"):
        return {"acik": k, "durum": "yok"}
    return {"acik": k, "durum": "benim" if k.lower() in [x.lower() for x in lolkoc.hesaplar()] else "sor"}


def kargasa_topla():
    """İstemciden okunan maçlar; istemci kapalıysa ya da yanıtı değiştiyse Riot'tan inenlerle devam edilir"""
    try:
        return aram.topla()
    except (lolkoc.Hata, KeyError, TypeError, ValueError):
        return 0


def mesgul():
    """Maç aranırken, seçimde, oyunda ya da maçlar indirilirken güncelleme kendiliğinden kurulmaz."""
    return KILIT.locked() or istemci.evre() not in ("", "None", "Lobby")


def guncelle_ve_ac(oto=False):
    if oto:
        return not mesgul() and guncelleme.kendiliginden(True)
    guncelleme.kur(True)  # açık sayfa kapanmaz: yeni program açılınca ona bağlanıp kendini yeniler


class Istek(BaseHTTPRequestHandler):
    def log_message(self, *_):  # pencere modunda stderr yok
        pass

    def yanit(self, kod, veri, tur="application/json"):
        govde = veri if isinstance(veri, bytes) else json.dumps(veri, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", f"{tur}; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def govde(self):
        return json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 8000)))

    def izinli(self):
        # Başka web sitelerinin bu sunucuyla konuşmasını engeller (DNS rebinding / CSRF)
        yerel = self.headers.get("Host") in {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}
        if yerel and (self.command == "GET" or self.headers.get("X-Lolkoc") == "1"):
            SON_ISTEK[0] = time.monotonic()
            return True
        self.yanit(403, {"hata": "İzin yok"})
        return False

    def acik(self):
        """Sayfa açık kaldığı sürece süren bağlantı. İlk satır sürümü bildirir; sayfa değiştiğini görürse kendini yeniler."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        BAGLI.add(self)
        try:
            self.wfile.write(f"retry: 1000\ndata: {guncelleme.SURUM}-{SURUM}\n\n".encode())
            while True:
                time.sleep(NABIZ)
                self.wfile.write(b": \n\n")
        except OSError:  # sayfa kapandı
            pass
        finally:
            BAGLI.discard(self)
            SON_ISTEK[0] = time.monotonic()

    def do_GET(self):
        if not self.izinli():
            return
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/":
            self.yanit(200, (lolkoc.KOD / "arayuz.html").read_bytes(), "text/html")
        elif u.path == "/api/acik":
            self.acik()
        elif u.path == "/api/durum":
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            self.yanit(200, durum(q.get("rol", ""), kimlik(q.get("oyuncu"))))
        elif u.path == "/api/kurulum":
            self.yanit(200, {"acik": lolkoc.herkese_acik()})
        elif u.path == "/api/ilerleme":
            i = lolkoc.ILERLEME
            self.yanit(200, {**i, "bekle": max(0, round(i["bekle"] - time.time()))})
        elif u.path == "/api/guncelleme":
            self.yanit(200, {"surum": guncelleme.SURUM, "yeni": guncelleme.HAZIR.get("surum")})
        elif u.path == "/api/hesap":
            self.yanit(200, {**hesap_durumu(), "gorunmez": (s := serit_durumu())["acik"] and s["tamEkran"]})
        elif u.path == "/api/secim":
            s, veri = istemci.secim(), oyun_verisi()
            s = s and secim_adlari(s, veri["no"])
            self.yanit(200, s and ({**s, "adaylar": aram.adaylar(s, aram.yukle(), veri), "sira": SIRA.get(s["aram"], "ARAM"), "denge": oneri.hasar_dengesi({*s["takim"], s["ben"]}, meta.yukle())} if s["aram"] else s))
        elif u.path == "/api/canli":
            try:
                self.yanit(200, canli_mac(canli.simdi()))
            except (lolkoc.Hata, OSError) as e:
                self.yanit(502, {"hata": f"Canlı maç bilgisi alınamadı: {e}"})
        elif u.path == "/api/oneri":
            self.oneri({k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()})
        elif u.path == "/api/aram":  # ARAM listesinde açılan şampiyonun rünü, eşyaları ve yetenek sırası
            q, veri = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}, oyun_verisi()
            if q.get("sampiyon") not in veri["sampiyon"]:
                return self.yanit(400, {"hata": "Bu şampiyon tanınmıyor."})
            s = {"ben": q["sampiyon"], "yedek": [], "rakipler": [], "takim": [], "aram": 450}
            self.yanit(200, aram.adaylar(s, aram.yukle(100, kimlik(q.get("oyuncu"))), veri)[0])
        elif u.path == "/api/meta":
            self.oneri({k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}, meta_sayfasi=True)
        else:
            self.yanit(404, {"hata": "Yok"})

    def oneri(self, q, meta_sayfasi=False):
        try:
            veri = oyun_verisi()
        except OSError as e:
            return self.yanit(502, {"hata": f"Şampiyon listesi indirilemedi: {e}"})
        rol, rakip = q.get("rol", "JUNGLE"), q.get("rakip", "")
        if rol not in oneri.HAVUZ or (rakip and rakip not in veri["sampiyon"]):
            return self.yanit(400, {"hata": "Bu rol ya da şampiyon tanınmıyor."})
        maclar = lolkoc.yukle(100, kimlik(q.get("oyuncu")))
        if meta_sayfasi:
            return self.yanit(200, oneri.guclular(rol, maclar, veri))
        self.yanit(200, {**oneri.oner(rol, rakip, maclar, veri, q.get("kapali", "").split(","), q.get("ben", ""),
                                      q.get("rakipler", "").split(","), q.get("takim", "").split(",")),
                         "hedef": hedef(maclar, rol), "serit": serit_durumu(), "ban": oneri.guclular(rol, maclar, veri, q.get("ben", ""), 40)["ban"], "gecmis": gecmis(maclar, rol, rakip, veri),
                         "not": notlar().get(f"{rol}/{rakip}", ""),
                         "roller": [[r, lolkoc.ROL[r]] for r in lolkoc.ROL], "notlu": list(oneri.RAKIP[rol]),
                         "rakipAnahtar": rakip,
                         "sampiyonlar": sorted(([k, v[0]] for k, v in veri["sampiyon"].items()), key=lambda x: x[1])})

    def do_POST(self):
        if not self.izinli():
            return
        try:
            if self.path == "/api/guncelle":
                aranan = self.govde().get("oyuncu", "").strip()
                if not KILIT.acquire(blocking=False):
                    raise lolkoc.Hata("Şu an başka bir indirme sürüyor. Bitince tekrar dene.")
                try:
                    oyun_verisi(yenile=True)
                    try:
                        meta.indir()
                    except (OSError, ValueError, KeyError):  # istatistik yenilenemezse eldekiyle devam
                        pass
                    if not aranan:
                        lolkoc.replay_topla()
                    yeni = lolkoc.api_topla(20, aranan) + (0 if aranan else kargasa_topla())
                    # az önce aranan oyuncu listenin başında, Riot'taki yazımıyla durur
                    self.yanit(200, {"yeni": yeni, "oyuncu": next(iter(lolkoc.bilinenler().values()))["kimlik"] if aranan else ""})
                finally:
                    KILIT.release()
            elif self.path == "/api/run":
                ana, yan, runler = self.govde()["sayfa"]
                gecerli = {*oyun_verisi()["id"].values(), *oneri.PARCA}
                if len(runler) != 9 or not {ana, yan, *runler} <= gecerli:
                    raise lolkoc.Hata("Bu rün sayfası geçerli değil.")
                istemci.aktar(ana, yan, runler)
                self.yanit(200, {})
            elif self.path == "/api/sec":
                sampiyon = self.govde()["sampiyon"]  # gövde yalnız bir kez okunabilir
                no = next((int(n) for n, k in oyun_verisi()["no"].items() if k == sampiyon), None)
                if no is None:
                    raise lolkoc.Hata("Bu şampiyon tanınmıyor.")
                istemci.goster(no)
                self.yanit(200, {})
            elif self.path == "/api/not":
                g = self.govde()
                not_yaz(g["rol"], g["rakip"], g["metin"])
                self.yanit(200, {})
            elif self.path == "/api/kurulum":
                g = self.govde()
                kurulum(g["kimlik"].strip(), g["davet"].strip())
                self.yanit(200, {})
            elif self.path == "/api/guncelleme":
                if not guncelleme.HAZIR:
                    raise lolkoc.Hata("Güncelleme henüz hazır değil.")
                self.yanit(200, {"kuruluyor": guncelle_ve_ac(self.govde().get("oto", False)) is not False})
            elif self.path == "/api/hesap":
                g = self.govde()
                # yalnız bilinen hesap ya da şu an istemcide açık olan
                if g["kimlik"].lower() not in [k.lower() for k in [*lolkoc.hesaplar(), istemci.hesap()] if k]:
                    raise lolkoc.Hata("Bu hesap istemcide açık değil.")
                lolkoc.hesap_yaz(g["kimlik"], g["benim"] is True)
                self.yanit(200, {})
            elif self.path == "/api/serit":
                g = self.govde()
                lolkoc.ayar_yaz(**{ad: "1" if g[k] is True else "0" for k, ad in (("acik", "SERIT"), ("secim", "SECIM")) if k in g})
                self.yanit(200, serit_durumu())
            elif self.path == "/api/anahtar":
                anahtar_yaz(self.govde()["anahtar"].strip())
                self.yanit(200, {})
            else:
                self.yanit(404, {"hata": "Yok"})
        except lolkoc.Hata as e:
            anahtar = self.path == "/api/guncelle" and ("(401)" in str(e) or "boş" in str(e) or "(403)" in str(e))
            self.yanit(400, {"hata": str(e), "anahtar": anahtar})
        except OSError as e:
            self.yanit(502, {"hata": f"Riot'a ulaşılamadı: {e}"})


class Sunucu(ThreadingHTTPServer):
    allow_reuse_address = False  # Windows'ta ikinci kopyanın aynı portu almasını önler


def pencere():
    subprocess.Popen([EDGE, f"--app=http://127.0.0.1:{PORT}/{'#once' if '--once' in sys.argv else ''}", f"--user-data-dir={lolkoc.KOK / '.pencere'}",
                      "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--window-size=1400,900"])


def zaten_acik():
    """Program çalışıyor mu? Sorunca kapanmak üzere olanın süresi de baştan başlar."""
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/ilerleme", timeout=3).close()
        return True
    except OSError:
        return False


def bosta():
    return not BAGLI and time.monotonic() - SON_ISTEK[0] > BOSTA


def calistir():
    try:
        sunucu = Sunucu(("127.0.0.1", PORT), Istek)
    except OSError:  # zaten açık: aynı sunucuya yeni pencere
        if zaten_acik():
            return pencere()
        time.sleep(2)  # tam o anda kapanıyordu
        sunucu = Sunucu(("127.0.0.1", PORT), Istek)
    guncelleme.baslat()
    if "--sunucu" in sys.argv:
        return sunucu.serve_forever()
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    son = time.monotonic() + 5 * ("--devam" in sys.argv)  # güncellemeden sonra: açık kalan sayfa bağlanırsa ikinci pencere açma
    while not BAGLI and time.monotonic() < son:
        time.sleep(0.2)
    if not BAGLI:
        pencere()
    SON_ISTEK[0] = time.monotonic()
    while not bosta():
        time.sleep(1)


if __name__ == "__main__":
    calistir()
