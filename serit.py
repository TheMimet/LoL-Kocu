"""Oyunun üstünde, tıklamayı geçiren iki pencere.

Yükleme ekranı: herkesin lig, galibiyet ve ustalık bilgisi (canli.py) oyundaki kendi kartının üstünde; adını gizleyen gizli kalır, maç başlayınca kapanır.
Oyun içi şerit: maçın hedefi, kendi CS hızın, ölüm sayın ve takımının öldürmelerine katılımın (kazandığın maçların aynı dakikasıyla yan yana), şampiyonunun şu anki
seviyende güçlü mü zayıf mı olduğu. Veri arka planda okunur, çizim hiç beklemez. Yalnızca oyunun resmî Live Client Data API'sini okur; oyunun belleğine
ve penceresine dokunmaz. Maçta rakip bilgisi, bekleme süresi ya da "şimdi şunu yap" uyarısı gösterilmez (Riot kuralları).
"""
import ctypes
import http.client
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from ctypes import wintypes

import aram
import canli
import istemci
import katman
import lolkoc
import meta
import oneri
import uygulama

ADRES = "https://127.0.0.1:2999/liveclientdata/allgamedata"
KILIT_PORT = 47656
OYUN_SINIFI = "RiotWindowClass"
# Oyunun kendi arayüzünün renkleri: lacivert siyah zemin, ince altın kenar, krem yazı
UST, ALT_RENK, KENAR, CIZGI = "#0d1a2ae0", "#010a13f0", "#785a28c0", "#c8aa6e33"
ALTIN, YAZI, SOLUK, IYI, KOTU = "#c8aa6e", "#f0e6d2", "#a9a596", "#8fb8ff", "#ff9a6b"
LIG_RENK = {"IRON": "#a39c97", "BRONZE": "#c98b62", "SILVER": "#b4c2cc", "GOLD": "#e6bd63", "PLATINUM": "#5fc7ba", "EMERALD": "#45d08f",
            "DIAMOND": "#97abff", "MASTER": "#cf8dff", "GRANDMASTER": "#ff7a6b", "CHALLENGER": "#8adcff"}
SEVIYE = {1: ("Güçlü", IYI), -1: ("Zayıf", KOTU)}  # başa baş ve belirsiz seviyelerde bir şey yazılmaz
YAZITIPI, METIN = "Bahnschrift SemiBold Condensed", "Segoe UI"
# Yükleme ekranındaki kartlar, 1920x1080'de piksel (16.12 sürümünün ekran görüntüsünden ölçüldü): sıranın ortası, iki kartın
# ve iki takımın arası; bilginin eni ve alt kenarı (şampiyon adının hemen üstü)
ORTA, ARA, SIRA_ARASI, EN, ALT = 955, 296, 523, 248, 406
EN_AZ_OLDURME = 5  # takım bundan az öldürdüyse katılım oranı yazılmaz: tek öldürmeyle %0'dan %100'e oynar
EN_AZ_MAC = 5  # ortalama yazmak için bu rolde, o dakikaya kadar sürmüş maç sayısı
KOPUK = 15  # oyun bu kadar saniye yanıt vermezse eski sayılar ekranda bırakılmaz
HEDEF = {
    "olum": "En fazla 5 ölüm", "1v1": "Bire bir dövüşten önce can, seviye ve eşya farkına bak", "yakalanma": "Görüşsüz alana tek başına girme",
    "gank": "Rakip ormancı görünmüyorken öne çıkma", "bedel": "Ejder ve Baron'dan önce ölme", "erken": "Koridorda farkı küçük tut",
    "acilis": "Dövüşe ilk giren sen olma", "eksik": "Arkadaşın ölüyken dövüşme, geri çekil", "kacan": "20'den sonra uzak koridorda tek dalga", "cs": "Dövüşten sonra ilk iş dalga ya da kamp", "gorus": "Her üs dönüşünde bir totem", "kontrol": "Her üs dönüşünde kontrol totemi",
    "kp": "Ejder ve Alamet öncesi takıma yaklaş", "hasar": "Dövüşlere takımınla gir", "altin": "Geri düşünce dövüş değil, güvenli kaynak"}


def acik():
    return lolkoc.ayarlar().get("SERIT") == "1"


def tam_ekran():
    """Oyun Tam Ekran'daysa True: üstünde başka pencere gösterilemez."""
    try:
        m = re.search(r"^WindowMode=(\d)", (istemci.kilit_dosyasi().parent / "Config" / "game.cfg").read_text(encoding="utf-8", errors="ignore"), re.M)
    except OSError:
        return False
    return bool(m) and m[1] == "0"


