"""Fonctions utilitaires partagées par les modules du scanner.

- parcours de dossiers tolérant aux erreurs (fichiers verrouillés, accès refusé) ;
- calcul de la taille d'un dossier ;
- ouverture de l'Explorateur sur un fichier (lecture seule) ;
- formatage d'une taille, d'un nombre et d'un pluriel en texte lisible.

La vérification des chemins interdits est dans securite.py.
"""

import os
import subprocess
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

from scanner.resultat import Resultat
from scanner.securite import NiveauRisque, est_sur

# --- Progression --------------------------------------------------------------
# Type d'une fonction de rappel (« callback ») de progression : elle reçoit
# (fait, total). total vaut None quand on ne le connaît pas encore (pendant
# une analyse, on découvre les fichiers au fur et à mesure).
Progression = Callable[[int, int | None], None]

# Nombre d'éléments traités entre deux appels du callback : l'appeler pour
# chaque fichier ralentirait inutilement (et ferait clignoter l'affichage).
INTERVALLE_PROGRESSION = 500


class Suivi:
    """Compte les éléments traités et appelle le callback de temps en temps.

    Si aucun callback n'est donné (progression=None), il ne fait rien :
    le code qui l'utilise n'a donc pas besoin de tester ce cas.
    """

    def __init__(self, progression: Progression | None, total: int | None = None,
                 intervalle: int = INTERVALLE_PROGRESSION):
        self.progression = progression
        self.total = total
        self.intervalle = intervalle
        self.fait = 0
        self._dernier_appel = 0

    def avancer(self, n: int = 1) -> None:
        """Ajoute n éléments traités ; prévient le callback tous les `intervalle`."""
        self.fait += n
        if self.fait - self._dernier_appel >= self.intervalle:
            self._appeler(self.total)

    def terminer(self) -> None:
        """Dernier appel : (fait, total). Si le total était inconnu, c'est `fait`."""
        self._appeler(self.total if self.total is not None else self.fait)

    def _appeler(self, total: int | None) -> None:
        self._dernier_appel = self.fait
        if self.progression is not None:
            self.progression(self.fait, total)


# --- Parcours de dossiers -----------------------------------------------------
def lister_fichiers(
    dossier: Path, exclusions: set[str] | None = None, suivi: Suivi | None = None
) -> Iterator[tuple[Path, os.stat_result]]:
    """Parcourt récursivement un dossier et renvoie (chemin, infos) par fichier.

    Les fichiers ou sous-dossiers inaccessibles sont ignorés sans planter.
    Les liens symboliques et les « jonctions » Windows ne sont pas suivis,
    pour ne pas sortir du dossier analysé.

    Args:
        dossier : dossier de départ.
        exclusions : noms de sous-dossiers à ne pas explorer (ex. {"AppData"}),
            comparés sans tenir compte de la casse.
        suivi : compteur de progression optionnel, avancé à chaque fichier vu.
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
            if suivi is not None:
                suivi.avancer()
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
    risque: NiveauRisque,
    exclusions: set[str] | None = None,
    garder: Callable[[Path, os.stat_result], bool] | None = None,
    suivi: Suivi | None = None,
) -> list[Resultat]:
    """Crée un Resultat pour chaque fichier autorisé contenu dans un dossier.

    Args:
        risque : niveau de risque à attribuer à chaque Resultat.
        garder : fonction optionnelle qui reçoit le chemin et les infos d'un
            fichier (taille, dates...) et renvoie True s'il faut le garder.
            Elle est appliquée AVANT la vérification du chemin, plus coûteuse.
        suivi : compteur de progression optionnel (fichiers examinés).
    """
    resultats = []
    for chemin, infos in lister_fichiers(dossier, exclusions, suivi):
        if garder is not None and not garder(chemin, infos):
            continue
        if not est_sur(chemin):
            continue
        resultats.append(
            Resultat(
                chemin=chemin,
                taille=infos.st_size,
                date_modif=datetime.fromtimestamp(infos.st_mtime),
                categorie=categorie,
                risque=risque,
            )
        )
    return resultats


# --- Explorateur Windows ------------------------------------------------------
def commande_emplacement(chemin: Path) -> str:
    """Commande qui ouvre l'Explorateur avec le fichier sélectionné.

    « explorer /select,"chemin" » ouvre le dossier parent et surligne le
    fichier. Les guillemets protègent les chemins contenant des espaces ;
    un nom de fichier Windows ne peut pas contenir de guillemet.
    """
    return f'explorer.exe /select,"{chemin}"'


def ouvrir_emplacement(chemin: Path) -> None:
    """Ouvre l'Explorateur sur le fichier (ne modifie rien sur le disque)."""
    # Une chaîne (et non une liste) : Python ne doit pas réécrire les
    # guillemets, car l'Explorateur attend exactement /select,"chemin".
    subprocess.Popen(commande_emplacement(chemin))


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


def formater_nombre(n: int) -> str:
    """Écrit un nombre avec une espace entre les milliers, ex. 11330 -> "11 330".

    f"{n:,}" donne "11,330" (séparateur anglais) : on remplace la virgule.
    """
    return f"{n:,}".replace(",", " ")


def pluriel(n: int, singulier: str, mot_pluriel: str | None = None) -> str:
    """Nombre suivi du mot accordé, ex. "1 fichier", "11 330 fichiers".

    En français, 0 et 1 sont au singulier (« 0 fichier »). Par défaut le
    pluriel est le singulier suivi d'un « s ».
    """
    mot = singulier if abs(n) < 2 else (mot_pluriel or singulier + "s")
    return f"{formater_nombre(n)} {mot}"
