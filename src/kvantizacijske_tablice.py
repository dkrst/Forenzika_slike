from PIL import Image


def kvantizacijske_tablice(putanja_do_slike):
    # 1. Otvaranje JPEG slike
    with Image.open(putanja_do_slike) as img:
        if img.format != "JPEG":
            print("Greška: Odabrana slika nije u JPEG formatu.")
            return

        # 2. Dohvaćanje tablica (vraća rječnik: {id_tablice: [64 vrijednosti]})
        tablice = img.quantization

        if not tablice:
            print("Kvantizacijske tablice nisu pronađene.")
            return

        # 3. Ispis svake tablice u 8x8 formatu
        for tablica_id, vrijednosti in tablice.items():
            naziv = (
                "Luminance (Y)"
                if tablica_id == 0
                else "Chrominance (Cb/Cr)"
                if tablica_id == 1
                else f"ID {tablica_id}"
            )
            print(f"\n--- Tablica {tablica_id}: {naziv} ---")

            # Pretvaranje liste od 64 broja u 8 redaka po 8 stupaca
            for red in range(0, 64, 8):
                redak_brojeva = vrijednosti[red : red + 8]
                print(" ".join(f"{broj:3d}" for broj in redak_brojeva))


if __name__ == "__main__":
    # Zamijeni 'primjer.jpg' putanjom do svoje JPEG slike
    izvuci_kvantizacijske_tablice("primjer.jpg")
