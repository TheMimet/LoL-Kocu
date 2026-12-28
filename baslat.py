"""Kurulu programın giriş noktası: "takipci" ile arka plan takipçisi, "serit" ile oyun içi şerit, "secim" ile şampiyon seçimi penceresi, değilse pencere."""
import sys

import secim
import serit
import takipci
import uygulama

if __name__ == "__main__":
    next((m for ad, m in (("takipci", takipci), ("serit", serit), ("secim", secim)) if ad in sys.argv), uygulama).calistir()
