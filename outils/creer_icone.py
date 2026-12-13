"""Dessine l'icône de l'application : assets/icone.ico.

Design : une grande étincelle blanche à quatre branches et une petite
étincelle, sur un carré bleu aux coins arrondis (« propre comme neuf »).

Le dessin est fait en grand (1024 px) puis réduit : la réduction lisse les
bords (anticrénelage), ce que Pillow ne fait pas en dessinant directement.
Le fichier .ico contient plusieurs tailles (16, 32, 48, 256 px) : Windows
choisit la bonne selon l'endroit (barre des tâches, Explorateur, bureau...).

Outil de développement (Pillow est dans requirements-dev.txt) :
    python outils/creer_icone.py
"""

from pathlib import Path

from PIL import Image, ImageDraw

GRAND = 1024  # taille de travail, en pixels
TAILLES = [16, 32, 48, 256]
BLEU_HAUT = (52, 132, 228)
BLEU_BAS = (22, 82, 170)
BLANC = (255, 255, 255, 255)

DESTINATION = Path(__file__).resolve().parent.parent / "assets" / "icone.ico"


def _fond() -> Image.Image:
    """Carré bleu (dégradé vertical) aux coins arrondis, fond transparent."""
    degrade = Image.new("RGBA", (GRAND, GRAND))
    trait = ImageDraw.Draw(degrade)
    for y in range(GRAND):
        t = y / (GRAND - 1)  # 0 en haut, 1 en bas
        couleur = tuple(round(h + (b - h) * t) for h, b in zip(BLEU_HAUT, BLEU_BAS))
        trait.line([(0, y), (GRAND, y)], fill=couleur + (255,))

    # Masque : blanc là où le carré arrondi est visible, noir ailleurs.
    masque = Image.new("L", (GRAND, GRAND), 0)
    marge = GRAND // 32
    ImageDraw.Draw(masque).rounded_rectangle(
        [marge, marge, GRAND - marge, GRAND - marge], radius=GRAND // 5, fill=255)
    image = Image.new("RGBA", (GRAND, GRAND), (0, 0, 0, 0))
    image.paste(degrade, mask=masque)
    return image


def _etincelle(trait: ImageDraw.ImageDraw, cx: float, cy: float,
               rayon: float, finesse: float = 0.22) -> None:
    """Étincelle à quatre branches : un polygone à 8 sommets.

    Les 4 pointes sont à `rayon` du centre ; les 4 creux, à rayon × finesse.
    """
    r, c = rayon, rayon * finesse
    points = [
        (cx, cy - r), (cx + c, cy - c),  # pointe du haut, creux haut-droit
        (cx + r, cy), (cx + c, cy + c),  # pointe droite, creux bas-droit
        (cx, cy + r), (cx - c, cy + c),  # pointe du bas, creux bas-gauche
        (cx - r, cy), (cx - c, cy - c),  # pointe gauche, creux haut-gauche
    ]
    trait.polygon(points, fill=BLANC)


def dessiner() -> Image.Image:
    image = _fond()
    trait = ImageDraw.Draw(image)
    _etincelle(trait, GRAND * 0.45, GRAND * 0.55, GRAND * 0.33)  # la grande
    _etincelle(trait, GRAND * 0.74, GRAND * 0.27, GRAND * 0.13)  # la petite
    return image


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    grande = dessiner().resize((256, 256), Image.Resampling.LANCZOS)
    # Pillow calcule lui-même chaque taille demandée à partir de l'image.
    grande.save(DESTINATION, format="ICO", sizes=[(t, t) for t in TAILLES])
    print(f"Icône créée : {DESTINATION}")


if __name__ == "__main__":
    main()
