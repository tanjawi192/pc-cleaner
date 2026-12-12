"""Catégorie « Corbeille » : taille totale de la corbeille Windows.

Plutôt que de fouiller le dossier caché C:\\$Recycle.Bin (une corbeille par
disque et par utilisateur, avec des fichiers de métadonnées), on demande
directement à Windows via la fonction SHQueryRecycleBinW de shell32.dll.
Le module ctypes permet d'appeler cette fonction C depuis Python.
"""

import ctypes
import subprocess
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
from scanner.utils import Progression

CATEGORIE = "Corbeille"
# Vider la corbeille est définitif : l'utilisateur doit vérifier avant.
RISQUE = NiveauRisque.A_VERIFIER


class _SHQUERYRBINFO(ctypes.Structure):
    """Structure C remplie par Windows (voir la doc Microsoft SHQUERYRBINFO)."""

    _fields_ = [
        ("cbSize", ctypes.c_uint32),  # taille de la structure elle-même
        ("i64Size", ctypes.c_int64),  # taille totale en octets
        ("i64NumItems", ctypes.c_int64),  # nombre d'éléments
    ]


def analyser(progression: Progression | None = None) -> list[Resultat]:
    """Renvoie un seul Resultat représentant toute la corbeille (tous disques).

    Renvoie une liste vide si la corbeille est vide ou si Windows ne répond pas.

    Args:
        progression : accepté pour avoir la même forme que les autres modules ;
            jamais appelé, car Windows répond en une seule fois.
    """
    infos = _SHQUERYRBINFO()
    infos.cbSize = ctypes.sizeof(infos)
    try:
        # None = toutes les corbeilles de tous les disques.
        code = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(infos))
    except (AttributeError, OSError):
        # AttributeError : pas sous Windows (ctypes.windll n'existe pas).
        return []

    if code != 0 or infos.i64NumItems == 0:
        return []  # code != 0 : erreur renvoyée par Windows

    return [
        Resultat(
            chemin=Path(r"C:\$Recycle.Bin"),  # chemin indicatif, jamais supprimé
            taille=infos.i64Size,
            date_modif=None,  # pas de date unique pour un ensemble
            categorie=CATEGORIE,
            risque=RISQUE,
            nb_fichiers=infos.i64NumItems,
        )
    ]


def ouvrir() -> None:
    """Ouvre la corbeille dans l'Explorateur Windows (ne modifie rien).

    « shell:RecycleBinFolder » est un raccourci de Windows qui désigne la
    corbeille, quel que soit le disque.
    """
    subprocess.Popen(["explorer.exe", "shell:RecycleBinFolder"])
