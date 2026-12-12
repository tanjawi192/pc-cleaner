"""Règles de sécurité du scanner : dossiers interdits et niveaux de risque.

Ce module ne dépend d'aucun autre module du projet, pour que tous les autres
puissent l'importer sans créer d'import circulaire.

Deux outils :
- est_sur(chemin) : dit si un chemin peut être proposé au nettoyage ;
- NiveauRisque : le niveau de risque associé à chaque catégorie.
"""

import os
import tempfile
from enum import Enum
from pathlib import Path


# --- Niveaux de risque ----------------------------------------------------------
class NiveauRisque(Enum):
    """Niveau de risque d'une catégorie de fichiers."""

    SUR = "sûr"  # temporaires, caches : recréés automatiquement si besoin
    A_VERIFIER = "à vérifier"  # téléchargements : l'utilisateur doit regarder
    SIGNALE_SEULEMENT = "signalé seulement"  # gros fichiers : jamais supprimés

    @property
    def coche_par_defaut(self) -> bool:
        """Seuls les éléments sûrs peuvent être pré-cochés dans l'interface."""
        return self is NiveauRisque.SUR

    @property
    def supprimable(self) -> bool:
        """Les éléments « signalés seulement » ne sont jamais supprimés."""
        return self is not NiveauRisque.SIGNALE_SEULEMENT


# --- Dossiers de cache des navigateurs ------------------------------------------
# Définis ici (et réutilisés par navigateurs.py) pour que la liste des caches
# autorisés et la liste des caches scannés restent toujours identiques.
# Chemins relatifs à %LOCALAPPDATA%.
DOSSIERS_CHROMIUM = [
    ("Google", "Chrome", "User Data"),
    ("Microsoft", "Edge", "User Data"),
]
CACHES_CHROMIUM = ["Cache", "Code Cache", "GPUCache"]  # dans chaque profil
DOSSIER_FIREFOX = ("Mozilla", "Firefox", "Profiles")
CACHE_FIREFOX = "cache2"  # dans chaque profil


# --- Construction des listes ----------------------------------------------------
def _normaliser(chemin: Path) -> Path:
    """Résout un chemin puis le met en minuscules (Windows ignore la casse)."""
    return Path(os.path.normcase(Path(chemin).resolve()))


def _env(nom: str, defaut: str) -> Path:
    """Lit une variable d'environnement contenant un chemin."""
    return Path(os.environ.get(nom) or defaut)


_DOSSIER_UTILISATEUR = _normaliser(Path.home())
_DOSSIER_WINDOWS = _normaliser(_env("SystemRoot", r"C:\Windows"))
_LOCAL_APPDATA = _normaliser(
    _env("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
)

# Liste noire : tout ce qui est À L'INTÉRIEUR de ces dossiers est refusé...
_LISTE_NOIRE = [
    _DOSSIER_WINDOWS,
    _normaliser(_env("ProgramFiles", r"C:\Program Files")),
    _normaliser(_env("ProgramFiles(x86)", r"C:\Program Files (x86)")),
    _normaliser(_env("ProgramData", r"C:\ProgramData")),
    _DOSSIER_UTILISATEUR / "appdata",
    _LOCAL_APPDATA,
    _normaliser(_env("APPDATA", str(Path.home() / "AppData" / "Roaming"))),
]

# ... sauf ces exceptions précises (les caches de navigateurs sont gérés à part).
_EXCEPTIONS = [
    _DOSSIER_WINDOWS / "temp",
    _normaliser(Path(tempfile.gettempdir())),  # %TEMP%
]

# Nom de dossier refusé où qu'il se trouve (même hors de C:\Windows).
_NOMS_INTERDITS = {"system32"}


# --- Vérification ---------------------------------------------------------------
def est_sur(chemin: Path | str) -> bool:
    """Indique si un chemin peut être proposé au nettoyage.

    Étapes :
    1. résolution avec Path.resolve() : les « .. » et les liens symboliques
       sont suivis, on obtient le VRAI emplacement visé ;
    2. refus des racines (C:\\, dossier utilisateur entier) ;
    3. refus de tout chemin contenant un dossier « System32 » ;
    4. acceptation des exceptions (%TEMP%, C:\\Windows\\Temp, caches navigateurs) ;
    5. refus de tout ce qui est dans la liste noire ;
    6. sinon, accepté.
    """
    try:
        reel = _normaliser(Path(chemin))
    except (OSError, RuntimeError, ValueError):
        # Impossible de savoir où mène le chemin : par prudence, on refuse.
        return False

    # Racine d'un disque (C:\) ou dossier utilisateur entier.
    if reel == Path(reel.anchor) or reel == _DOSSIER_UTILISATEUR:
        return False

    if any(partie in _NOMS_INTERDITS for partie in reel.parts):
        return False

    if any(reel.is_relative_to(e) for e in _EXCEPTIONS):
        return True
    if _est_cache_navigateur(reel):
        return True

    return not any(reel.is_relative_to(interdit) for interdit in _LISTE_NOIRE)


def _est_cache_navigateur(reel: Path) -> bool:
    """Vrai si le chemin (déjà normalisé) est dans un cache de navigateur.

    Forme attendue, relative à %LOCALAPPDATA% :
    <éditeur>\\<navigateur>\\User Data\\<profil>\\<Cache|Code Cache|GPUCache>\\...
    Mozilla\\Firefox\\Profiles\\<profil>\\cache2\\...
    """
    if not reel.is_relative_to(_LOCAL_APPDATA):
        return False
    parties = reel.relative_to(_LOCAL_APPDATA).parts
    if len(parties) < 5:  # il faut au moins descendre jusqu'au dossier de cache
        return False
    base, cache = parties[:3], parties[4]

    for dossier in DOSSIERS_CHROMIUM:
        if base == _minuscules(dossier) and cache in _minuscules(CACHES_CHROMIUM):
            return True
    return base == _minuscules(DOSSIER_FIREFOX) and cache == CACHE_FIREFOX.lower()


def _minuscules(noms) -> tuple[str, ...]:
    """Met chaque nom d'une liste en minuscules."""
    return tuple(nom.lower() for nom in noms)
