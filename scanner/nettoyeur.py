"""Nettoyage : envoi des fichiers à la corbeille et vidage de la corbeille.

Deux fonctions publiques :
- nettoyer(resultats, simulation=True) : envoie des fichiers à la corbeille
  avec send2trash, par lots (jamais de suppression définitive). Par défaut,
  c'est une SIMULATION : rien n'est touché, on montre seulement ce qui serait
  fait ;
- vider_corbeille(confirme=False) : vide la corbeille Windows (définitif),
  uniquement si on lui passe explicitement confirme=True.

Chaque action est écrite dans un journal (voir dossier_journal()).

Défense en profondeur : même si le scanner a déjà filtré les chemins, on
revérifie tout juste avant d'agir (est_sur(), niveau de risque, type de
fichier). Une erreur ailleurs dans le programme ne peut donc pas, à elle
seule, provoquer la suppression d'un fichier interdit.
"""

import ctypes
import os
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

import send2trash

from scanner import corbeille
from scanner.resultat import Resultat
from scanner.securite import est_sur
from scanner.utils import Progression, Suivi, formater_taille

NOM_APPLICATION = "PCCleaner"


def dossier_journal(exe: bool | None = None) -> Path:
    """Dossier du journal, selon la façon dont l'application est lancée.

    - avec Python (python main.py) : <projet>/logs, pratique pour développer ;
    - en .exe (PyInstaller) : %LOCALAPPDATA%\\PCCleaner\\logs. Une fois
      installé (ex. dans C:\\Program Files), le dossier du programme n'est
      pas modifiable sans droits administrateur, alors que le dossier
      %LOCALAPPDATA% de l'utilisateur l'est toujours.

    Args:
        exe : True si on tourne en .exe. Par défaut, on le détecte :
            PyInstaller ajoute l'attribut sys.frozen (« programme figé »).
    """
    if exe is None:
        exe = getattr(sys, "frozen", False)
    if exe:
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        return Path(base) / NOM_APPLICATION / "logs"
    return Path(__file__).resolve().parent.parent / "logs"


# Lu au moment de l'appel (et non figé à l'import) pour que les tests
# puissent le rediriger vers tmp_path.
CHEMIN_JOURNAL = dossier_journal() / "nettoyage.log"


class Raison(Enum):
    """Pourquoi un résultat a été ignoré (texte lisible en valeur)."""

    CHEMIN_INTERDIT = "chemin interdit (règles de sécurité)"
    SIGNALE_SEULEMENT = "signalé seulement, jamais supprimé"
    CORBEILLE = "la corbeille se vide avec vider_corbeille()"
    DOSSIER = "dossier (seuls les fichiers sont nettoyés)"
    INTROUVABLE = "fichier introuvable (déjà supprimé ?)"
    VERROUILLE = "verrouillé, en cours d'utilisation ou accès refusé"


@dataclass
class Bilan:
    """Résumé d'un nettoyage (ou d'une simulation).

    Attributs :
        simulation : True si rien n'a été touché.
        envoyes : fichiers envoyés à la corbeille (ou qui le seraient).
        taille_envoyee : octets envoyés à la corbeille (ou qui le seraient).
            Attention : ce n'est PAS de l'espace libéré. Les fichiers restent
            sur le disque tant que la corbeille n'est pas vidée.
        ignores : (chemin, raison) pour chaque fichier non traité.
    """

    simulation: bool
    envoyes: list[Path] = field(default_factory=list)
    taille_envoyee: int = 0
    ignores: list[tuple[Path, Raison]] = field(default_factory=list)

    @property
    def nb_envoyes(self) -> int:
        return len(self.envoyes)

    @property
    def nb_verrouilles(self) -> int:
        """Fichiers verrouillés, comptés à part."""
        return self.par_raison()[Raison.VERROUILLE]

    def par_raison(self) -> Counter:
        """Nombre de fichiers ignorés pour chaque raison."""
        return Counter(raison for _, raison in self.ignores)


# --- Journal --------------------------------------------------------------------
def journaliser(chemin: Path | str, taille: int, resultat: str,
                journal: Path | None = None) -> None:
    """Ajoute une ligne au journal : date | résultat | taille | chemin.

    Une erreur d'écriture du journal ne doit pas interrompre le nettoyage :
    elle est donc ignorée.
    """
    journal = journal or CHEMIN_JOURNAL
    date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ligne = f"{date} | {resultat} | {formater_taille(taille)} | {chemin}\n"
    try:
        journal.parent.mkdir(parents=True, exist_ok=True)
        with journal.open("a", encoding="utf-8") as f:
            f.write(ligne)
    except OSError:
        pass


