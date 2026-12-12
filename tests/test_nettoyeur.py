"""Tests du nettoyeur (scanner/nettoyeur.py).

Sécurité des tests :
- les fichiers sont créés uniquement dans tmp_path ;
- send2trash est TOUJOURS remplacé par un faux (fixture autouse) : la vraie
  corbeille n'est jamais remplie ;
- le vidage de la corbeille (SHEmptyRecycleBinW) est remplacé par un faux ;
- le journal est redirigé vers tmp_path, pas vers logs/.
"""

import os
from datetime import datetime
from pathlib import Path

import pytest

from scanner import nettoyeur
from scanner.nettoyeur import Raison, nettoyer, vider_corbeille
from scanner.resultat import Resultat
from scanner.securite import NiveauRisque

WINDOWS = Path(os.environ.get("SystemRoot", r"C:\Windows"))


class FauxSend2trash:
    """Remplace send2trash : note les appels au lieu d'agir.

    Les chemins de `verrouilles` lèvent une PermissionError, comme le ferait
    Windows pour un fichier ouvert par un autre programme.
    """

    def __init__(self):
        self.appels: list[Path] = []
        self.verrouilles: set[Path] = set()

    def __call__(self, chemin):
        chemin = Path(chemin)
        if chemin in self.verrouilles:
            raise PermissionError(32, "Le fichier est utilisé par un autre processus")
        self.appels.append(chemin)


@pytest.fixture(autouse=True)
def faux_send2trash(monkeypatch, tmp_path):
    """Appliquée à tous les tests : faux send2trash + journal dans tmp_path."""
    faux = FauxSend2trash()
    monkeypatch.setattr(nettoyeur.send2trash, "send2trash", faux)
    monkeypatch.setattr(nettoyeur, "CHEMIN_JOURNAL", tmp_path / "logs" / "test.log")
    return faux


@pytest.fixture
def faux_vidage(monkeypatch):
    """Remplace l'appel Windows qui vide la corbeille ; compte les appels."""
    appels = []

    def faux():
        appels.append(True)
        return 0  # S_OK

    monkeypatch.setattr(nettoyeur, "_appeler_shemptyrecyclebin", faux)
    monkeypatch.setattr(nettoyeur.corbeille, "analyser", lambda: [])
    return appels


def _fichier(dossier: Path, nom: str, taille: int = 100) -> Path:
    chemin = dossier / nom
    chemin.write_bytes(b"x" * taille)
    return chemin


def _resultat(chemin: Path, risque=NiveauRisque.SUR, taille: int = 100,
              categorie: str = "Test") -> Resultat:
    return Resultat(chemin=chemin, taille=taille, date_modif=datetime.now(),
                    categorie=categorie, risque=risque)


# --- Simulation -----------------------------------------------------------------
def test_simulation_par_defaut_ne_touche_a_rien(tmp_path, faux_send2trash):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 100) for i in range(3)]
    lignes = []

    bilan = nettoyer([_resultat(f) for f in fichiers], afficher=lignes.append)

    assert bilan.simulation is True
    assert faux_send2trash.appels == []  # send2trash jamais appelé
    assert all(f.exists() for f in fichiers)  # fichiers intacts
    assert bilan.nb_envoyes == 3  # ... mais annoncés
    assert bilan.espace_libere == 300
    assert len(lignes) == 3  # une ligne affichée par fichier


# --- Nettoyage réel (avec le faux send2trash) -----------------------------------
def test_nettoyage_envoie_a_la_corbeille(tmp_path, faux_send2trash):
    a = _fichier(tmp_path, "a.tmp", 100)
    b = _fichier(tmp_path, "b.tmp", 250)

    bilan = nettoyer([_resultat(a), _resultat(b)], simulation=False)

    assert faux_send2trash.appels == [a, b]
    assert bilan.nb_envoyes == 2
    assert bilan.espace_libere == 350  # taille relue sur le disque
    assert bilan.ignores == []


# --- Refus ----------------------------------------------------------------------
def test_chemin_interdit_refuse_meme_dans_la_liste(tmp_path, faux_send2trash):
    autorise = _fichier(tmp_path, "ok.tmp")
    interdits = [
        WINDOWS / "System32" / "kernel32.dll",
        WINDOWS / "explorer.exe",
        Path(r"C:\Program Files"),
    ]
    resultats = [_resultat(c) for c in interdits] + [_resultat(autorise)]

    bilan = nettoyer(resultats, simulation=False)

    assert faux_send2trash.appels == [autorise]
    assert bilan.ignores == [(c, Raison.CHEMIN_INTERDIT) for c in interdits]


