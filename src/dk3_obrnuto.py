"""
Korak 3: sto ako je prva kompresija bila FINIJA
===============================================

Treci primjer uz predavanje "Analiza digitalnog zapisa".

Isti kod kao u koraku 2, samo su Q1 i Q2 zamijenjeni:

    korak 2:  Q1 = 8, Q2 = 4   prva kompresija grublja od druge
    korak 3:  Q1 = 4, Q2 = 8   prva kompresija finija od druge

Pitanje je ostaje li trag i u tom slucaju.

Trazi: pip install jpeglib pillow scikit-image numpy

Pokretanje:
    python3 dk3_obrnuto.py
"""

import numpy as np
import jpeglib
import matplotlib.pyplot as plt
from PIL import Image
from skimage import color, data

Q1 = 4       # prva kompresija  (finija)
Q2 = 8       # druga kompresija (grublja)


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

print("Q1 = %d, Q2 = %d   (prva kompresija finija od druge)\n" % (Q1, Q2))
print("  |AC|   jednom   dvaput   omjer")
for k in range(14):
    omjer = h2[k] / h1[k] if h1[k] else float("nan")
    oznaka = "  <-- odstupa" if h1[k] > 100 and abs(omjer - 1) > 0.1 else ""
    print("  %4d %8d %8d   %5.2f%s" % (k, h1[k], h2[k], omjer, oznaka))

praznih = sum(1 for k in range(1, 14) if h1[k] > 100 and h2[k] < 0.1 * h1[k])
print("\n  praznih stupaca: %d" % praznih)

print("""
Praznina nema. To je ocekivano: praznine nastaju kad su koeficijenti
prije druge kvantizacije bili visekratnici necega VECEG od Q2, pa neke
vrijednosti postaju nedostizne. Ovdje je Q1 manji od Q2, dakle prva
kvantizacija je bila finija, a druga, grublja, preko nje prijede i
zatre joj trag.

Ipak, histogram nije posve isti: nulti stupac je osiromasen, a prvi
je nabujao za oko 30 posto.

Razlog je zaokruzivanje. Q1 / Q2 = %.1f, pa visekratnici Q1 nakon
dijeljenja s Q2 padaju ovako:

     0 x 4 =  0  ->  0.0  ->  0
     1 x 4 =  4  ->  0.5  ->  1     granica, zaokruzi se od nule
     2 x 4 =  8  ->  1.0  ->  1
     3 x 4 = 12  ->  1.5  ->  2     granica
     4 x 4 = 16  ->  2.0  ->  2

U stupac 0 stize samo JEDNA izvorna razina, a u svaki sljedeci po
DVIJE. Zato nula gubi, a ostali dobivaju. To je upravo ono sto se na
predavanju vidi kao pomaknut maksimum.

(U idealiziranom racunu dobitak je ravnomjeran, oko 7 posto na svim
stupcima iznad nule. Da je u stvarnoj slici gotovo sav skupljen u
prvom stupcu, zasluzan je medukorak u prostornoj domeni: inverzni DCT,
zaokruzivanje na cijele brojeve i odsijecanje u raspon [0, 255].)

Zakljucak za forenzicku praksu: smjer je bitan. Grublja pa finija
kompresija ostavlja ociti trag (korak 2), finija pa grublja gotovo
nikakav. Izostanak traga zato NE znaci da slika nije dvaput
komprimirana.""" % (Q1 / Q2))

# --- slika -------------------------------------------------------------

# Prva dva grafa su isti prikaz kao u koraku 2, da se moze usporediti.
# Treci pokazuje omjer, jer je odstupanje ovdje premaleno da bi se
# vidjelo iz samih histograma.

fig, (a, b, c) = plt.subplots(1, 3, figsize=(15, 4))

for os_, h, naslov in ((a, h1, "jednom (Q2 = %d)" % Q2),
                       (b, h2, "dvaput (Q1 = %d, pa Q2 = %d)" % (Q1, Q2))):
    os_.bar(range(len(h)), np.maximum(h, 0.5), color="#6c60b0")
    os_.set_yscale("log")          # inace nulti stupac zagusi prikaz
    os_.set_ylim(0.5, max(h1.max(), h2.max()) * 3)
    os_.set_title(naslov)
    os_.set_xlabel("$|$AC koeficijent$|$")
    os_.set_xticks(range(len(h)))
    for strana in ("top", "right"):
        os_.spines[strana].set_visible(False)

a.set_ylabel("broj koeficijenata (log)")

omjeri = [h2[k] / h1[k] if h1[k] else np.nan for k in range(len(h1))]
boje = ["#c47814" if abs(o - 1) > 0.1 else "#6c60b0" for o in omjeri]
c.bar(range(len(omjeri)), omjeri, color=boje)
c.axhline(1.0, color="black", lw=1)
c.set_title("omjer dvaput / jednom")
c.set_xlabel("$|$AC koeficijent$|$")
c.set_ylabel("omjer")
c.set_xticks(range(len(omjeri)))
for strana in ("top", "right"):
    c.spines[strana].set_visible(False)

fig.tight_layout()
fig.savefig("WORK/dk3_histogram.png", dpi=130)
print("\nzapisano: dk3_histogram.png")

# Ne radi ako ste na server spojeni sa ssh - nema di prikazat
plt.show()