# --- Envoi à la corbeille -------------------------------------------------------
# Nombre de fichiers envoyés à send2trash en un seul appel. Chaque appel coûte
# cher (Windows prépare une opération du shell) : grouper est bien plus rapide
# que d'appeler send2trash pour chaque fichier.
TAILLE_LOT = 200


def nettoyer(
    resultats: Iterable[Resultat],
    simulation: bool = True,
    afficher: Callable[[str], None] | None = print,
    journal: Path | None = None,
    progression: Progression | None = None,
    taille_lot: int = TAILLE_LOT,
) -> Bilan:
    """Envoie les fichiers des résultats à la corbeille, par lots, après revérification.

    Chaque fichier passe TOUTES les vérifications de sécurité (_verifier) avant
    d'entrer dans un lot. Si l'envoi d'un lot échoue (un fichier verrouillé
    dedans, par exemple), le lot est réessayé fichier par fichier : on trouve
    ainsi le fautif sans perdre les autres.

    Args:
        resultats : éléments trouvés par le scanner et choisis par l'utilisateur.
        simulation : True par défaut. Si True, aucun fichier n'est touché :
            on affiche seulement ce qui serait envoyé à la corbeille.
        afficher : fonction appelée avec une ligne de texte par fichier en
            simulation (print par défaut, None pour ne rien afficher).
        journal : fichier journal (par défaut CHEMIN_JOURNAL).
        progression : callback optionnel appelé régulièrement avec
            (résultats traités, total), et une dernière fois avec (total, total).
        taille_lot : nombre maximal de fichiers par appel à send2trash.

    Returns:
        Un Bilan : fichiers envoyés, taille envoyée, fichiers ignorés et pourquoi.
    """
    resultats = list(resultats)  # pour connaître le total dès le départ
    bilan = Bilan(simulation=simulation)
    suivi = Suivi(progression, total=len(resultats))
    prefixe = "SIMULATION " if simulation else ""
    lot: list[tuple[Path, int]] = []  # (chemin, taille) vérifiés, en attente

    for r in resultats:
        chemin = Path(r.chemin)
        raison, taille = _verifier(r)

        if raison is not None:
            _ignorer(bilan, chemin, taille, raison, prefixe, journal)
            suivi.avancer()
            continue

        if simulation:
            if afficher is not None:
                afficher(f"  [simulation] {formater_taille(taille):>10}  {chemin}")
            _envoye(bilan, chemin, taille, "SIMULATION serait envoyé à la corbeille",
                    journal)
            suivi.avancer()
            continue

        # Le fichier a passé toutes les vérifications : il peut entrer dans le lot.
        lot.append((chemin, taille))
        if len(lot) >= taille_lot:
            _envoyer_lot(lot, bilan, journal)
            suivi.avancer(len(lot))
            lot = []

    if lot:  # dernier lot, incomplet
        _envoyer_lot(lot, bilan, journal)
        suivi.avancer(len(lot))

    suivi.terminer()
    return bilan


def _envoyer_lot(lot: list[tuple[Path, int]], bilan: Bilan,
                 journal: Path | None) -> None:
    """Envoie un lot de fichiers DÉJÀ VÉRIFIÉS à la corbeille en un seul appel.

    En cas d'échec, réessaie fichier par fichier (voir _envoyer_un_par_un).
    """
    try:
        send2trash.send2trash([str(chemin) for chemin, _ in lot])
    except OSError:
        # Un fichier au moins a posé problème. On ne sait pas lequel, ni si
        # Windows a déjà traité une partie du lot : on reprend un par un.
        _envoyer_un_par_un(lot, bilan, journal)
        return

    for chemin, taille in lot:
        _envoye(bilan, chemin, taille, "envoyé à la corbeille", journal)


def _envoyer_un_par_un(lot: list[tuple[Path, int]], bilan: Bilan,
                       journal: Path | None) -> None:
    """Repli après l'échec d'un lot : chaque fichier est envoyé séparément."""
    for chemin, taille in lot:
        # L'échec du lot a pu être partiel : Windows a peut-être déjà mis
        # certains fichiers à la corbeille avant de buter sur le fautif.
        # Un fichier qui existait il y a un instant (vérifié par _verifier)
        # et qui a disparu a donc, selon toute probabilité, été envoyé par le lot.
        if not os.path.lexists(chemin):
            _envoye(bilan, chemin, taille,
                    "envoyé à la corbeille (pendant le lot)", journal)
            continue
        try:
            send2trash.send2trash(str(chemin))
        except FileNotFoundError:
            _ignorer(bilan, chemin, taille, Raison.INTROUVABLE, "", journal)
        except OSError:
            # Fichier ouvert par un programme, accès refusé... : on passe.
            # (send2trash signale ces cas par une OSError ou une sous-classe.)
            _ignorer(bilan, chemin, taille, Raison.VERROUILLE, "", journal)
        else:
            _envoye(bilan, chemin, taille, "envoyé à la corbeille", journal)