def test_chemin_interdit_via_dotdot(tmp_path, faux_send2trash):
    # Commence dans tmp_path mais remonte jusqu'à la racine puis vers Windows.
    remontee = Path(tmp_path, *[".."] * len(tmp_path.parts), "Windows", "notepad.exe")

    bilan = nettoyer([_resultat(remontee)], simulation=False)

    assert faux_send2trash.appels == []
    assert bilan.ignores == [(remontee, Raison.CHEMIN_INTERDIT)]


def test_signale_seulement_refuse(tmp_path, faux_send2trash):
    gros = _fichier(tmp_path, "gros.iso")

    for simulation in (True, False):
        bilan = nettoyer([_resultat(gros, NiveauRisque.SIGNALE_SEULEMENT)],
                         simulation=simulation, afficher=None)
        assert bilan.nb_envoyes == 0
        assert bilan.ignores == [(gros, Raison.SIGNALE_SEULEMENT)]

    assert faux_send2trash.appels == []
    assert gros.exists()


def test_corbeille_jamais_envoyee_a_la_corbeille(faux_send2trash):
    r = _resultat(Path(r"C:\$Recycle.Bin"), NiveauRisque.A_VERIFIER,
                  categorie=nettoyeur.corbeille.CATEGORIE)

    bilan = nettoyer([r], simulation=False)

    assert faux_send2trash.appels == []
    assert bilan.ignores[0][1] is Raison.CORBEILLE


def test_dossier_refuse(tmp_path, faux_send2trash):
    dossier = tmp_path / "un_dossier"
    dossier.mkdir()

    bilan = nettoyer([_resultat(dossier)], simulation=False)

    assert faux_send2trash.appels == []
    assert bilan.ignores == [(dossier, Raison.DOSSIER)]


def test_fichier_disparu_ignore(tmp_path, faux_send2trash):
    absent = tmp_path / "deja_supprime.tmp"

    bilan = nettoyer([_resultat(absent)], simulation=False)

    assert faux_send2trash.appels == []
    assert bilan.ignores == [(absent, Raison.INTROUVABLE)]


def test_fichier_verrouille_ignore_sans_planter(tmp_path, faux_send2trash):
    libre = _fichier(tmp_path, "libre.tmp", 100)
    bloque = _fichier(tmp_path, "bloque.tmp", 500)
    apres = _fichier(tmp_path, "apres.tmp", 100)
    faux_send2trash.verrouilles.add(bloque)

    bilan = nettoyer([_resultat(f) for f in (libre, bloque, apres)],
                     simulation=False)

    # Le fichier verrouillé n'empêche pas de traiter le suivant.
    assert faux_send2trash.appels == [libre, apres]
    assert bilan.nb_envoyes == 2
    assert bilan.espace_libere == 200  # le fichier bloqué n'est pas compté
    assert bilan.nb_verrouilles == 1
    assert bilan.ignores == [(bloque, Raison.VERROUILLE)]


# --- Journal --------------------------------------------------------------------
def test_journal_une_ligne_par_action(tmp_path):
    ok = _fichier(tmp_path, "ok.tmp")
    gros = _fichier(tmp_path, "gros.iso")
    journal = tmp_path / "journal.log"

    nettoyer([_resultat(ok), _resultat(gros, NiveauRisque.SIGNALE_SEULEMENT)],
             simulation=False, journal=journal)

    lignes = journal.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 2
    assert "envoyé à la corbeille" in lignes[0] and str(ok) in lignes[0]
    assert "IGNORÉ" in lignes[1] and str(gros) in lignes[1]
    datetime.strptime(lignes[0].split(" | ")[0], "%Y-%m-%d %H:%M:%S")  # date valide


# --- Vidage de la corbeille -----------------------------------------------------
@pytest.mark.parametrize("valeur", [False, None, "oui", 1, "True"])
def test_vider_corbeille_sans_confirmation_ne_fait_rien(faux_vidage, valeur):
    assert vider_corbeille(confirme=valeur) is False
    assert faux_vidage == []


def test_vider_corbeille_par_defaut_ne_fait_rien(faux_vidage):
    assert vider_corbeille() is False
    assert faux_vidage == []


def test_vider_corbeille_avec_confirmation(faux_vidage, tmp_path):
    journal = tmp_path / "journal.log"

    assert vider_corbeille(confirme=True, journal=journal) is True
    assert faux_vidage == [True]  # appelé une fois (le faux, pas le vrai)
    assert "CORBEILLE VIDÉE" in journal.read_text(encoding="utf-8")
