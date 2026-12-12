"""Dataclass commune à tous les modules du scanner.

Chaque module de catégorie (temp, navigateurs, ...) renvoie une liste
d'objets Resultat, ce qui permet à scan.py (et plus tard à l'interface)
de les traiter tous de la même façon.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from scanner.securite import NiveauRisque


@dataclass(frozen=True)
class Resultat:
    """Un élément trouvé par le scanner (en général un fichier).

    Attributs :
        chemin : emplacement de l'élément sur le disque.
        taille : taille en octets.
        date_modif : date de dernière modification, ou None si elle n'a
            pas de sens (ex. : la corbeille vue comme un tout).
        categorie : nom lisible de la catégorie (ex. "Fichiers temporaires").
        risque : niveau de risque de la catégorie (SUR, A_VERIFIER ou
            SIGNALE_SEULEMENT) ; décide si l'élément peut être coché.
        nb_fichiers : nombre de fichiers représentés (1 pour un fichier
            seul, davantage pour un ensemble comme la corbeille).
    """

    chemin: Path
    taille: int
    date_modif: datetime | None
    categorie: str
    risque: NiveauRisque
    nb_fichiers: int = 1