def oku():
    """Oyunun canlı verisi; maç yüklenmediyse, bittiyse ya da yanıt yarım kaldıysa None"""
    tls = ssl.create_default_context()  # oyun kendi imzaladığı sertifikayı kullanır; bağlantı bu bilgisayardan çıkmaz
    tls.check_hostname, tls.verify_mode = False, ssl.CERT_NONE
    try:
        with urllib.request.urlopen(ADRES, context=tls, timeout=3) as y:
            return json.load(y)
    except (OSError, ValueError, http.client.HTTPException):
        return None


def benim(veri):
    """Oyuncunun kendi satırı; izleyicide, tekrarda ya da liste henüz dolmadıysa None"""
    ben = (veri.get("activePlayer") or {}).get("riotId")
    p = next((p for p in veri.get("allPlayers") or [] if p.get("riotId") == ben), None) if ben else None
    return p if p and {"creepScore", "deaths"} <= p.get("scores", {}).keys() else None


def seviye_durumu(p):
    """Oyuncunun şampiyonu için dört seviye dilimindeki durum (oneri.seviye_gucu); bilinmiyorsa None"""
    ad = uygulama.sampiyonlar()[1].get(p.get("rawChampionName", "").rsplit("_", 1)[-1].lower(), ("",))[0]
    g = oneri.seviye_gucu(rol, ad, meta.yukle()) if ad and (rol := p.get("position")) in lolkoc.ROL else None
    return g and g["durum"]


def dakikalik(maclar, deger):
    """Her dakika için (o dakikaya kadar sürmüş) maçların ortalaması; yeterli maç kalmayınca biter"""
    sonuc = []
    while len(L := [deger(r, len(sonuc)) for r in maclar if len(r["mac"]["kareler"]) > len(sonuc) + 1]) >= EN_AZ_MAC:
        sonuc.append(sum(L) / len(L))
    return sonuc


def oldurmeler(r, dk):
    """O dakikaya kadar (takımın öldürmesi, oyuncunun payı olanlar)"""
    pid, biz = r["ben"]["pid"], {p["pid"] for p in r["mac"]["oyuncular"] if p["takim"] == r["ben"]["takim"]}
    L = [e for e in r["mac"]["olaylar"] if e["type"] == "CHAMPION_KILL" and e["timestamp"] <= dk * 60000 and e["killerId"] in biz]
    return len(L), sum(pid in (e["killerId"], *e.get("assistingParticipantIds", [])) for e in L)


def hazirlik(maclar, rol):
    """Maçtan önce belli olanlar: bu roldeki hedef; kazanılan maçlarda dakika dakika ortalama CS, ölüm ve öldürmelere katılım.
    Yeterli galibiyet yoksa CS bütün maçların ortalamasıdır (csAd)."""
    o = uygulama.hedef(maclar, rol)
    rolde = [r for r in maclar if r["ben"]["rol"] == rol and r["olumler"] is not None][:30]
    galip = [r for r in rolde if r["ben"]["kazandi"]]
    cs = lambda L: dakikalik(L, lambda r, dk: r["mac"]["kareler"][dk][str(r["ben"]["pid"])][2])
    takim, benim_ = (dakikalik(galip, lambda r, dk, i=i: oldurmeler(r, dk)[i]) for i in (0, 1))
    return {"hedef": HEDEF.get(o["kod"]) if o else None, "csAd": "galibiyette" if len(galip) >= EN_AZ_MAC else "ortalaman",
            "cs": cs(galip if len(galip) >= EN_AZ_MAC else rolde), "olum": dakikalik(galip, lambda r, dk: sum(x["dk"] <= dk for x in r["olumler"])),
            "kp": [b / t if t else 0 for t, b in zip(takim, benim_)]}


def aram_hazirlik():
    """ARAM için: hedef ve kazanılan maçlardaki dakika dakika ortalama ölüm; CS ve seviye gücü orada ölçü değildir"""
    maclar = aram.yukle(30)
    return {"hedef": aram.HEDEF.get(aram.hedef(maclar)), "olum": dakikalik([r for r in maclar if r["ben"]["kazandi"]], lambda r, dk: sum(x["dk"] <= dk for x in r["olumler"]))}


