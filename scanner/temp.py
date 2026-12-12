"""Catégorie « Fichiers temporaires » : %TEMP% et C:\\Windows\\Temp."""

import os
import tempfile
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
from scanner.utils import Progression, Suivi, resultats_dossier

CATEGORIE = "Fichiers temporaires"
RISQUE = NiveauRisque.SUR


def dossiers_par_defaut() -> list[Path]:
    """Renvoie les dossiers temporaires à analyser sur ce PC."""
    dossiers = [Path(tempfile.gettempdir())]  # correspond à %TEMP%
    dossiers.append(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Temp")
    return dossiers


def analyser(dossiers: list[Path] | None = None,
             progression: Progression | None = None) -> list[Resultat]:
    """Liste les fichiers des dossiers temporaires.

    Args:
        dossiers : dossiers à analyser (par défaut ceux du système) ;
            paramètre utile pour les tests avec un dossier temporaire.
        progression : callback optionnel appelé avec (fichiers examinés, total).
    """
    if dossiers is None:
        dossiers = dossiers_par_defaut()

    suivi = Suivi(progression)
    resultats: list[Resultat] = []
    deja_vus: set[str] = set()
    for dossier in dossiers:
        # Évite de compter deux fois le même dossier (ex. si %TEMP% pointe
        # déjà vers C:\Windows\Temp).
        cle = os.path.normcase(dossier.resolve())
        if cle in deja_vus:
            continue
        deja_vus.add(cle)
        resultats.extend(resultats_dossier(dossier, CATEGORIE, RISQUE, suivi=suivi))
    suivi.terminer()
    return resultats
