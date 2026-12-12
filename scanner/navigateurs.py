"""Catégorie « Cache des navigateurs » : Chrome, Edge et Firefox.

On ne cible QUE les dossiers de cache, jamais le reste des profils
(historique, mots de passe, favoris, cookies...).

- Chrome / Edge : %LOCALAPPDATA%\\<éditeur>\\User Data\\<profil>\\Cache,
  « Code Cache » et « GPUCache ».
- Firefox : %LOCALAPPDATA%\\Mozilla\\Firefox\\Profiles\\<profil>\\cache2.
  (Les données personnelles de Firefox sont dans %APPDATA%, pas ici.)
"""

import os
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import (
    CACHE_FIREFOX,
    CACHES_CHROMIUM,
    DOSSIER_FIREFOX,
    DOSSIERS_CHROMIUM,
    NiveauRisque,
)
from scanner.utils import Progression, Suivi, resultats_dossier

CATEGORIE = "Cache des navigateurs"
RISQUE = NiveauRisque.SUR
# Les noms des dossiers de cache sont définis dans securite.py, pour que
# les caches scannés ici soient exactement ceux autorisés par est_sur().


def dossiers_cache(local_appdata: Path | None = None) -> list[Path]:
    """Trouve les dossiers de cache existants des trois navigateurs.

    Args:
        local_appdata : dossier %LOCALAPPDATA% (modifiable pour les tests).
    """
    if local_appdata is None:
        local_appdata = Path(os.environ.get("LOCALAPPDATA", ""))

    caches: list[Path] = []

    # Chrome et Edge reposent tous deux sur Chromium : même organisation.
    for dossier in DOSSIERS_CHROMIUM:
        donnees = local_appdata.joinpath(*dossier)
        # Chaque sous-dossier de « User Data » peut être un profil
        # (« Default », « Profile 1 », ...).
        for profil in _sous_dossiers(donnees):
            for nom in CACHES_CHROMIUM:
                if (profil / nom).is_dir():
                    caches.append(profil / nom)

    for profil in _sous_dossiers(local_appdata.joinpath(*DOSSIER_FIREFOX)):
        if (profil / CACHE_FIREFOX).is_dir():
            caches.append(profil / CACHE_FIREFOX)

    return caches


def _sous_dossiers(dossier: Path) -> list[Path]:
    """Liste les sous-dossiers directs, ou [] si le dossier est absent/illisible."""
    try:
        return [p for p in dossier.iterdir() if p.is_dir()]
    except OSError:
        return []


def analyser(local_appdata: Path | None = None,
             progression: Progression | None = None) -> list[Resultat]:
    """Liste les fichiers présents dans les caches des navigateurs.

    Args:
        progression : callback optionnel appelé avec (fichiers examinés, total).
    """
    suivi = Suivi(progression)
    resultats: list[Resultat] = []
    for cache in dossiers_cache(local_appdata):
        resultats.extend(resultats_dossier(cache, CATEGORIE, RISQUE, suivi=suivi))
    suivi.terminer()
    return resultats
