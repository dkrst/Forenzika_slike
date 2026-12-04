"""
Anatomija JPEG datoteke
=======================

Primjer uz predavanje "Analiza digitalnog zapisa".

Rastavlja JPEG datoteku na segmente i pokazuje:

  1. kartu segmenata i koliki dio datoteke zauzima entropijski kodiran niz
  2. kvantizacijske tablice (DQT) i procjenu faktora kvalitete
  3. Huffmanove tablice (DHT) i zasto kodovi nisu zapisani izravno
  4. zaglavlje slike (SOF) i faktor poduzorkovanja kromatskih komponenti
  5. punjenje bajtova (byte stuffing) u entropijskom nizu
  6. sto je u datoteci nuzno, a sto se smije ukloniti

Pokretanje:
    python3 anatomija_jpeg.py [putanja/do/slike.jpg]

Bez argumenta koristi se ../slike/DSC_2326.JPG iz repozitorija.
"""

import io
import os
import struct
import sys

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- postavke

OVDJE = os.path.dirname(os.path.abspath(__file__))
ZADANA = os.path.join(OVDJE, "..", "slike", "DSC_2326.JPG")

# Standardna kvantizacijska tablica za luminanciju, Annex K norme JPEG.
# Od nje IJG (libjpeg) skaliranjem dobiva tablice za pojedine kvalitete.
ANNEX_K_LUMA = np.array([
    [16, 11, 10, 16,  24,  40,  51,  61],
    [12, 12, 14, 19,  26,  58,  60,  55],
    [14, 13, 16, 24,  40,  57,  69,  56],
    [14, 17, 22, 29,  51,  87,  80,  62],
    [18, 22, 37, 56,  68, 109, 103,  77],
    [24, 35, 55, 64,  81, 104, 113,  92],
    [49, 64, 78, 87, 103, 121, 120, 101],
    [72, 92, 95, 98, 112, 100, 103,  99],
])

# Oznake (markeri) koje nas zanimaju. Oznaka je bajt FF iza kojeg
# slijedi bajt razlicit od nule.
IME_OZNAKE = {
    0xD8: "SOI   pocetak slike",
    0xD9: "EOI   kraj slike",
    0xC0: "SOF0  zaglavlje, baseline",
    0xC1: "SOF1  zaglavlje, prosireni sekvencijalni",
    0xC2: "SOF2  zaglavlje, progresivni",
    0xC4: "DHT   Huffmanova tablica",
    0xDB: "DQT   kvantizacijska tablica",
    0xDA: "SOS   pocetak podataka",
    0xDD: "DRI   razmak izmedu restart oznaka",
    0xE0: "APP0  JFIF",
    0xE1: "APP1  EXIF ili XMP",
    0xE2: "APP2  ICC profil",
    0xEC: "APP12 Ducky",
    0xED: "APP13 Photoshop IRB",
    0xEE: "APP14 Adobe",
    0xFE: "COM   komentar",
}

# Cik-cak redoslijed: DQT zapisuje 64 vrijednosti tim redom, a ne redak po redak.
CIKCAK = np.array([
     0,  1,  8, 16,  9,  2,  3, 10, 17, 24, 32, 25, 18, 11,  4,  5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13,  6,  7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
])


# ---------------------------------------------------------------- rastavljanje

def segmenti(d):
    """Vrati popis segmenata datoteke: (odmak, oznaka, duljina, sadrzaj).

    SOI i EOI nemaju duljinu ni sadrzaj. Iza SOS-a slijedi entropijski
    kodiran niz, koji nije segment i preskace se do EOI.
    """
    popis = []
    i = 0
    while i < len(d) - 1:
        if d[i] != 0xFF:
            i += 1
            continue
        m = d[i + 1]
        if m in (0xD8, 0xD9):                 # SOI, EOI -- bez duljine
            popis.append((i, m, None, b""))
            i += 2
            continue
        if m == 0x00 or m == 0xFF or 0xD0 <= m <= 0xD7:
            i += 2                            # punjenje ili restart oznaka
            continue
        duljina = struct.unpack(">H", d[i + 2:i + 4])[0]
        popis.append((i, m, duljina, d[i + 4:i + 2 + duljina]))
        if m == 0xDA:                         # iza SOS-a je entropijski niz
            kraj = d.rfind(b"\xff\xd9")
            popis.append((i + 2 + duljina, None, kraj - (i + 2 + duljina), b""))
            i = kraj if kraj > i else len(d)
            continue
        i += 2 + duljina
    return popis


