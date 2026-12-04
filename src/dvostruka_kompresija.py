"""
Dvostruka kompresija i trag dvostruke kvantizacije
==================================================

Primjer uz predavanje "Analiza digitalnog zapisa", cjelina o analizi
DCT koeficijenata.

Slika se sprema dva puta, s kvantizacijskim koeficijentima Q1 pa Q2, a
zatim se iz datoteke citaju STVARNI kvantizirani DCT koeficijenti i
gleda im se histogram. Da parovi (Q1, Q2) budu tocno oni s predavanja,
koristi se ravnomjerna kvantizacijska tablica, u kojoj sve 64 vrijednosti
imaju isti iznos.

Program radi tri stvari:

  1. histogrami za cetiri para (Q1, Q2) -- tri rezima i slijepa tocka
  2. procjena primarnog Q1 iz dostiznih vrijednosti, s ogradama
  3. lokalizacija umetnutog podrucja po blokovima

Trazi: jpeglib, numpy, matplotlib, Pillow, scikit-image
    pip install jpeglib numpy matplotlib pillow scikit-image

Pokretanje:
    python3 dvostruka_kompresija.py
"""

import numpy as np

import jpeglib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
from skimage import color, data

# Frekvencije koje gledamo: nekoliko niskih AC koeficijenata. DC se ne
# gleda jer se kodira kao razlika, a visoke frekvencije su gotovo sve nule.
AC = (slice(1, 4), slice(1, 4))


# ---------------------------------------------------------------- osnovno

def ucitaj_osnovu(sirina=1600, visina=1200):
    """Testna fotografija u sivim razinama, dovoljno velika za statistiku."""
    siva = (color.rgb2gray(data.coffee()) * 255).astype(np.uint8)
    return Image.fromarray(siva).resize((sirina, visina))


def spremi(img, Q, putanja):
    """Spremi JPEG s ravnomjernom kvantizacijskom tablicom (sve vrijednosti Q).

    subsampling=0 znaci 4:4:4, da poduzorkovanje kroma ne mijesa rezultat.
    """
    img.save(putanja, qtables=[[int(Q)] * 64], subsampling=0)


def dvostruka_kompresija(img, Q1, Q2, putanja="dvostruko.jpg"):
    """Spremi s Q1, pa tu datoteku ponovno spremi s Q2."""
    spremi(img, Q1, "_prvi_prolaz.jpg")
    spremi(Image.open("_prvi_prolaz.jpg"), Q2, putanja)
    return putanja


def koeficijenti(putanja):
    """Kvantizirani DCT koeficijenti komponente Y, oblik (bh, bw, 8, 8)."""
    return jpeglib.read_dct(putanja).Y


def vrijednosti(putanja):
    """Apsolutne vrijednosti odabranih AC koeficijenata, kao jedan niz."""
    C = koeficijenti(putanja)
    return np.abs(C[:, :, AC[0], AC[1]].ravel())


# ---------------------------------------------------------------- histogrami

def slika_histograma(img, parovi, izlaz="p2_histogrami.png"):
    """Histogram AC koeficijenta za svaki par (Q1, Q2) -- reprodukcija
    cetiri slucaja s predavanja."""
    fig, osi = plt.subplots(2, 2, figsize=(12, 7))

    for os_, (Q1, Q2, opis) in zip(osi.ravel(), parovi):
        put = dvostruka_kompresija(img, Q1, Q2)
        v = vrijednosti(put)
        h = np.bincount(v, minlength=16)[:14]

        # Stupac je POTISNUT ako je bitno nizi od prosjeka svojih susjeda.
        # Kriterij "tocno nula" ne valja: medukorak u prostornoj domeni
        # razmaze malo vrijednosti i u zabranjene stupce.
        potisnuti = []
        for k in range(1, len(h) - 1):
            susjedi = (float(h[k - 1]) + float(h[k + 1])) / 2
            if susjedi > 0 and h[k] < 0.1 * susjedi:
                potisnuti.append(k)

        boje = ["#c47814" if k in potisnuti else "#6c60b0" for k in range(len(h))]
        os_.bar(range(len(h)), np.maximum(h, 0.5), color=boje,
                edgecolor="white", linewidth=0.6)
        os_.set_yscale("log")          # bez toga nulti stupac zagusi sve ostalo
        os_.set_ylim(0.5, max(h) * 3)
        os_.set_title("$Q_1$ = %d,  $Q_2$ = %d   --   %s" % (Q1, Q2, opis),
                      fontsize=11)
        os_.set_xlabel("$|$AC koeficijent$|$")
        os_.set_ylabel("broj blokova (log)")
        os_.set_xticks(range(len(h)))
        for strana in ("top", "right"):
            os_.spines[strana].set_visible(False)
        if potisnuti:
            os_.text(0.97, 0.92, "potisnuti stupci: %s" % potisnuti, ha="right",
                     transform=os_.transAxes, fontsize=9, color="#c47814")

    fig.suptitle("Trag dvostruke kvantizacije u histogramu AC koeficijenata",
                 fontsize=13)
    fig.tight_layout()
    fig.savefig(izlaz, dpi=130)
    plt.close(fig)
    print("  zapisano: %s" % izlaz)


