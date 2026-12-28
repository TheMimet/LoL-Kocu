"""Oyunun üstünde duran saydam pencere ve çizim yüzeyi, yalnız Windows'un kendi arayüzüyle (GDI+).

tkinter kullanılmaz: ilk penceresini kendiliğinden öne alır, oyundaysa klavye o an gider. Buradaki pencere hiç etkinleşmez,
tıklamayı ve klavyeyi alttaki programa bırakır.
"""
import ctypes
import time
from ctypes import wintypes

P, I, F = ctypes.c_void_p, ctypes.c_int, ctypes.c_float
user32, gdi32, gdiplus = (ctypes.WinDLL(x) for x in ("user32", "gdi32", "gdiplus"))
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
_siraya = _bagla(user32, "SetWindowPos", I, P, P, I, I, I, I, wintypes.UINT)
_mesaj_al = _bagla(user32, "PeekMessageW", I, P, P, wintypes.UINT, wintypes.UINT, wintypes.UINT)
_mesaj_ver = _bagla(user32, "DispatchMessageW", ctypes.c_ssize_t, P)
_dc = _bagla(gdi32, "CreateCompatibleDC", P, P)
_dc_sil = _bagla(gdi32, "DeleteDC", I, P)
_sec = _bagla(gdi32, "SelectObject", P, P, P)
_sil = _bagla(gdi32, "DeleteObject", I, P)


class Kutu(ctypes.Structure):
    _fields_ = [("x", F), ("y", F), ("w", F), ("h", F)]


class Nokta(ctypes.Structure):
    _fields_ = [("x", F), ("y", F)]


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
    """#rrggbb ya da saydamlığıyla #rrggbbaa"""
    return wintypes.DWORD(int(renk[7:] or "ff", 16) << 24 | int(renk[1:7], 16))


def hazirla():
    user32.SetProcessDpiAwarenessContext(P(-4))
    _g("GdiplusStartup", ctypes.byref(ctypes.c_size_t()), ctypes.byref(Baslat(1, None, 0, 0)), None)


class Tuval:
    """Çizim yüzeyi; zemin verilmezse saydamdır. Yazılarda y, satırın ortasıdır."""
    def __init__(self, w, h, zemin=None):
        self.w, self.h, self.fontlar = w, h, {}
        self.bit = _al("GdipCreateBitmapFromScan0", w, h, 0, 0xE200B, None)
        self.g = _al("GdipGetImageGraphicsContext", self.bit)
        _g("GdipSetTextRenderingHint", self.g, 3)
        _g("GdipSetInterpolationMode", self.g, 7)
        _g("GdipSetPixelOffsetMode", self.g, 2)
        _g("GdipSetSmoothingMode", self.g, 4)
        genel = _al("GdipStringFormatGetGenericTypographic")
        self.bicim = _al("GdipCloneStringFormat", genel)
        _g("GdipSetStringFormatFlags", self.bicim, 0x1000)  # tek satır
        _g("GdipSetStringFormatTrimming", self.bicim, 3)  # sığmayan yazı üç noktayla biter
        if zemin:
            self.dolgu(0, 0, w, h, zemin)

    def dolgu(self, x, y, w, h, renk):
        f = _al("GdipCreateSolidFill", _argb(renk))
        _g("GdipFillRectangleI", self.g, f, round(x), round(y), round(w), round(h))
        _g("GdipDeleteBrush", f)

    def panel(self, x, y, w, h, ust, alt, kenar):
        """Yukarıdan aşağı renk geçişli, ince kenarlı kutu"""
        x, y, w, h = round(x), round(y), round(w), round(h)
        f = _al("GdipCreateLineBrush", ctypes.byref(Nokta(x, y - 1)), ctypes.byref(Nokta(x, y + h + 1)), _argb(ust), _argb(alt), 0)
        _g("GdipFillRectangleI", self.g, f, x, y, w, h)
        _g("GdipDeleteBrush", f)
        for k in ((x, y, w, 1), (x, y + h - 1, w, 1), (x, y + 1, 1, h - 2), (x + w - 1, y + 1, 1, h - 2)):
            self.dolgu(*k, kenar)

    def baklava(self, x, y, r, renk):
        """Ortası (x, y) olan eşkenar dörtgen"""
        f = _al("GdipCreateSolidFill", _argb(renk))
        _g("GdipFillPolygon", self.g, f, (Nokta * 4)((x, y - r), (x + r, y), (x, y + r), (x - r, y)), 4, 0)
        _g("GdipDeleteBrush", f)

    def resim(self, dosya, x, y, w, h):
        """Resim dosyasını kutuya sığdırarak çizer"""
        r = _al("GdipLoadImageFromFile", ctypes.c_wchar_p(dosya))
        try:
            _g("GdipDrawImageRectI", self.g, r, round(x), round(y), round(w), round(h))
        finally:
            _g("GdipDisposeImage", r)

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

    def sil(self):
        for f in self.fontlar.values():
            _g("GdipDeleteFont", f)
        _g("GdipDeleteStringFormat", self.bicim)
        _g("GdipDeleteGraphics", self.g)
        _g("GdipDisposeImage", self.bit)


class Katman:
    """Her zaman üstte duran, hiç etkinleşmeyen pencere"""
    def __init__(self):
        self.acik = False
        self.no = _pencere(STIL, "Static", "LoL Koçu", 0x80000000, 0, 0, 1, 1, None, None, None, None)
        if not self.no:
            raise ctypes.WinError()

    def ciz(self, tuval, x, y):
        """Tuvali pencereye basar ve pencereyi (odağı almadan) gösterir"""
        bit = P()
        _g("GdipCreateHBITMAPFromBitmap", tuval.bit, ctypes.byref(bit), wintypes.DWORD(0))
        dc = _dc(None)
        eski = _sec(dc, bit)
        oldu = self._bas(255 if self.acik else 0, ctypes.byref(wintypes.POINT(x, y)), ctypes.byref(wintypes.SIZE(tuval.w, tuval.h)), dc, ctypes.byref(wintypes.POINT(0, 0)))
        _sec(dc, eski)
        _dc_sil(dc)
        _sil(bit)
        if not oldu:
            raise OSError("pencere çizilemedi")
        if not self.acik:
            self.acik = True
            _goster(self.no, 4)  # SW_SHOWNOACTIVATE
            self.uste()
            for i in range(1, 7):  # birden belirmesin
                self._bas(255 * i // 6)
                time.sleep(.02)

    def _bas(self, opaklik, yer=None, boyut=None, dc=None, bas=None):
        return _katmanla(self.no, None, yer, boyut, dc, bas, 0, (ctypes.c_ubyte * 4)(0, 0, opaklik, 1), 2)

    def uste(self):
        """Sonradan açılan başka bir üst pencerenin altında kaldıysa yeniden öne alır; yerini, boyunu ve odağı değiştirmez"""
        if self.acik:
            _siraya(self.no, P(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x200)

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