def aram_olculer(p, veri, sn, hazir):
    """Şeridin ARAM'daki sayıları; hepsi skor tablosunda zaten görünür"""
    takim = [x["scores"] for x in veri["allPlayers"] if x.get("team") == p.get("team") and "kills" in x.get("scores", {})]
    oldurme, s = sum(x["kills"] for x in takim), p["scores"]
    L = olculer({"scores": s, "position": "UTILITY"}, sn, hazir, CsHizi())
    if oldurme >= 5:
        kp, ort = (s["kills"] + s["assists"]) / oldurme, sum(x["kills"] + x["assists"] for x in takim) / len(takim) / oldurme
        L.append(("Katılım", f"%{100 * kp:.0f}", f"takımın %{100 * ort:.0f}", KOTU if kp <= ort - .1 else IYI if kp >= ort + .1 else YAZI))
    return L


def ara_deger(liste, dk):
    """Dakikalık listenin iki dakika arasındaki değeri; liste oraya kadar gitmiyorsa None"""
    i = int(dk)
    return liste[i] + (liste[i + 1] - liste[i]) * (dk - i) if i + 1 < len(liste) else None


class CsHizi:
    """Oyun CS sayısını onar onar bildirir. Sayının değiştiği an kesin değer bilinir; arada, bilinmeyen en çok 9 CS hesaba katılır."""
    def __init__(self):
        self.cs, self.an = None, None

    def hesapla(self, cs, sn):
        if self.cs is not None and cs > self.cs:
            self.an = sn
        self.cs = cs
        dk = sn / 60
        if dk < 5:
            return None
        return min(cs / (self.an / 60), (cs + 9) / dk) if self.an else (cs + 4.5) / dk


def olculer(p, sn, hazir, hiz, oldurme=0):
    """Şeritteki sayılar: [(ad, değer, altındaki açıklama, renk)]. Ortalamalar maç sonunun değil, bu dakikanındır.
    oldurme: takımın toplam öldürmesi, skor tablosundaki gibi"""
    yaz, dk, sonuc = lambda x: f"{x:.1f}".replace(".", ","), sn / 60, []
    cs = hiz.hesapla(p["scores"]["creepScore"], sn)
    if cs is not None and p.get("position") != "UTILITY":
        ort = ara_deger(hazir["cs"], dk)
        ort = ort and ort / dk
        sonuc.append(("CS/dk", yaz(cs), f"{hazir.get('csAd', 'ortalaman')} {yaz(ort)}" if ort else "", KOTU if ort and cs <= ort - .5 else IYI if ort and cs >= ort + .5 else YAZI))
    olum, ort = p["scores"]["deaths"], ara_deger(hazir["olum"], dk)
    sonuc.append(("Ölüm", str(olum), "" if ort is None else f"galibiyette {yaz(ort)}", KOTU if ort is not None and olum >= ort + 1 else YAZI))
    if oldurme >= EN_AZ_OLDURME:
        kp, ort = (p["scores"].get("kills", 0) + p["scores"].get("assists", 0)) / oldurme, ara_deger(hazir.get("kp") or [], dk)
        sonuc.append(("Katılım", f"%{100 * kp:.0f}", f"galibiyette %{100 * ort:.0f}" if ort else "", YAZI if not ort else KOTU if kp <= ort - .1 else IYI if kp >= ort + .1 else YAZI))
    d, durum = meta.seviye_dilimi(p.get("level", 0)), hazir.get("seviye")
    if p.get("level") and durum and durum[d] in SEVIYE:
        sonuc.append((f"Seviye {p['level']}", SEVIYE[durum[d]][0], f"{('1-5', '6-10', '11-15', '16+')[d]} arası" if d < 3 else "16 ve sonrası", SEVIYE[durum[d]][1]))
    return sonuc


def oyun_yeri():
    """Oyun öndeyse sol üst köşesi ve boyutu, değilse None"""
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = wintypes.HWND
    pencere, ad = u.GetForegroundWindow(), ctypes.create_unicode_buffer(64)
    u.GetClassNameW(wintypes.HWND(pencere), ad, 64)
    if ad.value != OYUN_SINIFI:
        return None
    n, r = wintypes.POINT(0, 0), wintypes.RECT()
    u.ClientToScreen(wintypes.HWND(pencere), ctypes.byref(n))
    u.GetClientRect(wintypes.HWND(pencere), ctypes.byref(r))
    return (n.x, n.y, r.right, r.bottom) if r.right >= 640 and r.bottom >= 360 else None  # simge durumundayken boyutu sıfırdır


