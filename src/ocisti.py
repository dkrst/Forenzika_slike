"""
Koji se dio JPEG datoteke smije odbaciti
========================================

Primjer uz predavanje "Analiza digitalnog zapisa".

Za obnavljanje slike dekoderu trebaju samo:

    SOI   pocetak slike
    DQT   kvantizacijske tablice      (bez njih slika ne postoji)
    SOF   dimenzije i uzorkovanje
    DHT   Huffmanove tablice
    SOS   + entropijski kodiran niz
    EOI   kraj slike

Sve ostalo su aplikacijski segmenti APPn (EXIF, JFIF, ICC, Adobe, XMP,
ugradena slicica) i komentari COM. Oni na piksele ne utjecu nimalo i
mogu se ukloniti bez traga na slici -- a upravo se zato na njih i ne
smije osloniti u forenzickoj analizi.

Pokretanje:
    python3 ocisti.py                       # ../slike/DSC_2326.JPG
    python3 ocisti.py neka_slika.jpg
"""

import struct
import sys

import numpy as np
from PIL import Image


def ocisti(d):
    """Vrati datoteku bez APPn i COM segmenata -- samo ono nuzno."""
    izlaz = bytearray(d[0:2])                  # SOI
    i = 2
    while i < len(d) - 1:
        oznaka = d[i + 1]
        if oznaka == 0xDA:                     # od SOS-a nadalje sve treba
            izlaz += d[i:]
            break
        duljina = struct.unpack(">H", d[i + 2:i + 4])[0]
        odbaci = (0xE0 <= oznaka <= 0xEF) or oznaka == 0xFE
        if not odbaci:
            izlaz += d[i:i + 2 + duljina]
        i += 2 + duljina
    return bytes(izlaz)


if __name__ == "__main__":

    if len(sys.argv) > 1:
        datoteka = sys.argv[1]
    else:
        datoteka = "../slike/DSC_2326.JPG"

    f = open(datoteka, "rb")
    d = f.read()
    f.close()

    nuzno = ocisti(d)

    f = open("ocisceno.jpg", "wb")
    f.write(nuzno)
    f.close()

    # Provjera: je li slika i dalje bajt po bajt ista?
    prije = np.array(Image.open(datoteka).convert("RGB"))
    poslije = np.array(Image.open("ocisceno.jpg").convert("RGB"))
    ista = np.array_equal(prije, poslije)

    print("izvorna datoteka : %9d bajtova" % len(d))
    print("samo nuzno       : %9d bajtova" % len(nuzno))
    print("odbaceno         : %9d bajtova  (%.2f %%)"
          % (len(d) - len(nuzno), 100.0 * (len(d) - len(nuzno)) / len(d)))
    print()
    print("slika je identicna:", ista)
    print("piksela:", prije.shape)
