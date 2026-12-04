"""
Korak 2: trag dvostruke kompresije
==================================

Drugi od pet primjera uz predavanje "Analiza digitalnog zapisa".

Istu sliku spremamo na dva nacina:

    jednom   -- samo s Q2
    dvaput   -- prvo s Q1, pa tu datoteku jos jednom s Q2

U oba slucaja zadnja kvantizacija je ista, pa su i tablice u datoteci
iste. Razlika se vidi tek u histogramu koeficijenata.

Trazi: pip install jpeglib pillow scikit-image numpy matplotlib

Pokretanje:
    python3 dk2_praznine.py
"""

import numpy as np
import jpeglib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
from skimage import color, data

Q1 = 8       # prva kompresija  (grublja)
Q2 = 4       # druga kompresija (finija)


def spremi(slika, Q, putanja):
    """Spremi JPEG s ravnomjernom kvantizacijskom tablicom."""
    slika.save(putanja, qtables=[[Q] * 64], subsampling=0)


def histogram(putanja):
    """Histogram apsolutnih vrijednosti nekoliko niskih AC koeficijenata."""
    C = jpeglib.read_dct(putanja).Y
    v = np.abs(C[:, :, 1:4, 1:4].ravel())
    return np.bincount(v, minlength=14)[:14]


# --- napravimo obje datoteke -------------------------------------------

siva = (color.rgb2gray(data.coffee()) * 255).astype(np.uint8)
slika = Image.fromarray(siva).resize((1600, 1200))

spremi(slika, Q2, "WORK/Q2.jpg")                 # samo jedna kompresija

spremi(slika, Q1, "WORK/Q1.jpg")                 # prva kompresija
spremi(Image.open("WORK/Q1.jpg"), Q2, "WORK/Q1Q2.jpg")  # druga kompresija

h1 = histogram("WORK/Q2.jpg")
h2 = histogram("WORK/Q1Q2.jpg")

# --- usporedimo --------------------------------------------------------

print("Q1 = %d, Q2 = %d\n" % (Q1, Q2))
print("  |AC|   jednom   dvaput")
for k in range(14):
    oznaka = "  <-- prazno" if h2[k] < 0.1 * h1[k] else ""
    print("  %4d %8d %8d%s" % (k, h1[k], h2[k], oznaka))

print("""
Kod jednostruke kompresije histogram glatko pada. Kod dvostruke su
neparne vrijednosti prakticki prazne, jer je Q1 / Q2 = %d: nakon prve
kvantizacije koeficijenti su bili visekratnici %d, pa podijeljeni s %d
mogu dati samo parne brojeve.

Stupci nisu TOCNO nula jer slika izmedu dviju kompresija prolazi
inverzni DCT, zaokruzivanje na cijele brojeve i odsijecanje u raspon
[0, 255], pa se pokoja vrijednost razmaze i u zabranjeni stupac."""
      % (Q1 // Q2, Q1, Q2))

