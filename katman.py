"""Oyunun üstünde duran saydam pencere ve çizim yüzeyi, yalnız Windows'un kendi arayüzüyle (GDI+).

tkinter kullanılmaz: ilk penceresini kendiliğinden öne alır, oyundaysa klavye o an gider. Buradaki pencere hiç etkinleşmez,
tıklamayı ve klavyeyi alttaki programa bırakır.
"""
import ctypes
from ctypes import wintypes

P, I, F = ctypes.c_void_p, ctypes.c_int, ctypes.c_float
user32, gdi32, gdiplus, shlwapi = (ctypes.WinDLL(x) for x in ("user32", "gdi32", "gdiplus", "shlwapi"))
# en üstte, tıklama geçer, görev çubuğunda yok, katmanlı, etkinleşmez
STIL = 0x8 | 0x20 | 0x80 | 0x80000 | 0x8000000


def _bagla(dll, ad, donus, *tipler):
    f = getattr(dll, ad)
    f.restype, f.argtypes = donus, tipler
    return f


_pencere = _bagla(user32, "CreateWindowExW", P, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, I, I, I, I, P, P, P, P)
_goster = _bagla(user32, "ShowWindow", I, P, I)
_yok_et = _bagla(user32, "DestroyWindow", I, P)
_katmanla = _bagla(user32, "UpdateLayeredWindow", I, P, P, P, P, P, P, wintypes.DWORD, P, wintypes.DWORD)
_mesaj_al = _bagla(user32, "PeekMessageW", I, P, P, wintypes.UINT, wintypes.UINT, wintypes.UINT)
_mesaj_ver = _bagla(user32, "DispatchMessageW", ctypes.c_ssize_t, P)
_dc = _bagla(gdi32, "CreateCompatibleDC", P, P)
_dc_sil = _bagla(gdi32, "DeleteDC", I, P)
_sec = _bagla(gdi32, "SelectObject", P, P, P)
_sil = _bagla(gdi32, "DeleteObject", I, P)
_akis = _bagla(shlwapi, "SHCreateMemStream", P, ctypes.c_char_p, wintypes.UINT)


class Kutu(ctypes.Structure):
    _fields_ = [("x", F), ("y", F), ("w", F), ("h", F)]


class Baslat(ctypes.Structure):
    _fields_ = [("surum", wintypes.UINT), ("geri", P), ("a", I), ("b", I)]


def _g(ad, *deger):
    """GDI+ çağrısı; sayılar tam sayı, F(...) ondalıktır."""
    kod = getattr(gdiplus, ad)(*deger)
    if kod:
        raise OSError(f"{ad}: {kod}")


def _al(ad, *deger):
    """Son parametresinde nesne döndüren GDI+ çağrısı"""
    n = P()
    _g(ad, *deger, ctypes.byref(n))
    return n


def _argb(renk):
    return wintypes.DWORD(0xFF000000 | int(renk[1:], 16))


def hazirla():
    user32.SetProcessDpiAwarenessContext(P(-4))
    _g("GdiplusStartup", ctypes.byref(ctypes.c_size_t()), ctypes.byref(Baslat(1, None, 0, 0)), None)


