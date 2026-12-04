"""
Karta segmenata JPEG datoteke
=============================

Najmanji primjer uz predavanje "Analiza digitalnog zapisa".

JPEG datoteka nije samo niz bitova koji izlazi iz entropijskog kodera.
Ona je slijed SEGMENATA. Svaki segment pocinje OZNAKOM (marker), a oznaka
je bajt 0xFF iza kojeg slijedi bajt razlicit od nule.

Ovaj program prolazi kroz datoteku bajt po bajt i ispisuje gdje koji
segment pocinje i koliko je dugacak.

Pokretanje:
    python3 segmenti.py                      # ../slike/DSC_2326.JPG
    python3 segmenti.py neka_slika.jpg

Ili interaktivno, ucitavanjem slike i pozivom funkcije:
    from segmenti import ispisi_segmente
    d = open('neka_slika.jpg', 'rb').read()
    ispisi_segmente(d)

Potpuniji primjer (tablice, procjena kvalitete, pokusi) je u
anatomija_jpeg.py.
"""

import struct
import sys

# ---------------------------------------------------------------- oznake

# Imena oznaka koje nas zanimaju. Drugi bajt oznake je kljuc.
IME = {
    0xD8: "SOI    pocetak slike",
    0xD9: "EOI    kraj slike",
    0xC0: "SOF0   zaglavlje slike (baseline)",
    0xC2: "SOF2   zaglavlje slike (progresivni)",
    0xC4: "DHT    Huffmanova tablica",
    0xDB: "DQT    kvantizacijska tablica",
    0xDA: "SOS    pocetak podataka",
    0xDD: "DRI    razmak restart oznaka",
    0xE0: "APP0   JFIF",
    0xE1: "APP1   EXIF",
    0xE2: "APP2   ICC profil",
    0xEE: "APP14  Adobe",
    0xFE: "COM    komentar",
}

# ---------------------------------------------------------------- funkcija

def ispisi_segmente(d):
    """Ispisi kartu segmenata JPEG datoteke ucitane u bajtove d.

    Vrati (zaglavlja, podaci): broj bajtova u segmentima i broj bajtova
    u entropijski kodiranim nizovima.
    """

    print("Velicina: %d bajtova" % len(d))
    print()
    print("   odmak  oznaka  duljina  opis")

    zaglavlja = 0     # zbroj duljina svih segmenata
    podaci = 0        # duljina entropijski kodiranog niza

    i = 0
    while i < len(d) - 1:

        # Oznaka je 0xFF iza kojeg slijedi bajt razlicit od nule.
        # Ako ovdje nije 0xFF, idemo na sljedeci bajt.
        if d[i] != 0xFF:
            i = i + 1
            continue

        oznaka = d[i + 1]

        # Ime oznake. Ako je nepoznata, a u rasponu E0-EF, rijec je o
        # aplikacijskom segmentu APPn koji smije dodati bilo koji program.
        if oznaka in IME:
            opis = IME[oznaka]
        elif oznaka >= 0xE0 and oznaka <= 0xEF:
            opis = "APP%-2d  (nepoznat sadrzaj)" % (oznaka - 0xE0)
        else:
            opis = "       (nepoznata oznaka)"

        # SOI i EOI su same za sebe - nemaju ni duljinu ni sadrzaj.
        if oznaka == 0xD8 or oznaka == 0xD9:
            print("%8d  FF%02X  %8s  %s" % (i, oznaka, "--", opis))
            i = i + 2
            continue

        # FF 00 je punjenje bajtova: oznaka 0x00 ne postoji, nego je to
        # nacin da se slucajni bajt 0xFF u podacima ne zamijeni s oznakom.
        # D0 do D7 su restart oznake i takoder nemaju duljinu.
        if oznaka == 0x00 or oznaka == 0xFF:
            i = i + 2
            continue
        if oznaka >= 0xD0 and oznaka <= 0xD7:
            i = i + 2
            continue

        # Svi ostali segmenti imaju dvobajtnu duljinu neposredno iza oznake.
        # Ta duljina ukljucuje i sama dva bajta duljine, ali ne i oznaku.
        duljina = struct.unpack(">H", d[i + 2:i + 4])[0]
        print("%8d  FF%02X  %8d  %s" % (i, oznaka, duljina, opis))
        zaglavlja = zaglavlja + 2 + duljina   # 2 bajta oznake + duljina

        # Iza SOS-a slijedi entropijski kodiran niz. On nije segment i nema
        # zapisanu duljinu, nego traje do sljedece prave oznake. Zato ga
        # preskacemo trazeci prvi 0xFF iza kojeg NE slijedi 0x00 (punjenje)
        # niti restart oznaka D0-D7.
        #
        # Progresivni JPEG ima vise SOS segmenata, pa se ovo moze ponoviti.
        if oznaka == 0xDA:
            pocetak = i + 2 + duljina
            j = pocetak
            while j < len(d) - 1:
                if d[j] == 0xFF:
                    sljedeca = d[j + 1]
                    if sljedeca != 0x00 and not (0xD0 <= sljedeca <= 0xD7):
                        break
                j = j + 1
            print("%8d  %4s  %8d  <entropijski kodiran niz>"
                  % (pocetak, "", j - pocetak))
            podaci = podaci + (j - pocetak)
            i = j
            continue

        i = i + 2 + duljina

    # ------------------------------------------------------------ zbir

    print()
    print("Zaglavlja (svi segmenti): %9d bajtova  %5.1f %%"
          % (zaglavlja, 100.0 * zaglavlja / len(d)))
    print("Entropijski kodiran niz:  %9d bajtova  %5.1f %%"
          % (podaci, 100.0 * podaci / len(d)))
    print()
    print("Sazimanje odreduje samo entropijski kodiran niz, ali on nije")
    print("cijela datoteka. Sve ostalo su segmenti bez kojih dekoder ne")
    print("zna kako taj niz procitati - ili, kod metapodataka, segmenti")
    print("koji na sliku ne utjecu i mogu se ukloniti.")

    return zaglavlja, podaci


# ---------------------------------------------------------------- pokretanje

# Ovo se izvodi samo kad se skripta pokrene izravno, a ne kad se uveze
# naredbom import. Zato se funkcija moze koristiti i iz drugog koda.

if __name__ == "__main__":

    if len(sys.argv) > 1:
        datoteka = sys.argv[1]
    else:
        datoteka = "../slike/DSC_2326.JPG"

    f = open(datoteka, "rb")
    d = f.read()
    f.close()

    print("Datoteka: %s" % datoteka)
    ispisi_segmente(d)
