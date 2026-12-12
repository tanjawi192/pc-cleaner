"""Nettoyage : envoi des fichiers à la corbeille et vidage de la corbeille.

Deux fonctions publiques :
- nettoyer(resultats, simulation=True) : envoie des fichiers à la corbeille
  avec send2trash (jamais de suppression définitive). Par défaut, c'est une
  SIMULATION : rien n'est touché, on montre seulement ce qui serait fait ;
- vider_corbeille(confirme=False) : vide la corbeille Windows (définitif),
  uniquement si on lui passe explicitement confirme=True.

Chaque action est écrite dans un journal (logs/nettoyage.log).

Défense en profondeur : même si le scanner a déjà filtré les chemins, on
revérifie tout juste avant d'agir (est_sur(), niveau de risque, type de
fichier). Une erreur ailleurs dans le programme ne peut donc pas, à elle
seule, provoquer la suppression d'un fichier interdit.
"""

import ctypes
import os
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
from scanner.utils import formater_taille

# Journal à la racine du projet : <projet>/logs/nettoyage.log.
# Lu au moment de l'appel (et non figé à l'import) pour que les tests
# puissent le rediriger vers tmp_path.
CHEMIN_JOURNAL = Path(__file__).resolve().parent.parent / "logs" / "nettoyage.log"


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
        espace_libere : octets libérés (ou qui le seraient).
        ignores : (chemin, raison) pour chaque fichier non traité.
    """

    simulation: bool
    envoyes: list[Path] = field(default_factory=list)
    espace_libere: int = 0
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
def nettoyer(
    resultats: Iterable[Resultat],
    simulation: bool = True,
    afficher: Callable[[str], None] | None = print,
    journal: Path | None = None,
) -> Bilan:
    """Envoie les fichiers des résultats à la corbeille, après revérification.

    Args:
        resultats : éléments trouvés par le scanner et choisis par l'utilisateur.
        simulation : True par défaut. Si True, aucun fichier n'est touché :
            on affiche seulement ce qui serait envoyé à la corbeille.
        afficher : fonction appelée avec une ligne de texte par fichier en
            simulation (print par défaut, None pour ne rien afficher).
        journal : fichier journal (par défaut logs/nettoyage.log).

    Returns:
        Un Bilan : fichiers envoyés, espace libéré, fichiers ignorés et pourquoi.
    """
    bilan = Bilan(simulation=simulation)
    prefixe = "SIMULATION " if simulation else ""

    for r in resultats:
        chemin = Path(r.chemin)
        raison, taille = _verifier(r)

        if raison is not None:
            bilan.ignores.append((chemin, raison))
            journaliser(chemin, taille, f"{prefixe}IGNORÉ ({raison.value})", journal)
            continue

        if simulation:
            if afficher is not None:
                afficher(f"  [simulation] {formater_taille(taille):>10}  {chemin}")
            bilan.envoyes.append(chemin)
            bilan.espace_libere += taille
            journaliser(chemin, taille, "SIMULATION serait envoyé à la corbeille", journal)
            continue

        try:
            send2trash.send2trash(str(chemin))
        except FileNotFoundError:
            raison = Raison.INTROUVABLE
        except OSError:
            # Fichier ouvert par un programme, accès refusé... : on passe.
            # (send2trash signale ces cas par une OSError ou une sous-classe.)
            raison = Raison.VERROUILLE

        if raison is not None:
            bilan.ignores.append((chemin, raison))
            journaliser(chemin, taille, f"IGNORÉ ({raison.value})", journal)
        else:
            bilan.envoyes.append(chemin)
            bilan.espace_libere += taille
            journaliser(chemin, taille, "envoyé à la corbeille", journal)

    return bilan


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
