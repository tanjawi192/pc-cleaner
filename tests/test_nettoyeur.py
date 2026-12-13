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

    Comme le vrai, il accepte un chemin seul ou une liste de chemins (un lot).
    - appels : tous les fichiers « envoyés à la corbeille », dans l'ordre ;
    - lots : la liste des chemins reçus à chaque appel (un élément par appel) ;
    - verrouilles : chemins qui lèvent une PermissionError, comme le ferait
      Windows pour un fichier ouvert par un autre programme. Par défaut, un
      lot qui en contient un échoue entièrement (« tout ou rien ») ;
    - partiel : si True, un lot qui échoue a déjà envoyé les fichiers placés
      avant le fautif, comme Windows peut le faire. Pour que leur disparition
      soit visible, ils sont DÉPLACÉS vers `fausse_corbeille` (dans tmp_path) :
      rien n'est jamais effacé.
    """

    def __init__(self, fausse_corbeille: Path):
        self.appels: list[Path] = []
        self.lots: list[list[Path]] = []
        self.verrouilles: set[Path] = set()
        self.partiel = False
        self.fausse_corbeille = fausse_corbeille

    def __call__(self, chemins):
        if isinstance(chemins, (str, Path)):
            chemins = [chemins]
        chemins = [Path(c) for c in chemins]
        self.lots.append(chemins)

        if not self.partiel and any(c in self.verrouilles for c in chemins):
            raise PermissionError(32, "Le fichier est utilisé par un autre processus")

        for chemin in chemins:
            if chemin in self.verrouilles:
                raise PermissionError(32, "Le fichier est utilisé par un autre processus")
            if self.partiel:
                self.fausse_corbeille.mkdir(exist_ok=True)
                chemin.rename(self.fausse_corbeille / chemin.name)
            self.appels.append(chemin)


@pytest.fixture(autouse=True)
def faux_send2trash(monkeypatch, tmp_path):
    """Appliquée à tous les tests : faux send2trash + journal dans tmp_path."""
    faux = FauxSend2trash(tmp_path / "fausse_corbeille")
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
    assert bilan.taille_envoyee == 300
    assert len(lignes) == 3  # une ligne affichée par fichier


# --- Nettoyage réel (avec le faux send2trash) -----------------------------------
def test_nettoyage_envoie_a_la_corbeille(tmp_path, faux_send2trash):
    a = _fichier(tmp_path, "a.tmp", 100)
    b = _fichier(tmp_path, "b.tmp", 250)

    bilan = nettoyer([_resultat(a), _resultat(b)], simulation=False)

    assert faux_send2trash.appels == [a, b]
    assert bilan.nb_envoyes == 2
    assert bilan.taille_envoyee == 350  # taille relue sur le disque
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
    assert bilan.taille_envoyee == 200  # le fichier bloqué n'est pas compté
    assert bilan.nb_verrouilles == 1
    assert bilan.ignores == [(bloque, Raison.VERROUILLE)]


# --- Envoi par lots -------------------------------------------------------------
def test_envoi_par_lots(tmp_path, faux_send2trash):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 10) for i in range(7)]

    bilan = nettoyer([_resultat(f) for f in fichiers], simulation=False, taille_lot=3)

    # 7 fichiers par lots de 3 : 3 appels seulement (3 + 3 + 1), pas 7.
    assert faux_send2trash.lots == [fichiers[0:3], fichiers[3:6], fichiers[6:7]]
    assert faux_send2trash.appels == fichiers
    assert bilan.nb_envoyes == 7
    assert bilan.taille_envoyee == 70


def test_taille_de_lot_par_defaut(tmp_path, faux_send2trash):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 1)
                for i in range(nettoyeur.TAILLE_LOT + 1)]

    nettoyer([_resultat(f) for f in fichiers], simulation=False)

    assert [len(lot) for lot in faux_send2trash.lots] == [nettoyeur.TAILLE_LOT, 1]


def test_fichiers_refuses_jamais_dans_un_lot(tmp_path, faux_send2trash):
    ok = _fichier(tmp_path, "ok.tmp")
    gros = _fichier(tmp_path, "gros.iso")
    interdit = WINDOWS / "explorer.exe"
    resultats = [_resultat(ok), _resultat(gros, NiveauRisque.SIGNALE_SEULEMENT),
                 _resultat(interdit)]

    nettoyer(resultats, simulation=False)

    # Les vérifications ont lieu AVANT de former le lot : seul « ok » y entre.
    assert faux_send2trash.lots == [[ok]]


def test_lot_en_echec_repli_fichier_par_fichier(tmp_path, faux_send2trash):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 100) for i in range(4)]
    bloque = fichiers[1]
    faux_send2trash.verrouilles.add(bloque)

    bilan = nettoyer([_resultat(f) for f in fichiers], simulation=False, taille_lot=10)

    # 1er appel : le lot entier, qui échoue ; puis un appel par fichier.
    assert faux_send2trash.lots[0] == fichiers
    assert faux_send2trash.lots[1:] == [[f] for f in fichiers]
    # Le fautif est identifié, les autres ne sont pas perdus.
    assert faux_send2trash.appels == [fichiers[0], fichiers[2], fichiers[3]]
    assert bilan.ignores == [(bloque, Raison.VERROUILLE)]
    assert bilan.nb_envoyes == 3
    assert bilan.taille_envoyee == 300


def test_repli_seulement_pour_le_lot_en_echec(tmp_path, faux_send2trash):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 10) for i in range(6)]
    faux_send2trash.verrouilles.add(fichiers[4])  # dans le 2e lot

    bilan = nettoyer([_resultat(f) for f in fichiers], simulation=False, taille_lot=3)

    # Lot 1 réussi d'un coup ; lot 2 échoue puis est repris un par un.
    assert faux_send2trash.lots == [
        fichiers[0:3], fichiers[3:6], [fichiers[3]], [fichiers[4]], [fichiers[5]],
    ]
    assert bilan.nb_envoyes == 5
    assert bilan.ignores == [(fichiers[4], Raison.VERROUILLE)]


def test_lot_en_echec_partiel(tmp_path, faux_send2trash):
    # Windows a envoyé f0 avant de buter sur f1 : f0 ne doit être ni renvoyé,
    # ni compté comme « introuvable ».
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 100) for i in range(3)]
    faux_send2trash.verrouilles.add(fichiers[1])
    faux_send2trash.partiel = True

    bilan = nettoyer([_resultat(f) for f in fichiers], simulation=False)

    assert faux_send2trash.lots == [fichiers, [fichiers[1]], [fichiers[2]]]
    assert bilan.envoyes == [fichiers[0], fichiers[2]]
    assert bilan.ignores == [(fichiers[1], Raison.VERROUILLE)]
    assert bilan.taille_envoyee == 200


# --- Progression ----------------------------------------------------------------
@pytest.mark.parametrize("simulation", [True, False])
def test_progression_appelee_jusqu_au_total(tmp_path, simulation):
    fichiers = [_fichier(tmp_path, f"f{i}.tmp", 1) for i in range(1200)]
    resultats = [_resultat(f) for f in fichiers]
    resultats.append(_resultat(tmp_path / "absent.tmp"))  # ignoré : compte aussi
    appels = []

    nettoyer(resultats, simulation=simulation, afficher=None,
             progression=lambda fait, total: appels.append((fait, total)))

    assert len(appels) >= 2  # appelée régulièrement, pas seulement à la fin
    assert all(total == 1201 for _, total in appels)
    faits = [fait for fait, _ in appels]
    assert faits == sorted(faits)  # ne recule jamais
    assert appels[-1] == (1201, 1201)  # se termine exactement au total


def test_progression_liste_vide():
    appels = []
    nettoyer([], simulation=False,
             progression=lambda fait, total: appels.append((fait, total)))
    assert appels == [(0, 0)]


def test_sans_progression_ne_plante_pas(tmp_path):
    f = _fichier(tmp_path, "a.tmp")
    assert nettoyer([_resultat(f)], simulation=False, progression=None).nb_envoyes == 1


# --- Journal --------------------------------------------------------------------
def test_journal_une_ligne_par_action(tmp_path):
    ok = _fichier(tmp_path, "ok.tmp")
    gros = _fichier(tmp_path, "gros.iso")
    journal = tmp_path / "journal.log"

    nettoyer([_resultat(ok), _resultat(gros, NiveauRisque.SIGNALE_SEULEMENT)],
             simulation=False, journal=journal)

    lignes = journal.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 2
    # Avec les lots, l'ordre n'est pas garanti : un fichier envoyé n'est
    # journalisé qu'après l'envoi de son lot, les refus le sont tout de suite.
    ligne_ok = next(l for l in lignes if str(ok) in l)
    ligne_gros = next(l for l in lignes if str(gros) in l)
    assert "envoyé à la corbeille" in ligne_ok
    assert "IGNORÉ" in ligne_gros
    datetime.strptime(ligne_ok.split(" | ")[0], "%Y-%m-%d %H:%M:%S")  # date valide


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


# --- Emplacement du journal -----------------------------------------------------
def test_journal_dans_le_projet_avec_python():
    dossier = nettoyeur.dossier_journal(exe=False)
    assert dossier == Path(nettoyeur.__file__).resolve().parent.parent / "logs"


def test_journal_dans_localappdata_en_exe(monkeypatch, tmp_path):
    # Faux %LOCALAPPDATA% : on ne touche pas au vrai. Rien n'est créé ici,
    # dossier_journal() ne fait que calculer le chemin.
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert nettoyeur.dossier_journal(exe=True) == tmp_path / "PCCleaner" / "logs"