def ispisi_kartu(d):
    """Ispisi kartu segmenata i udio entropijski kodiranog niza."""
    print(f"\nKARTA SEGMENATA   ({len(d)} bajtova)")
    print(f"  {'odmak':>9}  {'oznaka':<6} {'duljina':>8}  opis")
    niz = 0
    for odmak, m, duljina, _ in segmenti(d):
        if m is None:
            print(f"  {odmak:>9}  {'':<6} {duljina:>8}  <entropijski kodiran niz>")
            niz = duljina
            continue
        opis = IME_OZNAKE.get(m, f"APP{m - 0xE0}" if 0xE0 <= m <= 0xEF else "?")
        dul = "" if duljina is None else duljina
        print(f"  {odmak:>9}  FF{m:02X}   {dul:>8}  {opis}")
    print(f"\n  entropijski kodiran niz je {100 * niz / len(d):.1f} % datoteke;"
          f" sve ostalo je zaglavlje")


# ---------------------------------------------------------------- DQT

def kvantizacijske_tablice(d):
    """Vrati {broj_tablice: matrica 8x8} iz svih DQT segmenata."""
    tablice = {}
    for _, m, _, sadrzaj in segmenti(d):
        if m != 0xDB:
            continue
        i = 0
        while i < len(sadrzaj):               # jedan DQT moze nositi vise tablica
            pq, tq = sadrzaj[i] >> 4, sadrzaj[i] & 15
            i += 1
            if pq == 0:                       # 8 bita po vrijednosti
                vr = np.frombuffer(sadrzaj[i:i + 64], dtype=np.uint8).astype(int)
                i += 64
            else:                             # 16 bita po vrijednosti
                vr = np.frombuffer(sadrzaj[i:i + 128], dtype=">u2").astype(int)
                i += 128
            tablica = np.zeros(64, dtype=int)
            tablica[CIKCAK] = vr              # iz cik-cak redoslijeda u matricu
            tablice[tq] = tablica.reshape(8, 8)
    return tablice


