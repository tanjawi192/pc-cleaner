"""Catégorie « Vieux téléchargements » : fichiers non modifiés depuis 90 jours."""

import os
import winreg
from datetime import datetime, timedelta
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
from scanner.utils import Progression, Suivi, resultats_dossier

CATEGORIE = "Vieux téléchargements"
RISQUE = NiveauRisque.A_VERIFIER
JOURS_PAR_DEFAUT = 90

# Identifiant Windows du dossier « Téléchargements » (FOLDERID_Downloads)
_GUID_TELECHARGEMENTS = "{374DE290-123F-4565-9164-39C4925E467B}"

# Extensions des téléchargements inachevés (en minuscules). Ces fichiers ont
# leur propre catégorie (incomplets.py) : on les exclut d'ici pour ne pas les
# compter deux fois dans les totaux.
EXTENSIONS_INCOMPLETS = {".crdownload", ".part", ".partial"}


def est_incomplet(chemin: Path) -> bool:
    """Vrai si le nom du fichier a une extension de téléchargement inachevé."""
    return chemin.suffix.lower() in EXTENSIONS_INCOMPLETS


def dossier_telechargements() -> Path:
    """Trouve le dossier Téléchargements, même s'il a été déplacé.

    L'utilisateur peut déplacer ce dossier (ex. sur D:\\). Son vrai
    emplacement est inscrit dans le registre ; s'il est introuvable,
    on revient à ~\\Downloads.
    """
    cle = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle) as registre:
            valeur, _ = winreg.QueryValueEx(registre, _GUID_TELECHARGEMENTS)
            # La valeur peut contenir %USERPROFILE% : on remplace la variable.
            return Path(os.path.expandvars(valeur))
    except OSError:
        return Path.home() / "Downloads"


def analyser(
    dossier: Path | None = None,
    jours: int = JOURS_PAR_DEFAUT,
    progression: Progression | None = None,
) -> list[Resultat]:
    """Liste les fichiers du dossier non modifiés depuis plus de `jours` jours.

    Les téléchargements incomplets en sont exclus (catégorie à part).

    Args:
        progression : callback optionnel appelé avec (fichiers examinés, total).
    """
    if dossier is None:
        dossier = dossier_telechargements()

    # st_mtime est un « timestamp » : nombre de secondes depuis 1970.
    limite = (datetime.now() - timedelta(days=jours)).timestamp()
    suivi = Suivi(progression)
    resultats = resultats_dossier(
        dossier, CATEGORIE, RISQUE,
        garder=lambda chemin, infos: (infos.st_mtime < limite
                                      and not est_incomplet(chemin)),
        suivi=suivi,
    )
    suivi.terminer()
    return resultats
