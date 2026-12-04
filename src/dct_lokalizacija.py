"""
Gdje je slika mijenjana
=======================

Primjer uz predavanje "Analiza digitalnog zapisa", nastavak na
dk1 - dk3.

Dosad smo o cijeloj slici odgovarali s da ili ne. Isti racun proveden
po blokovima daje KARTU i pokazuje gdje je manipulacija.

Postupak slaganja krivotvorine:

    1. cijela slika prode prvu kompresiju s Q1
    2. u nju se zalijepi dio koji tu kompresiju NIJE prosao
    3. sve se sprema s Q2

Kad je Q1 = 2 * Q2, dvostruko kvantizirani koeficijenti mogu biti samo
PARNI. Umetnuti dio to ogranicenje nema. Dovoljno je po bloku
prebrojati udio neparnih koeficijenata -- nikakva statistika.

Trazi: pip install jpeglib pillow scikit-image numpy matplotlib

Pokretanje:
    python3 dct_lokalizacija.py
"""

import numpy as np
import jpeglib
import matplotlib.pyplot as plt
from PIL import Image
from skimage import color, data

Q1, Q2 = 8, 4                      # omjer 2 -> dvostruko kvantizirano je parno
OKVIR = (400, 250, 800, 550)       # gdje lijepimo (lijevo, gore, desno, dolje)


def spremi(slika, Q, putanja):
    """Spremi JPEG s ravnomjernom kvantizacijskom tablicom."""
    slika.save(putanja, qtables=[[Q] * 64])


# --- 1. slozimo krivotvorinu -------------------------------------------

siva = (color.rgb2gray(data.coffee()) * 255).astype(np.uint8)
izvor = Image.fromarray(siva).resize((1200, 800))

spremi(izvor, Q1, "WORK/Q1.jpg")
slozena = Image.open("WORK/Q1.jpg").copy()
slozena.paste(izvor.crop(OKVIR), OKVIR[:2])      # dio bez prve kompresije
spremi(slozena, Q2, "WORK/slozena.jpg")

# --- 2. po blokovima izracunamo udio neparnih --------------------------

C = jpeglib.read_dct("WORK/slozena.jpg").Y
ac = C[:, :, 1:4, 1:4].reshape(C.shape[0], C.shape[1], -1)

izdvoji = C[:, :, 1:4, 1:4]                      # (redaka, stupaca, 3, 3)
# Tih devet brojeva slozimo u jedan niz, da se poslije mogu zbrojiti
# po bloku jednim sum(2). Raspored unutar bloka nas vise ne zanima.
ac = izdvoji.reshape(C.shape[0], C.shape[1], -1)  # (redaka, stupaca, 9)

nenul = ac != 0                                  # nule ne govore nista
neparni = (np.abs(ac) % 2 == 1) & nenul
with np.errstate(invalid="ignore"):
    karta = neparni.sum(axis=2) / nenul.sum(axis=2)

# --- 3. koliko se podrucja razlikuju -----------------------------------

x0, y0, x1, y1 = OKVIR
unutra = karta[y0 // 8:y1 // 8, x0 // 8:x1 // 8]
maska = np.ones_like(karta, dtype=bool)
maska[y0 // 8:y1 // 8, x0 // 8:x1 // 8] = False
izvan = karta[maska]

print("Q1 = %d, Q2 = %d\n" % (Q1, Q2))
print("karta ima %d x %d blokova" % karta.shape)
print("umetnuto podrucje : udio neparnih %.3f" % np.nanmean(unutra))
print("ostatak slike     : udio neparnih %.3f" % np.nanmean(izvan))
print("razdvojivost      : %.0f puta"
      % (np.nanmean(unutra) / max(np.nanmean(izvan), 1e-9)))

print("""
Na fotografiji se umetak ne vidi. Na karti je pravokutnik koji svijetli.

Vrijedi primijetiti i obrnuto: svijetlo podrucje je ono koje je
komprimirano SAMO JEDNOM, dakle dio koji je dodan nakon sto je ostatak
vec bio JPEG. Karta ne pokazuje "gdje je krivotvorina" nego "gdje se
povijest kompresije razlikuje od okoline" -- a to treba znati tumaciti.""")

# --- 4. slika ----------------------------------------------------------

fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.6))
a.imshow(np.array(Image.open("WORK/slozena.jpg")), cmap="gray")
a.set_title("slozena slika -- umetak se ne vidi")
a.axis("off")
prikaz = b.imshow(np.nan_to_num(karta), cmap="inferno", vmin=0, vmax=1)
b.set_title("udio neparnih AC koeficijenata po bloku")
b.axis("off")
fig.colorbar(prikaz, ax=b, fraction=0.035)
fig.tight_layout()
fig.savefig("WORK/dct_lokalizacija.png", dpi=130)
print("\nzapisano: dct_lokalizacija.png")

# Ne radi ako ste na server spojeni sa ssh - nema di prikazat
plt.show()
