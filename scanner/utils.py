"""Fonctions utilitaires partagées par les modules du scanner.

- parcours de dossiers tolérant aux erreurs (fichiers verrouillés, accès refusé) ;
- calcul de la taille d'un dossier ;
- formatage d'une taille en texte lisible ;
- vérification qu'un chemin n'est pas dans un dossier interdit.
"""

import os
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

from scanner.resultat import Resultat

# --- Dossiers interdits (voir règles de sécurité dans CLAUDE.md) -------------
_DOSSIER_WINDOWS = Path(os.environ.get("SystemRoot", r"C:\Windows"))
_DOSSIERS_INTERDITS = [
    _DOSSIER_WINDOWS,
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
]
# Seule exception autorisée à l'intérieur de C:\Windows
_EXCEPTIONS_AUTORISEES = [_DOSSIER_WINDOWS / "Temp"]


def _normaliser(chemin: Path) -> Path:
    """Met un chemin en minuscules : Windows ne distingue pas la casse."""
    return Path(os.path.normcase(chemin))


def est_chemin_autorise(chemin: Path) -> bool:
    """Indique si un chemin peut être proposé au nettoyage.

    Le chemin est d'abord résolu (liens symboliques et « .. » suivis) pour
    qu'on ne puisse pas contourner l'interdiction par un détour.
    """
    try:
        reel = _normaliser(Path(chemin).resolve())
    except OSError:
        # Impossible de savoir où mène le chemin : par prudence, on refuse.
        return False

    for exception in _EXCEPTIONS_AUTORISEES:
        if reel.is_relative_to(_normaliser(exception)):
            return True
    for interdit in _DOSSIERS_INTERDITS:
        if reel.is_relative_to(_normaliser(interdit)):
            return False
    return True


# --- Parcours de dossiers -----------------------------------------------------
def lister_fichiers(
    dossier: Path, exclusions: set[str] | None = None
) -> Iterator[tuple[Path, os.stat_result]]:
    """Parcourt récursivement un dossier et renvoie (chemin, infos) par fichier.

    Les fichiers ou sous-dossiers inaccessibles sont ignorés sans planter.
    Les liens symboliques et les « jonctions » Windows ne sont pas suivis,
    pour ne pas sortir du dossier analysé.

    Args:
        dossier : dossier de départ.
        exclusions : noms de sous-dossiers à ne pas explorer (ex. {"AppData"}),
            comparés sans tenir compte de la casse.
    """
    exclus = {nom.lower() for nom in (exclusions or set())}

    # Path.walk() visite chaque dossier et donne la liste de ses
    # sous-dossiers et de ses fichiers. on_error=None : les dossiers
    # illisibles sont simplement sautés.
    for racine, sous_dossiers, fichiers in Path(dossier).walk(on_error=None):
        # En modifiant sous_dossiers « sur place » ([:] = ...), on dit à
        # walk() de ne pas descendre dans les dossiers retirés.
        sous_dossiers[:] = [
            nom
            for nom in sous_dossiers
            if nom.lower() not in exclus and not _est_lien(racine / nom)
        ]
        for nom in fichiers:
            chemin = racine / nom
            try:
                infos = chemin.stat(follow_symlinks=False)
            except OSError:
                # PermissionError, fichier verrouillé ou supprimé entre-temps :
                # toutes ces erreurs héritent d'OSError. On passe au suivant.
                continue
            yield chemin, infos


def _est_lien(chemin: Path) -> bool:
    """Vrai si le chemin est un lien symbolique ou une jonction Windows."""
    try:
        return chemin.is_symlink() or chemin.is_junction()
    except OSError:
        return True  # dans le doute, on ne le suit pas


def taille_dossier(dossier: Path) -> int:
    """Calcule la taille totale (en octets) d'un dossier, récursivement.

    Les fichiers inaccessibles sont ignorés. Renvoie 0 si le dossier
    n'existe pas.
    """
    return sum(infos.st_size for _, infos in lister_fichiers(dossier))


def resultats_dossier(
    dossier: Path,
    categorie: str,
    exclusions: set[str] | None = None,
    garder: Callable[[os.stat_result], bool] | None = None,
) -> list[Resultat]:
    """Crée un Resultat pour chaque fichier autorisé contenu dans un dossier.

    Args:
        garder : fonction optionnelle qui reçoit les infos d'un fichier
            (taille, dates...) et renvoie True s'il faut le garder. Elle est
            appliquée AVANT la vérification du chemin, qui est plus coûteuse.
    """
    resultats = []
    for chemin, infos in lister_fichiers(dossier, exclusions):
        if garder is not None and not garder(infos):
            continue
        if not est_chemin_autorise(chemin):
            continue
        resultats.append(
            Resultat(
                chemin=chemin,
                taille=infos.st_size,
                date_modif=datetime.fromtimestamp(infos.st_mtime),
                categorie=categorie,
            )
        )
    return resultats


# --- Formatage ----------------------------------------------------------------
_UNITES = ["o", "ko", "Mo", "Go", "To"]


def formater_taille(octets: int) -> str:
    """Convertit une taille en octets en texte lisible, ex. 1536 -> "1,5 ko".

    On divise par 1024 tant que la valeur est trop grande pour l'unité.
    Le séparateur décimal est la virgule, à la française.
    """
    valeur = float(octets)
    for unite in _UNITES:
        if abs(valeur) < 1024 or unite == _UNITES[-1]:
            break
        valeur /= 1024

    if unite == "o":
        return f"{int(valeur)} o"
    return f"{valeur:.1f} {unite}".replace(".", ",")
