"""Catégorie « Téléchargements incomplets » : .crdownload, .part, .partial.

Ces fichiers sont laissés par un téléchargement interrompu (Chrome/Edge
créent des .crdownload, Firefox des .part, d'autres logiciels des .partial).
Ils sont inutilisables tels quels : risque SUR.

Mais un téléchargement EN COURS porte la même extension ! On ne garde donc
que les fichiers non modifiés depuis plus de 24 heures : un téléchargement
actif est modifié en permanence, il n'est jamais proposé.
"""

from datetime import datetime, timedelta
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
# est_incomplet est défini dans telechargements.py, qui s'en sert aussi pour
# ne pas compter ces fichiers deux fois (voir ce module).
from scanner.telechargements import dossier_telechargements, est_incomplet
from scanner.utils import Progression, Suivi, resultats_dossier

CATEGORIE = "Téléchargements incomplets"
RISQUE = NiveauRisque.SUR
HEURES_PAR_DEFAUT = 24


def analyser(
    dossier: Path | None = None,
    heures: int = HEURES_PAR_DEFAUT,
    progression: Progression | None = None,
) -> list[Resultat]:
    """Liste les téléchargements incomplets non modifiés depuis `heures` heures.

    Args:
        dossier : dossier à analyser (Téléchargements par défaut).
        progression : callback optionnel appelé avec (fichiers examinés, total).
    """
    if dossier is None:
        dossier = dossier_telechargements()

    limite = (datetime.now() - timedelta(hours=heures)).timestamp()
    suivi = Suivi(progression)
    resultats = resultats_dossier(
        dossier, CATEGORIE, RISQUE,
        garder=lambda chemin, infos: est_incomplet(chemin) and infos.st_mtime < limite,
        suivi=suivi,
    )
    suivi.terminer()
    return resultats