def kartlar(m, kayit):
    """[(oyuncu, takım sırası, kaçıncı kart, takımdaki kart sayısı)]. Yerler oyunun kendi kaydından okunur, çünkü Riot rolleri vermez,
    tahminimiz yanlışsa bilgi başkasının kartına yazılırdı. Kayıt bu maça ait değilse ya da iki takımlı bir mod değilse None"""
    yer, sayi = {}, {"Order": 0, "Chaos": 0}
    for takim, no, sampiyon in re.findall(r"Team(Order|Chaos) (\d+)\).* Champion\((\w+)\)", kayit):
        yer[takim, sampiyon.lower()] = int(no)
        sayi[takim] = max(sayi[takim], int(no) + 1)
    sonuc = []
    for k in m["kisiler"]:
        takim = "Order" if k["takim"] == 100 else "Chaos"
        if k["anahtar"]:  # programın henüz tanımadığı yeni şampiyon atlanır
            if (takim, k["anahtar"].lower()) not in yer:
                return None
            sonuc.append((k, int(takim == "Chaos"), yer[takim, k["anahtar"].lower()], sayi[takim]))
    return sonuc if sonuc and max(sayi.values()) <= 5 else None


def oyun_kaydi():
    """Oyunun en son açılışta yazdığı kayıt dosyası"""
    try:
        return max((istemci.kilit_dosyasi().parent / "Logs" / "GameLogs").glob("*/*_r3dlog.txt")).read_text(encoding="utf-8", errors="ignore")
    except (OSError, ValueError):
        return ""


def kisi_lig(k, kuyruk=0):
    """(sıra, lig): maçın sırasındaki ligi, orada derecesi yoksa öbürü; derecesiz ya da gizliyse (None, {})"""
    sira = ("esnek", "solo") if kuyruk == 440 else ("solo", "esnek")
    ad = next((s for s in sira if (k["lig"] or {}).get(s)), None)
    return ad, k["lig"][ad] if ad else {}


def kisi_metni(k, kuyruk=0):
    """Bir oyuncunun kartına yazılacaklar; şampiyon, ad, rün ve büyüler kartta zaten var"""
    if k["lig"] is None:
        return ["Adını gizliyor"]
    ad, l = kisi_lig(k, kuyruk)
    n = l.get("g", 0) + l.get("m", 0)
    ayni, karsi = k["tanisik"]["ayni"], k["tanisik"]["karsi"]
    p = k["ustalik"]["puan"]
    return [x for x in (
        f"{l['ad']}, {l['lp']} LP" if l else "Derecesiz",
        n and f"%{100 * l['g'] / n:.0f} galibiyet, {n} maç" + (" (Esnek)" if ad == "esnek" and kuyruk != 440 else ""),
        f"Ustalık {k['ustalik']['seviye']}, " + (f"{p // 1000} bin puan" if p >= 1000 else f"{p} puan") if p else "Bu şampiyonla ilk maçı",
        not k["ben"] and (f"Birlikte {ayni[0]} G {ayni[1] - ayni[0]} M" if ayni[1] else karsi[1] and f"Ona karşı {karsi[0]} G {karsi[1] - karsi[0]} M")) if x]