def _envoye(bilan: Bilan, chemin: Path, taille: int, texte: str,
            journal: Path | None) -> None:
    """Note dans le bilan et le journal un fichier envoyé (ou qui le serait)."""
    bilan.envoyes.append(chemin)
    bilan.taille_envoyee += taille
    journaliser(chemin, taille, texte, journal)


def _ignorer(bilan: Bilan, chemin: Path, taille: int, raison: Raison,
             prefixe: str, journal: Path | None) -> None:
    """Note dans le bilan et le journal un fichier ignoré, avec sa raison."""
    bilan.ignores.append((chemin, raison))
    journaliser(chemin, taille, f"{prefixe}IGNORÉ ({raison.value})", journal)


def _verifier(r: Resultat) -> tuple[Raison | None, int]:
    """Revérifie un résultat juste avant d'agir.

    Renvoie (raison du refus ou None si tout va bien, taille actuelle).
    La taille est relue sur le disque : le fichier a pu changer depuis le scan.
    """
    chemin = Path(r.chemin)

    if not r.risque.supprimable:
        return Raison.SIGNALE_SEULEMENT, r.taille
    if r.categorie == corbeille.CATEGORIE or any(
        partie.lower() == "$recycle.bin" for partie in chemin.parts
    ):
        return Raison.CORBEILLE, r.taille
    if not est_sur(chemin):
        return Raison.CHEMIN_INTERDIT, r.taille

    try:
        infos = os.stat(chemin, follow_symlinks=False)
    except FileNotFoundError:
        return Raison.INTROUVABLE, r.taille
    except OSError:
        return Raison.VERROUILLE, r.taille
    if chemin.is_dir():
        return Raison.DOSSIER, r.taille
    return None, infos.st_size


# --- Vidage de la corbeille -----------------------------------------------------
# Options de SHEmptyRecycleBinW (doc Microsoft) : la confirmation est faite
# par notre propre programme, donc on coupe la fenêtre de Windows.
_SHERB_NOCONFIRMATION = 0x1
_SHERB_NOPROGRESSUI = 0x2
_SHERB_NOSOUND = 0x4


def vider_corbeille(confirme: bool = False, journal: Path | None = None) -> bool:
    """Vide DÉFINITIVEMENT la corbeille de tous les disques.

    C'est la seule suppression définitive du programme (on ne peut pas envoyer
    la corbeille à la corbeille). Elle ne s'exécute que si confirme vaut
    exactement True : ni "oui", ni 1, ni une autre valeur « vraie ».

    Returns:
        True si la corbeille a été vidée, False sinon.
    """
    if confirme is not True:
        return False

    contenu = corbeille.analyser()  # pour le journal : taille avant vidage
    taille = sum(r.taille for r in contenu)
    nb = sum(r.nb_fichiers for r in contenu)

    code = _appeler_shemptyrecyclebin()
    reussi = code == 0  # 0 = S_OK
    resultat = (
        f"CORBEILLE VIDÉE ({nb} éléments, définitif)"
        if reussi
        else f"ÉCHEC du vidage de la corbeille (code {code:#x})"
    )
    journaliser("Corbeille (tous les disques)", taille, resultat, journal)
    return reussi


def _appeler_shemptyrecyclebin() -> int:
    """Appelle SHEmptyRecycleBinW de shell32.dll et renvoie son code (HRESULT).

    Isolé dans une fonction à part pour que les tests puissent le remplacer.
    """
    try:
        fonction = ctypes.windll.shell32.SHEmptyRecycleBinW
    except (AttributeError, OSError):
        return -1  # pas sous Windows
    # hwnd=None (pas de fenêtre parente), pszRootPath=None (tous les disques)
    code = fonction(None, None,
                    _SHERB_NOCONFIRMATION | _SHERB_NOPROGRESSUI | _SHERB_NOSOUND)
    return code & 0xFFFFFFFF  # HRESULT en entier positif, pour l'affichage
