import unittest

import takipci
from takipci import ISTEMCI, OYUN, Takip


class TakipTesti(unittest.TestCase):
    def test_istemci_acilinca_bir_kez_acar(self):
        t = Takip()
        self.assertEqual(t.adim(set(), 0), [])
        self.assertEqual(t.adim({ISTEMCI}, 4), ["ac"])
        self.assertEqual(t.adim({ISTEMCI}, 8), [])
        t.adim(set(), 12)
        self.assertEqual(t.adim({ISTEMCI}, 16), ["ac"])

    def test_mac_surerken_serit_istenir_hakki_bitince_istenmez(self):
        t = Takip()
        self.assertEqual(t.adim({ISTEMCI}, 0), ["ac"])
        self.assertEqual([t.adim({ISTEMCI, OYUN}, s) for s in (4, 8)], [["serit"], ["serit"]])  # açıksa calistir() ikincisini açmaz
        t.serit = 0
        self.assertEqual(t.adim({ISTEMCI, OYUN}, 12), [])
        t.adim({ISTEMCI}, 16)
        self.assertEqual(t.adim({ISTEMCI, OYUN}, 20), ["serit"])  # yeni maç

    def test_mac_bitince_uc_kez_dener(self):
        t = Takip()
        t.adim({ISTEMCI, OYUN}, 0)
        zaman = [s for s in range(4, 1000, 4) if "indir" in t.adim({ISTEMCI}, s)]
        self.assertEqual(zaman, [64, 184, 424])

    def test_calisan_programlar_okunur(self):
        self.assertTrue({"explorer.exe", "python.exe"} & takipci.calisanlar())


if __name__ == "__main__":
    unittest.main()
