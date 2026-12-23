"""Kurulu programın giriş noktası: "takipci" ile arka plan takipçisi, değilse pencere."""
import sys

import takipci
import uygulama

if __name__ == "__main__":
    (takipci if "takipci" in sys.argv else uygulama).calistir()