# ---------------------------------------------------------------- procjena Q1

def dostizne(Q1, Q2, najvise):
    """Vrijednosti koje se MOGU pojaviti ako je koeficijent prije druge
    kvantizacije bio visekratnik Q1.

    Zaokruzivanje je od nule, kao u libjpegu, pa floor(x + 0.5).
    """
    k = np.arange(0, int(najvise * Q2 / Q1) + 3)
    return set(np.floor(k * Q1 / Q2 + 0.5).astype(int).tolist())


def udio_objasnjenog(v, Q1, Q2):
    """Koliki dio koeficijenata (bez nultog stupca) pada na dostizne vrijednosti."""
    v = v[v > 0]
    if v.size == 0:
        return 0.0
    return float(np.isin(v, list(dostizne(Q1, Q2, int(v.max())))).mean())


def procijeni_Q1(v, Q2, kandidati=range(1, 25), granica=0.99):
    """Procijeni primarni kvantizacijski koeficijent.

    Ideja: ako je pravi Q1 pogoden, SVE promatrane vrijednosti moraju biti
    dostizne, pa je udio objasnjenog oko 1. Za preveliki Q1 skup dostiznih
    vrijednosti je prerijedak i udio pada. Trazi se najveci Q1 koji sve jos
    objasnjava.

    Vrati (procjena, udjeli), gdje je procjena None kad dokaza nema.

    Za svaki Q1 <= Q2 korak k * Q1 / Q2 je manji ili jednak 1, pa
    zaokruzivanje pokrije SVAKI cijeli broj. Takav kandidat trivijalno
    objasnjava sve i ne govori nista. Zato rezultat jednak Q2 ne znaci
    "Q1 je bio Q2", nego "nema dokaza da je prva kvantizacija bila
    grublja od druge" -- bilo zato sto su tablice bile jednake (slijepa
    tocka), bilo zato sto je druga, grublja kvantizacija zatrla trag prve.
    """
    udjeli = {Q1: udio_objasnjenog(v, Q1, Q2) for Q1 in kandidati}
    dobri = [Q1 for Q1 in kandidati if udjeli[Q1] >= granica]
    if not dobri:
        return None, udjeli
    procjena = max(dobri)
    if procjena <= Q2 or procjena == max(kandidati):
        return None, udjeli
    return procjena, udjeli


def tablica_procjena(img, parovi):
    """Procjena Q1 za niz parova, s ocjenom pouzdanosti."""
    print("\n  %-3s %-3s %-7s %-7s %-12s %s"
          % ("Q1", "Q2", "procj.", "udio", "ishod", "napomena"))
    for Q1, Q2 in parovi:
        put = dvostruka_kompresija(img, Q1, Q2)
        v = vrijednosti(put)
        procjena, udjeli = procijeni_Q1(v, Q2)

        if Q1 == Q2:
            napomena = "slijepa tocka -- jednake tablice ne ostavljaju trag"
        elif Q1 < Q2:
            napomena = "Q1 < Q2 -- druga kvantizacija zatrla trag prve"
        elif Q1 % Q2 == 0:
            napomena = "Q1 visekratnik Q2 -- ciste praznine"
        elif (Q1 * 2) % Q2 == 0:
            napomena = "polucjelobrojni omjer -- zaokruzivanje dvosmisleno"
        else:
            napomena = "cijeli omjer -- trag slabiji od granice"

        if procjena == Q1:
            ishod = "tocno"
        elif procjena is None:
            ishod = "nema dokaza"
        else:
            ishod = "POGRESNO"
        print("  %-3d %-3d %-7s %-7.3f %-12s %s"
              % (Q1, Q2, str(procjena), udjeli[Q1], ishod, napomena))


