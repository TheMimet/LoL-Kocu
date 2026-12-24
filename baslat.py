"""Kurulu programın giriş noktası: "takipci" ile arka plan takipçisi, "serit" ile oyun içi şerit, değilse pencere."""
import sys

import serit
import takipci
import uygulama

if __name__ == "__main__":
    (takipci if "takipci" in sys.argv else serit if "serit" in sys.argv else uygulama).calistir()