class Tuval:
    """Çizim yüzeyi. Yazı ve resimlerde y, satırın ortasıdır."""
    def __init__(self, w, h, zemin):
        self.w, self.h, self.fontlar = w, h, {}
        self.bit = _al("GdipCreateBitmapFromScan0", w, h, 0, 0xE200B, None)
        self.g = _al("GdipGetImageGraphicsContext", self.bit)
        _g("GdipSetTextRenderingHint", self.g, 3)
        _g("GdipSetInterpolationMode", self.g, 7)
        _g("GdipSetPixelOffsetMode", self.g, 2)
        genel = _al("GdipStringFormatGetGenericTypographic")
        self.bicim = _al("GdipCloneStringFormat", genel)
        _g("GdipSetStringFormatFlags", self.bicim, 0x1000)  # tek satır
        _g("GdipSetStringFormatTrimming", self.bicim, 3)  # sığmayan yazı üç noktayla biter
        self.dolgu(0, 0, w, h, zemin)

    def dolgu(self, x, y, w, h, renk):
        f = _al("GdipCreateSolidFill", _argb(renk))
        _g("GdipFillRectangleI", self.g, f, round(x), round(y), round(w), round(h))
        _g("GdipDeleteBrush", f)

    def _font(self, aile, boy):
        if (aile, boy) not in self.fontlar:
            try:
                a = _al("GdipCreateFontFamilyFromName", ctypes.c_wchar_p(aile), None)
            except OSError:  # yazı tipi yüklü değil
                a = _al("GdipCreateFontFamilyFromName", ctypes.c_wchar_p("Segoe UI"), None)
            self.fontlar[aile, boy] = _al("GdipCreateFont", a, F(boy), 0, 2)
            _g("GdipDeleteFontFamily", a)
        return self.fontlar[aile, boy]

    def olc(self, metin, aile, boy):
        """Yazının (eni, boyu)"""
        k = Kutu()
        _g("GdipMeasureString", self.g, ctypes.c_wchar_p(metin), -1, self._font(aile, boy), ctypes.byref(Kutu(0, 0, 4000, 200)), self.bicim, ctypes.byref(k), None, None)
        return k.w, k.h

    def yazi(self, x, y, metin, aile, boy, renk, en=4000):
        """Yazar, bittiği x'i döndürür"""
        w, h = self.olc(metin, aile, boy)
        f = _al("GdipCreateSolidFill", _argb(renk))
        _g("GdipDrawString", self.g, ctypes.c_wchar_p(metin), -1, self._font(aile, boy), ctypes.byref(Kutu(x, y - h / 2, min(en, w + 2), h + 1)), self.bicim, f)
        _g("GdipDeleteBrush", f)
        return x + min(w, en)

    def resim(self, x, y, png, boy):
        akis = _akis(png, len(png))
        try:
            r = _al("GdipLoadImageFromStream", P(akis))
        except OSError:  # bozuk resim boş kalır
            r = None
        if r:
            _g("GdipDrawImageRectI", self.g, r, round(x), round(y - boy / 2), round(boy), round(boy))
            _g("GdipDisposeImage", r)
        ctypes.WINFUNCTYPE(ctypes.c_ulong)(2, "Release")(P(akis))

    def sil(self):
        for f in self.fontlar.values():
            _g("GdipDeleteFont", f)
        _g("GdipDeleteStringFormat", self.bicim)
        _g("GdipDeleteGraphics", self.g)
        _g("GdipDisposeImage", self.bit)


class Katman:
    """Her zaman üstte duran, hiç etkinleşmeyen pencere"""
    def __init__(self, opaklik):
        self.opaklik, self.acik = round(255 * opaklik), False
        self.no = _pencere(STIL, "Static", "LoL Koçu", 0x80000000, 0, 0, 1, 1, None, None, None, None)
        if not self.no:
            raise ctypes.WinError()

    def ciz(self, tuval, x, y):
        """Tuvali pencereye basar ve pencereyi (odağı almadan) gösterir"""
        bit = P()
        _g("GdipCreateHBITMAPFromBitmap", tuval.bit, ctypes.byref(bit), wintypes.DWORD(0))
        dc = _dc(None)
        eski = _sec(dc, bit)
        karisim = (ctypes.c_ubyte * 4)(0, 0, self.opaklik, 1)
        _katmanla(self.no, None, ctypes.byref(wintypes.POINT(x, y)), ctypes.byref(wintypes.SIZE(tuval.w, tuval.h)), dc, ctypes.byref(wintypes.POINT(0, 0)), 0, karisim, 2)
        _sec(dc, eski)
        _dc_sil(dc)
        _sil(bit)
        if not self.acik:
            self.acik = True
            _goster(self.no, 4)  # SW_SHOWNOACTIVATE

    def gizle(self):
        if self.acik:
            self.acik = False
            _goster(self.no, 0)

    def yok_et(self):
        _yok_et(self.no)


def mesajlar():
    """Windows'un pencereye gönderdiklerini işler; arada bir çağrılmazsa pencere yanıt vermiyor sayılır"""
    m = wintypes.MSG()
    while _mesaj_al(ctypes.byref(m), None, 0, 0, 1):
        _mesaj_ver(ctypes.byref(m))
