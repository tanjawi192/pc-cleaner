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
from scanner.utils import resultats_dossier

CATEGORIE = "Cache des navigateurs"

# Noms exacts des sous-dossiers de cache dans un profil Chromium (Chrome, Edge)
_CACHES_CHROMIUM = ["Cache", "Code Cache", "GPUCache"]


def dossiers_cache(local_appdata: Path | None = None) -> list[Path]:
    """Trouve les dossiers de cache existants des trois navigateurs.

    Args:
        local_appdata : dossier %LOCALAPPDATA% (modifiable pour les tests).
    """
    if local_appdata is None:
        local_appdata = Path(os.environ.get("LOCALAPPDATA", ""))

    caches: list[Path] = []

    # Chrome et Edge reposent tous deux sur Chromium : même organisation.
    for donnees in [
        local_appdata / "Google" / "Chrome" / "User Data",
        local_appdata / "Microsoft" / "Edge" / "User Data",
    ]:
        # Chaque sous-dossier de « User Data » peut être un profil
        # (« Default », « Profile 1 », ...).
        for profil in _sous_dossiers(donnees):
            for nom in _CACHES_CHROMIUM:
                if (profil / nom).is_dir():
                    caches.append(profil / nom)

    for profil in _sous_dossiers(local_appdata / "Mozilla" / "Firefox" / "Profiles"):
        if (profil / "cache2").is_dir():
            caches.append(profil / "cache2")

    return caches


def _sous_dossiers(dossier: Path) -> list[Path]:
    """Liste les sous-dossiers directs, ou [] si le dossier est absent/illisible."""
    try:
        return [p for p in dossier.iterdir() if p.is_dir()]
    except OSError:
        return []


def analyser(local_appdata: Path | None = None) -> list[Resultat]:
    """Liste les fichiers présents dans les caches des navigateurs."""
    resultats: list[Resultat] = []
    for cache in dossiers_cache(local_appdata):
        resultats.extend(resultats_dossier(cache, CATEGORIE))
    return resultats