# ---------------------------------------------------------------- lokalizacija

def lokaliziraj(img, Q1=8, Q2=4, okvir=(400, 250, 800, 550),
                izlaz="p2_lokalizacija.png"):
    """Umetni u dvostruko komprimiranu sliku dio koji je komprimiran samo
    jednom, pa ga nadi po blokovima.

    Kad je Q1 = 2 * Q2, dvostruko kvantizirani koeficijenti mogu biti samo
    PARNI. Umetnuti dio to ogranicenje nema, pa se trazi udio neparnih
    koeficijenata po bloku. Nikakva statistika nije potrebna.
    """
    spremi(img, Q1, "_prvi_prolaz.jpg")
    slozena = Image.open("_prvi_prolaz.jpg").copy()
    slozena.paste(img.crop(okvir), okvir[:2])      # dio bez prve kompresije
    spremi(slozena, Q2, "_slozena.jpg")

    C = koeficijenti("_slozena.jpg")
    ac = C[:, :, AC[0], AC[1]].reshape(C.shape[0], C.shape[1], -1)
    nenul = ac != 0
    neparni = (np.abs(ac) % 2 == 1) & nenul
    with np.errstate(invalid="ignore"):
        karta = neparni.sum(2) / nenul.sum(2)      # udio neparnih po bloku

    x0, y0, x1, y1 = okvir
    unutra = karta[y0 // 8:y1 // 8, x0 // 8:x1 // 8]
    maska = np.ones_like(karta, dtype=bool)
    maska[y0 // 8:y1 // 8, x0 // 8:x1 // 8] = False

    print("\n  umetnuto podrucje : udio neparnih %.3f" % np.nanmean(unutra))
    print("  ostatak slike     : udio neparnih %.3f" % np.nanmean(karta[maska]))
    print("  razdvojivost      : %.0f x"
          % (np.nanmean(unutra) / max(np.nanmean(karta[maska]), 1e-9)))

    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.6))
    a.imshow(np.array(Image.open("_slozena.jpg")), cmap="gray")
    a.set_title("slozena slika -- umetak se ne vidi", fontsize=11)
    a.axis("off")
    slika_karte = b.imshow(np.nan_to_num(karta), cmap="inferno", vmin=0, vmax=1)
    b.set_title("udio neparnih AC koeficijenata po bloku", fontsize=11)
    b.axis("off")
    fig.colorbar(slika_karte, ax=b, fraction=0.035)
    fig.tight_layout()
    fig.savefig(izlaz, dpi=130)
    plt.close(fig)
    print("  zapisano: %s" % izlaz)


# ---------------------------------------------------------------- glavni dio

if __name__ == "__main__":

    img = ucitaj_osnovu()

    print("1. HISTOGRAMI -- cetiri slucaja")
    slika_histograma(img, [
        (4, 4, "nema traga (slijepa tocka)"),
        (8, 4, "praznine"),
        (3, 4, "pomaknut maksimum"),
        (6, 4, "nepravilan uzorak"),
    ])

    print("\n2. PROCJENA PRIMARNOG Q1")
    tablica_procjena(img, [(4, 4), (8, 4), (3, 4), (6, 4), (5, 3), (9, 3),
                           (16, 4), (14, 7), (12, 5), (10, 4)])
    print("""
  Procjena je namjerno stroga: radije vrati "nema dokaza" nego pogresan
  broj. Pouzdano pogada kad je Q1 visekratnik Q2, jer tada nastaju ciste
  praznine. U ostalim slucajevima trag je slabiji od granice (0.99) ili
  ga uopce nema:

    - Q1 = Q2  -- slijepa tocka, jednake tablice ne ostavljaju trag
    - Q1 < Q2  -- druga, grublja kvantizacija zatre trag prve
    - 6/4, 10/4 -- polucjelobrojni omjeri, pola vrijednosti pada tocno na
      granicu zaokruzivanja, pa medukorak u prostornoj domeni odluci ishod

  Nizom granice metoda bi nasla i slabije tragove, ali bi pocela i
  izmisljati -- u forenzici je to losija pogreska.""")

    print("\n3. LOKALIZACIJA UMETNUTOG PODRUCJA")
    lokaliziraj(img)