def ijg_tablica(q, osnovna=ANNEX_K_LUMA):
    """Tablica koju libjpeg (IJG) dobiva skaliranjem osnovne za kvalitetu q."""
    s = 5000 // q if q < 50 else 200 - 2 * q
    return np.clip((osnovna * s + 50) // 100, 1, 255)


def procijeni_kvalitetu(Q, osnovna=ANNEX_K_LUMA):
    """Vrati (q, odstupanje) za kvalitetu ciji IJG predlozak najbolje pristaje."""
    q = min(range(1, 101), key=lambda k: np.abs(ijg_tablica(k, osnovna) - Q).sum())
    return q, int(np.abs(ijg_tablica(q, osnovna) - Q).sum())


def ispisi_dqt(d):
    tablice = kvantizacijske_tablice(d)
    print(f"\nKVANTIZACIJSKE TABLICE   ({len(tablice)})")
    for broj, Q in sorted(tablice.items()):
        uloga = "luminancija (Y)" if broj == 0 else "krominancija (Cb, Cr)"
        print(f"\n  tablica {broj} -- {uloga}")
        for redak in Q:
            print("     " + " ".join(f"{v:4d}" for v in redak))
        if broj == 0:
            q, odstupanje = procijeni_kvalitetu(Q)
            print(f"\n     najblizi IJG predlozak: kvaliteta {q}, "
                  f"ukupno odstupanje {odstupanje}")
            if odstupanje == 0:
                print("     -> tablica je TOCNO standardna IJG tablica "
                      "(libjpeg, PIL, GIMP, ImageMagick ...)")
            else:
                print("     -> tablica ODSTUPA od standardne; vjerojatno "
                      "vlastita tablica proizvodaca")
            print(f"     udio vrijednosti 1 (prakticki bez kvantizacije): "
                  f"{100 * (Q == 1).mean():.0f} %")


# ---------------------------------------------------------------- DHT

def ispisi_dht(d):
    print("\nHUFFMANOVE TABLICE")
    for _, m, duljina, sadrzaj in segmenti(d):
        if m != 0xC4:
            continue
        i = 0
        while i < len(sadrzaj):
            tc, th = sadrzaj[i] >> 4, sadrzaj[i] & 15
            bits = list(sadrzaj[i + 1:i + 17])      # koliko kodova ima duljinu 1..16
            n = sum(bits)
            i += 17 + n
            vrsta = "DC" if tc == 0 else "AC"
            print(f"\n  {vrsta} tablica {th}   ({17 + n + 2} bajtova u datoteci)")
            print(f"     BITS   : {' '.join(f'{b:2d}' for b in bits)}")
            print(f"     simbola: {n}")
    print("\n  Kodovi se ne zapisuju. Zapisuje se samo koliko kodova ima koju")
    print("  duljinu (BITS) i kojim simbolima pripadaju (HUFFVAL); dekoder iz")
    print("  toga rekonstruira kanonski Huffmanov kod propisanim postupkom.")


# ---------------------------------------------------------------- SOF

def poduzorkovanje(d):
    """Vrati oznaku poduzorkovanja kroma (4:4:4, 4:2:2, 4:2:0 ...) iz SOF-a."""
    for _, m, _, s in segmenti(d):
        if m not in (0xC0, 0xC1, 0xC2) or s[5] != 3:
            continue
        hy, vy = s[7] >> 4, s[7] & 15
        hc, vc = s[10] >> 4, s[10] & 15
        return {(1, 1): "4:4:4", (2, 1): "4:2:2", (2, 2): "4:2:0",
                (1, 2): "4:4:0"}.get((hy // hc, vy // vc), "ostalo")
    return "-"


def ispisi_sof(d):
    for _, m, _, s in segmenti(d):
        if m not in (0xC0, 0xC1, 0xC2):
            continue
        visina, sirina = struct.unpack(">HH", s[1:5])
        n = s[5]
        print(f"\nZAGLAVLJE SLIKE   {sirina} x {visina}, "
              f"{s[0]} bita, {n} komponente, "
              f"{'progresivni' if m == 0xC2 else 'baseline'}")
        faktori = []
        for k in range(n):
            ident, hv, tq = s[6 + 3 * k], s[7 + 3 * k], s[8 + 3 * k]
            h, v = hv >> 4, hv & 15
            faktori.append((h, v))
            ime = {1: "Y", 2: "Cb", 3: "Cr"}.get(ident, str(ident))
            print(f"     {ime:>2}: uzorkovanje {h}x{v}, kvantizacijska tablica {tq}")
        if n == 3:
            hy, vy = faktori[0]
            hc, vc = faktori[1]
            oznaka = {(1, 1): "4:4:4", (2, 1): "4:2:2", (2, 2): "4:2:0",
                      (1, 2): "4:4:0"}.get((hy // hc, vy // vc), "nestandardno")
            print(f"     -> poduzorkovanje kroma: {oznaka}")
            if oznaka == "4:4:4":
                print("        (kamere gotovo uvijek pisu 4:2:0; 4:4:4 upucuje "
                      "na obradu u programu)")


# ---------------------------------------------------------------- punjenje bajtova

def ispisi_punjenje(d):
    poc = d.find(b"\xff\xda")
    poc = poc + 2 + struct.unpack(">H", d[poc + 2:poc + 4])[0]
    n = sum(1 for k in range(poc, len(d) - 2) if d[k] == 0xFF and d[k + 1] == 0x00)
    print(f"\nPUNJENJE BAJTOVA")
    print(f"  u entropijskom nizu {n} puta se iza bajta FF umece 00,")
    print(f"  da se slucajni FF u podacima ne zamijeni s oznakom segmenta")


# ---------------------------------------------------------------- sto je nuzno

def ukloni_segment(d, oznaka):
    """Vrati kopiju datoteke bez SVIH segmenata sa zadanom oznakom.

    Uklanja se svaki takav segment, jer dekoderu moze biti dovoljna i jedna
    preostala tablica -- a cilj je pokazati sto se dogodi kad ih uopce nema.
    """
    rezovi = [(odmak, odmak + 2 + duljina)
              for odmak, m, duljina, _ in segmenti(d)
              if m == oznaka and duljina is not None]
    if not rezovi:
        return None
    izlaz, prosli = bytearray(), 0
    for poc, kraj in rezovi:
        izlaz += d[prosli:poc]
        prosli = kraj
    izlaz += d[prosli:]
    return bytes(izlaz)


def dekodiraj(d):
    """Pokusaj dekodirati sliku; vrati numpy polje ili None."""
    try:
        return np.array(Image.open(io.BytesIO(d)).convert("RGB"))
    except Exception:
        return None


def ispisi_sto_je_nuzno(d):
    """Redom ukloni pojedini segment i provjeri dekodira li se slika,
    te je li dobivena slika jos uvijek ISTA kao izvorna."""
    izvorna = dekodiraj(d)
    print("\nSTO JE U DATOTECI NUZNO")
    for oznaka, ime in [(0xE1, "APP1 (EXIF)"), (0xE0, "APP0 (JFIF)"),
                        (0xE2, "APP2 (ICC)"), (0xDB, "DQT"), (0xC4, "DHT")]:
        okrnjena = ukloni_segment(d, oznaka)
        if okrnjena is None:
            print(f"  bez {ime:<12} -- segmenta nema u ovoj datoteci")
            continue
        slika = dekodiraj(okrnjena)
        if slika is None:
            print(f"  bez {ime:<12} -- NE dekodira se")
        elif slika.shape == izvorna.shape and np.array_equal(slika, izvorna):
            print(f"  bez {ime:<12} -- dekodira se, slika je identicna")
        else:
            razlika = (np.abs(slika.astype(int) - izvorna.astype(int)).max()
                       if slika.shape == izvorna.shape else "drugacije dimenzije")
            print(f"  bez {ime:<12} -- dekodira se, ALI SLIKA JE KRIVA "
                  f"(najveca razlika {razlika})")

    print("\n  DQT je neizostavan: bez kvantizacijskih tablica slika ne postoji.")
    print("  Metapodaci (APPn) uklanjaju se bez ikakvog traga na slici.")
    print("  DHT je poseban slucaj -- vidi nize.")
    pokazi_zamjenu_dht()
    print("\n  Zakljucak: EXIF se smije ukloniti ili presaditi bez posljedica,")
    print("  a DQT ne. Zato su kvantizacijske tablice pouzdaniji potpis uredaja")
    print("  od metapodataka.")


def pokazi_zamjenu_dht():
    """Zasto slika bez DHT-a ponekad izgleda ispravno, a ponekad ne.

    Kad Huffmanovih tablica nema, libjpeg podmetne standardne tablice iz
    Annexa K. Ako je koder koristio bas njih, slika ispadne identicna; ako
    je koristio tablice prilagodene sadrzaju, rezultat je smece.
    """
    print("\n  POKUS: isti sadrzaj, dva nacina zapisa Huffmanovih tablica")
    izvor = Image.new("RGB", (160, 120))
    izvor.paste(Image.radial_gradient("L").resize((160, 120)).convert("RGB"))
    for opis, kw in [("standardne tablice", {}),
                     ("prilagodene tablice (optimize=True)", {"optimize": True})]:
        b = io.BytesIO()
        izvor.save(b, "JPEG", quality=80, **kw)
        d = b.getvalue()
        prije = dekodiraj(d)
        poslije = dekodiraj(ukloni_segment(d, 0xC4))
        if poslije is None:
            ishod = "NE dekodira se"
        elif np.array_equal(prije, poslije):
            ishod = "slika je identicna"
        else:
            ishod = ("SLIKA JE KRIVA, najveca razlika "
                     f"{np.abs(poslije.astype(int) - prije.astype(int)).max()}")
        print(f"     {opis:<38} -> bez DHT: {ishod}")
    print("     Kad DHT-a nema, dekoder podmetne standardne Annex K tablice.")
    print("     Zato datoteka koja ih je i koristila prolazi nekaznjeno.")


# ---------------------------------------------------------------- usporedba izvora

def ime_oznake(m):
    if m in IME_OZNAKE:
        return IME_OZNAKE[m].split()[0]
    if 0xE0 <= m <= 0xEF:
        return f"APP{m - 0xE0}"
    return f"FF{m:02X}"


def broj_tablica(d, oznaka):
    """Vrati (broj segmenata, broj tablica) za DQT ili DHT.

    Jedan segment smije nositi vise tablica. Koliko ih koder slozi u jedan
    segment nije propisano normom, pa je i to potpis programa koji je pisao.
    """
    segm = tablica = 0
    for _, m, _, s in segmenti(d):
        if m != oznaka:
            continue
        segm += 1
        i = 0
        while i < len(s):
            if oznaka == 0xDB:
                i += 1 + (64 if s[i] >> 4 == 0 else 128)
            else:
                i += 17 + sum(s[i + 1:i + 17])
            tablica += 1
    return segm, tablica


def usporedi_izvore(d):
    """Isti sadrzaj, spremljen na vise nacina -- koliko se zaglavlja razlikuju."""
    izvorna = Image.open(io.BytesIO(d))
    mala = izvorna.copy()
    mala.thumbnail((640, 640))

    uzorci = {"izvorna datoteka": d}
    for kvaliteta in (75, 95):
        b = io.BytesIO()
        mala.save(b, "JPEG", quality=kvaliteta)
        uzorci[f"PIL, kvaliteta {kvaliteta}"] = b.getvalue()
    b = io.BytesIO()
    mala.save(b, "JPEG", quality=95, subsampling=0)      # 4:4:4
    uzorci["PIL, kvaliteta 95, 4:4:4"] = b.getvalue()

    print("\nUSPOREDBA IZVORA")
    print(f"  {'izvor':<28} {'kval.':>5} {'odst.':>5}  {'DQT':>5} {'DHT':>5}"
          f"  {'kroma':<7} oznake")
    print(f"  {'':<28} {'':>5} {'':>5}  {'s/t':>5} {'s/t':>5}")
    for ime, podaci in uzorci.items():
        Q = kvantizacijske_tablice(podaci).get(0)
        q, odstupanje = procijeni_kvalitetu(Q)
        dqs, dqt = broj_tablica(podaci, 0xDB)
        dhs, dht = broj_tablica(podaci, 0xC4)
        oznake = [ime_oznake(m) for _, m, _, _ in segmenti(podaci)
                  if m is not None and m not in (0xD8, 0xD9, 0xDA, 0xDB,
                                                 0xC4, 0xC0, 0xC1, 0xC2)]
        print(f"  {ime:<28} {q:>5} {odstupanje:>5}  {dqs}/{dqt:<3} {dhs}/{dht:<3}"
              f"  {poduzorkovanje(podaci):<7} {' '.join(oznake)}")

    print("\n  Stupac 's/t' je broj segmenata / broj tablica u njima. Norma ne")
    print("  propisuje kako ih koder rasporeduje, pa je i taj izbor potpis:")
    print("  ovaj uredaj slaze sve tablice u po jedan DQT i jedan DHT segment,")
    print("  a libjpeg preko PIL-a pise svaku u zaseban segment.")
    print("\n  Odstupanje 0 znaci da je tablica tocno standardna IJG tablica.")
    print("  Mnogi mobilni uredaji doista koriste nepromijenjeni libjpeg, pa")
    print("  tablica sama po sebi ne mora razlikovati uredaj od programa --")
    print("  tek uz raspored segmenata, APP oznake i poduzorkovanje dobiva se")
    print("  potpis po kojem se izvor moze suziti.")


# ---------------------------------------------------------------- glavni dio

def main():
    putanja = sys.argv[1] if len(sys.argv) > 1 else ZADANA
    if not os.path.exists(putanja):
        print(f"Datoteka ne postoji: {putanja}")
        return 1
    with open(putanja, "rb") as f:
        d = f.read()

    print("=" * 70)
    print(f"ANATOMIJA JPEG DATOTEKE: {os.path.basename(putanja)}")
    print("=" * 70)

    ispisi_kartu(d)
    ispisi_sof(d)
    ispisi_dqt(d)
    ispisi_dht(d)
    ispisi_punjenje(d)
    ispisi_sto_je_nuzno(d)
    usporedi_izvore(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