def canli_oku():
    """Yükleme ekranı bilgisi: program açıksa ondan (Riot'a iki kez sorulmaz), değilse doğrudan. Henüz yoksa None"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{uygulama.PORT}/api/canli", timeout=60) as y:
            m = json.load(y)
    except urllib.error.HTTPError:
        return None
    except OSError:
        try:
            m = uygulama.canli_mac(canli.simdi())
        except (lolkoc.Hata, OSError):
            return None
    return m if m and m.get("kisiler") else None


def yaz(mesaj):
    """Takipçinin günlüğüne yazar; günlük yazılamıyorsa oyun üstü pencere bundan etkilenmez"""
    import takipci  # takipçi de bu modülü kullanır
    try:
        takipci.yaz(mesaj)
    except OSError:
        pass


def bir_kez(mesaj, yazilan=set()):
    """Saniyede birkaç kez yinelenebilen hatalar günlüğe bir kez yazılır"""
    if mesaj not in yazilan:
        yazilan.add(mesaj)
        yaz(mesaj)


def yukleme_oku(kutu):
    """Arka planda: Riot maçı yayımlayana ya da maç başlayana kadar dener, sonucu kutuya koyar."""
    bas, m = time.monotonic(), None
    while not kutu.get("bitti"):
        try:
            m = m or canli_oku()
            k = m and kartlar(m, oyun_kaydi())
            if k:
                kutu["kart"] = [(kisi_metni(kisi, m["kuyruk"]), LIG_RENK.get(kisi_lig(kisi, m["kuyruk"])[1].get("kume"), SOLUK), *yer) for kisi, *yer in k]
                yaz(f"yükleme ekranı bilgisi {time.monotonic() - bas:.0f}. saniyede hazır")
                return
        except Exception as e:  # tek bir bozuk yanıt bu maçın bilgisini tümden götürmesin
            m = None
            bir_kez(f"yükleme ekranı bilgisi okunamadı: {type(e).__name__}: {e}")
        time.sleep(3)


class Izleyici:
    """Oyunun verisini okur ve şeridin içeriğini hazırlar; arka planda çalışır, çizen yer yalnız son içeriği alır."""
    def __init__(self):
        self.hazir, self.hiz, self.icerik, self.basladi, self.son = None, CsHizi(), None, False, time.monotonic()

    def adim(self, veri):
        """Oyun bir an yanıt vermezse son içerik kalır, KOPUK saniye sonra kalkar"""
        if not veri:
            if time.monotonic() - self.son > KOPUK:
                self.icerik = None
            return
        self.son = time.monotonic()
        oyun = veri.get("gameData") or {}
        sn = oyun.get("gameTime", 0)
        self.basladi = self.basladi or sn >= 1
        aramda = oyun.get("mapNumber") == lolkoc.ARAM
        p = benim(veri) if sn >= 1 and (aramda or oyun.get("mapNumber") == 11) else None
        if not p:
            return
        if self.hazir is None:
            self.hazir = {"hedef": None, "cs": [], "olum": [], "kp": [], "seviye": None}  # biri okunamazsa her saniye yeniden denenmez, şerit onsuz açılır
            for oku_ in (aram_hazirlik,) if aramda else (lambda: hazirlik(lolkoc.yukle(100), p.get("position", "")), lambda: {"seviye": seviye_durumu(p)}):
                try:
                    self.hazir |= oku_()
                except Exception as e:
                    bir_kez(f"maç öncesi bilgi hazırlanamadı: {type(e).__name__}: {e}")
        oldurme = sum((x.get("scores") or {}).get("kills", 0) for x in veri["allPlayers"] if x.get("team") == p.get("team"))
        self.icerik = self.hazir["hedef"], aram_olculer(p, veri, sn, self.hazir) if aramda else olculer(p, sn, self.hazir, self.hiz, oldurme)

    def calis(self):
        while True:
            try:
                self.adim(oku())
            except Exception as e:
                bir_kez(f"maç verisi işlenemedi: {type(e).__name__}: {e}")
            time.sleep(1)


class Pencere:
    def __init__(self):
        katman.hazirla()
        self.yukleme, self.serit = katman.Katman(), katman.Katman()
        self.cizili = {}  # pencere -> üstünde çizili olan; değişmedikçe yeniden çizilmez

    def _bas(self, pencere, icerik, ciz):
        if self.cizili.get(pencere) != icerik or not pencere.acik:
            t, x, y = ciz()
            try:
                pencere.ciz(t, x, y)
            finally:
                t.sil()
            self.cizili[pencere] = icerik

    def goster(self, yer, hedef, olcu):
        """Sol üstte küçük bir panel: üstte maçın hedefi, altında olculer()"""
        o = max(.8, yer[3] / 1080)

        def ciz():
            c = katman.Tuval(1, 1)
            # Sütunlar rakam değiştikçe oynamasın diye en geniş değere göre açılır
            genis = [max(c.olc(ad, METIN, 12 * o)[0], c.olc(alt, METIN, 12 * o)[0], c.olc("00,0" if deger[0].isdigit() else "%100" if deger[0] == "%" else deger, YAZITIPI, 25 * o)[0]) for ad, deger, alt, _ in olcu]
            en = max(sum(genis) + 26 * o * (len(olcu) - 1), c.olc(hedef, YAZITIPI, 18 * o)[0] + 17 * o if hedef else 0)
            c.sil()
            ust = 36 * o if hedef else 0
            t = katman.Tuval(round(en + 28 * o), round(ust + 70 * o))
            t.panel(0, 0, t.w, t.h, UST, ALT_RENK, KENAR)
            if hedef:
                t.baklava(19 * o, 19 * o, 5 * o, ALTIN)
                t.yazi(31 * o, 19 * o, hedef, YAZITIPI, 18 * o, YAZI)
                t.dolgu(1, ust, t.w - 2, 1, CIZGI)
            x = 14 * o
            for i, ((ad, deger, alt, renk), g) in enumerate(zip(olcu, genis)):
                if i:
                    t.dolgu(x - 13 * o, ust + 13 * o, 1, 44 * o, CIZGI)
                t.yazi(x, ust + 14 * o, ad, METIN, 12 * o, SOLUK)
                t.yazi(x, ust + 34 * o, deger, YAZITIPI, 25 * o, renk)
                t.yazi(x, ust + 55 * o, alt, METIN, 12 * o, SOLUK)
                x += g + 26 * o
            return t, yer[0] + round(12 * o), yer[1] + round(12 * o)
        self._bas(self.serit, (yer, hedef, olcu), ciz)

    def yukleme_goster(self, yer, kart):
        """Her oyuncunun bilgisi kendi kartında, şampiyon adının üstünde; oyunun boyuna göre ölçeklenir"""
        x, y, en, boy = yer
        o = min(boy / 1080, en / 1920)

        def ciz():
            t = katman.Tuval(en, boy)
            h = (18 + 27 + 19 * (max(len(m) for m, *_ in kart) - 1)) * o  # kutular eşit boyda dursun
            for metin, renk, sira, i, n in kart:
                orta = en / 2 + (ORTA - 960 + ARA * (i - (n - 1) / 2)) * o
                ust = boy / 2 + (ALT + SIRA_ARASI * sira - 540) * o - h
                t.panel(orta - EN / 2 * o, ust, EN * o, h, UST, ALT_RENK, KENAR)
                t.dolgu(orta - EN / 2 * o, ust, EN * o, max(2, 3 * o), renk)  # ligin rengi
                satir = ust + (h - (27 + 19 * (len(metin) - 1)) * o) / 2 + o
                for j, m in enumerate(metin):
                    bicim = (YAZITIPI, 22 * o) if j == 0 else (METIN, max(9, 14 * o))
                    t.yazi(orta - min(t.olc(m, *bicim)[0], (EN - 12) * o) / 2, satir + (13 if j == 0 else 17 + 19 * j) * o, m, *bicim, SOLUK if j else renk, (EN - 12) * o)
            return t, x, y
        self._bas(self.yukleme, (yer, kart), ciz)

    def adim(self, yer, icerik, kart):
        """Oyun öndeyken içeriği olan pencereyi gösterir, öbürünü kapatır"""
        if yer and icerik:
            self.goster(yer, *icerik)
        else:
            self.serit.gizle()
        if yer and kart:
            self.yukleme_goster(yer, kart)
        else:
            self.yukleme.gizle()


def oyun_acik():
    import takipci
    return takipci.OYUN in takipci.calisanlar()


def calistir():
    """Oyun açık kaldıkça çalışır. Hatayla kapanırsa takipçi yeniden açar."""
    kilit = socket.socket()
    try:
        kilit.bind(("127.0.0.1", KILIT_PORT))
    except OSError:
        return  # zaten açık
    if not acik() or tam_ekran():
        return
    pencere, izle, kutu, hata, tur = None, Izleyici(), {}, 0, 0
    for is_, ek in ((izle.calis, ()), (yukleme_oku, (kutu,))):
        threading.Thread(target=is_, args=ek, daemon=True).start()
    while hata < 20:
        try:
            pencere = pencere or Pencere()
            if tur % 20 == 0:  # beş saniyede bir: maç bitti mi, ayar kapatıldı mı, üstümüze başka pencere çıktı mı
                if not oyun_acik() or not acik():
                    return
                pencere.serit.uste()
                pencere.yukleme.uste()
            kutu["bitti"] = izle.basladi
            pencere.adim(oyun_yeri(), izle.icerik, None if izle.basladi else kutu.get("kart"))
            katman.mesajlar()
            tur, hata = tur + 1, 0
            time.sleep(.25)
        except Exception as e:  # ekran kilitlenince ya da çözünürlük değişirken çizim bir süre başarısız olabilir
            hata += 1
            bir_kez(f"oyun üstü pencere çizilemedi: {type(e).__name__}: {e}")
            time.sleep(1)


if __name__ == "__main__":
    calistir()
