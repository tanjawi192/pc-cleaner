"""Catégorie « Gros fichiers » : fichiers de plus de 500 Mo du dossier utilisateur.

AppData (données des applications) et .venv (environnements Python) sont
exclus : leurs gros fichiers sont utiles au fonctionnement des programmes.
"""

from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
from scanner.utils import Progression, Suivi, resultats_dossier

CATEGORIE = "Gros fichiers"
# Jamais cochés ni supprimés automatiquement : seulement affichés.
RISQUE = NiveauRisque.SIGNALE_SEULEMENT
SEUIL_PAR_DEFAUT = 500 * 1024 * 1024  # 500 Mo en octets
EXCLUSIONS = {"AppData", ".venv"}


def analyser(
    dossier: Path | None = None,
    seuil: int = SEUIL_PAR_DEFAUT,
    progression: Progression | None = None,
) -> list[Resultat]:
    """Liste les fichiers dont la taille dépasse `seuil` octets.

    Args:
        dossier : dossier à parcourir (par défaut le dossier utilisateur).
        seuil : taille minimale en octets.
        progression : callback optionnel appelé avec (fichiers examinés, total).
    """
    if dossier is None:
        dossier = Path.home()

    suivi = Suivi(progression)
    resultats = resultats_dossier(
        dossier, CATEGORIE, RISQUE, EXCLUSIONS,
        garder=lambda _chemin, infos: infos.st_size > seuil, suivi=suivi,
    )
    suivi.terminer()
    # Les plus gros en premier : plus pratique à lire.
    resultats.sort(key=lambda r: r.taille, reverse=True)
    return resultats
