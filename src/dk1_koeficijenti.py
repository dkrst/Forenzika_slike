"""
Korak 1: sto je kvantizirani DCT koeficijent
============================================

Prvi od pet primjera (dk = dvostruka kompresija) uz predavanje
"Analiza digitalnog zapisa".

Ovdje jos nema nikakve dvostruke kompresije. Cilj je samo vidjeti
brojeve s kojima cemo dalje raditi: ono sto je stvarno zapisano u
JPEG datoteci nisu pikseli, nego CIJELI BROJEVI dobiveni dijeljenjem
DCT koeficijenata kvantizacijskom tablicom.

Trazi: pip install jpeglib pillow scikit-image numpy

Pokretanje:
    python3 dk1_koeficijenti.py
"""

import numpy as np
import jpeglib
from PIL import Image
from skimage import color, data

Q = 8        # ravnomjerna tablica: svih 64 vrijednosti jednake

# --- 1. napravimo JPEG sa zadanom kvantizacijskom tablicom -------------

siva = (color.rgb2gray(data.coffee()) * 255).astype(np.uint8)
slika = Image.fromarray(siva)
slika.save("WORK/korak1.jpg", qtables=[[Q] * 64], subsampling=0)

print("slika %d x %d, spremljena s ravnomjernom tablicom Q = %d"
      % (slika.width, slika.height, Q))

from kvantizacijske_tablice import kvantizacijske_tablice
kvantizacijske_tablice('WORK/korak1.jpg')

# --- 2. procitajmo sto je zapisano u datoteci --------------------------

jpg = jpeglib.read_dct("WORK/korak1.jpg")
C = jpg.Y                     # oblik (blokova_po_visini, blokova_po_sirini, 8, 8)
tablica = np.array(jpg.qt)[0]

# print("\nkvantizacijska tablica iz datoteke, prvi redak:", tablica[0].tolist())
print("koeficijenti: oblik %s, tip %s" % (C.shape, C.dtype))
print("ukupno blokova: %d" % (C.shape[0] * C.shape[1]))

# --- 3. pogledajmo jedan blok ------------------------------------------

blok = C[20, 30]
print("\nkvantizirani koeficijenti bloka (20, 30):")
for redak in blok:
    print("   " + " ".join("%5d" % v for v in redak))

print("\nnula u bloku: %d od 64" % int((blok == 0).sum()))

# --- 4. dekvantizacija: mnozenje s tablicom ----------------------------

print("\ndekvantizirano (koeficijent x %d), prva tri retka:" % Q)
for redak in (blok * tablica):
    print("   " + " ".join("%6d" % v for v in redak))

print("""
Primijeti dvoje.

Koeficijenti su cijeli brojevi: dijeljenje tablicom i zaokruzivanje
vec se dogodilo, i to je jedini korak u JPEG-u u kojem se informacija
nepovratno gubi.

Velika vecina ih je nula, i to u donjem desnom dijelu bloka, gdje su
visoke frekvencije. Zato se zig-zag redoslijedom i kodiranjem duljine
niza dobije tako dobro sazimanje.

U koraku 2 gledamo sto se s tim brojevima dogodi kad sliku spremimo
jos jednom.""")
