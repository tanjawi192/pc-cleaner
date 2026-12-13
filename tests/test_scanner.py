"""Tests du scanner, uniquement sur des dossiers temporaires (tmp_path)."""

import os
import time
from pathlib import Path

from scanner import gros_fichiers, incomplets, navigateurs, telechargements, temp, utils
from scanner.securite import NiveauRisque
from scanner.utils import (commande_emplacement, formater_nombre, formater_taille,
                           ouvrir_emplacement, pluriel, taille_dossier)

UNE_HEURE = 3600


def _creer(chemin: Path, taille: int) -> Path:
    """Crée un fichier de `taille` octets (et ses dossiers parents)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(b"x" * taille)
    return chemin


def test_formater_taille():
    assert formater_taille(0) == "0 o"
    assert formater_taille(1023) == "1023 o"
    assert formater_taille(1536) == "1,5 ko"
    assert formater_taille(5 * 1024**3) == "5,0 Go"


def _vieillir(chemin: Path, heures: float) -> None:
    """Change la date de modification du fichier : il y a `heures` heures."""
    instant = time.time() - heures * UNE_HEURE
    os.utime(chemin, (instant, instant))


def test_formater_nombre_separe_les_milliers():
    assert formater_nombre(0) == "0"
    assert formater_nombre(999) == "999"
    assert formater_nombre(11330) == "11 330"
    assert formater_nombre(1234567) == "1 234 567"


def test_pluriel():
    assert pluriel(0, "fichier") == "0 fichier"  # 0 au singulier en français
    assert pluriel(1, "fichier") == "1 fichier"
    assert pluriel(2, "fichier") == "2 fichiers"
    assert pluriel(11330, "fichier") == "11 330 fichiers"
    assert pluriel(3, "travail", "travaux") == "3 travaux"


def test_taille_dossier_recursive(tmp_path):
    _creer(tmp_path / "a.txt", 100)
    _creer(tmp_path / "sous" / "b.txt", 50)
    assert taille_dossier(tmp_path) == 150


def test_taille_dossier_inexistant(tmp_path):
    assert taille_dossier(tmp_path / "absent") == 0


def test_gros_fichiers_exclut_appdata_et_venv(tmp_path):
    _creer(tmp_path / "gros.bin", 2000)
    _creer(tmp_path / "petit.bin", 10)
    _creer(tmp_path / "AppData" / "gros.bin", 2000)
    _creer(tmp_path / ".venv" / "gros.bin", 2000)
    resultats = gros_fichiers.analyser(tmp_path, seuil=1000)
    assert [r.chemin.name for r in resultats] == ["gros.bin"]
    assert resultats[0].risque is NiveauRisque.SIGNALE_SEULEMENT
    assert resultats[0].chemin.parent == tmp_path


def test_telechargements_anciens(tmp_path):
    ancien = _creer(tmp_path / "ancien.zip", 10)
    _creer(tmp_path / "recent.zip", 10)
    il_y_a_100_jours = time.time() - 100 * 24 * 3600
    os.utime(ancien, (il_y_a_100_jours, il_y_a_100_jours))
    resultats = telechargements.analyser(tmp_path, jours=90)
    assert [r.chemin.name for r in resultats] == ["ancien.zip"]
    assert resultats[0].risque is NiveauRisque.A_VERIFIER


def test_telechargements_exclut_les_incomplets(tmp_path):
    # Un vieux .crdownload est dans « Téléchargements incomplets » : il ne
    # doit pas être compté une deuxième fois dans « Vieux téléchargements ».
    _vieillir(_creer(tmp_path / "vieux.crdownload", 10), 100 * 24)
    _vieillir(_creer(tmp_path / "vieux.zip", 10), 100 * 24)
    resultats = telechargements.analyser(tmp_path, jours=90)
    assert [r.chemin.name for r in resultats] == ["vieux.zip"]


# --- Téléchargements incomplets -------------------------------------------------
def test_incomplets_extensions_et_anciennete(tmp_path):
    for nom in ["chrome.crdownload", "firefox.part", "autre.PARTIAL", "film.mp4"]:
        _vieillir(_creer(tmp_path / nom, 10), 48)
    # Téléchargement en cours (modifié à l'instant) : jamais proposé.
    _creer(tmp_path / "en_cours.crdownload", 10)

    resultats = incomplets.analyser(tmp_path)

    noms = sorted(r.chemin.name for r in resultats)
    assert noms == ["autre.PARTIAL", "chrome.crdownload", "firefox.part"]
    assert all(r.risque is NiveauRisque.SUR for r in resultats)
    assert incomplets.RISQUE is NiveauRisque.SUR


def test_incomplets_limite_de_24_heures(tmp_path):
    _vieillir(_creer(tmp_path / "23h.part", 10), 23)
    _vieillir(_creer(tmp_path / "25h.part", 10), 25)
    resultats = incomplets.analyser(tmp_path)
    assert [r.chemin.name for r in resultats] == ["25h.part"]


# --- Ouvrir l'emplacement -------------------------------------------------------
def test_commande_emplacement_selectionne_le_fichier():
    chemin = Path(r"C:\Users\moi\Mes téléchargements\a b.zip")
    assert commande_emplacement(chemin) == (
        r'explorer.exe /select,"C:\Users\moi\Mes téléchargements\a b.zip"')


def test_ouvrir_emplacement_lance_seulement_l_explorateur(monkeypatch, tmp_path):
    # On remplace Popen : aucun Explorateur n'est vraiment ouvert pendant le test.
    lances = []
    monkeypatch.setattr(utils.subprocess, "Popen", lambda cmd: lances.append(cmd))
    fichier = _creer(tmp_path / "x.txt", 1)
    ouvrir_emplacement(fichier)
    assert lances == [f'explorer.exe /select,"{fichier}"']
    assert fichier.exists()  # rien n'est modifié


def test_navigateurs_seulement_les_caches(tmp_path):
    profil = tmp_path / "Google" / "Chrome" / "User Data" / "Default"
    _creer(profil / "Cache" / "data_1", 100)
    _creer(profil / "Login Data", 100)  # mots de passe : ne doit pas apparaître
    ff = tmp_path / "Mozilla" / "Firefox" / "Profiles" / "abc.default"
    _creer(ff / "cache2" / "entries" / "x", 30)
    resultats = navigateurs.analyser(tmp_path)
    noms = sorted(r.chemin.name for r in resultats)
    assert noms == ["data_1", "x"]
    assert all(r.risque is NiveauRisque.SUR for r in resultats)


# --- Progression de l'analyse ---------------------------------------------------
def test_analyse_progression_jusqu_au_total(tmp_path):
    # 1100 fichiers examinés (dont 1 seul gros) : la progression compte les
    # fichiers EXAMINÉS, pas seulement ceux retenus.
    for i in range(1099):
        _creer(tmp_path / f"d{i % 7}" / f"petit{i}.bin", 1)
    _creer(tmp_path / "gros.bin", 2000)
    appels = []

    resultats = gros_fichiers.analyser(
        tmp_path, seuil=1000, progression=lambda fait, total: appels.append((fait, total))
    )

    assert len(resultats) == 1
    # Pendant le parcours, le total est inconnu (None)...
    assert all(total is None for _, total in appels[:-1])
    assert len(appels) >= 2  # appelée régulièrement
    # ... et le dernier appel donne le total réel.
    assert appels[-1] == (1100, 1100)


def test_analyse_progression_sur_tous_les_modules(tmp_path):
    # Chaque module accepte le même paramètre progression et termine par un appel.
    for module, args in [(gros_fichiers, (tmp_path,)), (telechargements, (tmp_path,)),
                         (navigateurs, (tmp_path,)), (incomplets, (tmp_path,))]:
        appels = []
        module.analyser(*args, progression=lambda f, t: appels.append((f, t)))
        assert appels == [(0, 0)]  # dossier vide : 0 fichier examiné


# --- Droits : dossier inaccessible ----------------------------------------------
def test_temp_ignore_un_dossier_inaccessible(tmp_path, monkeypatch):
    # Sans droits administrateur, C:\\Windows\\Temp refuse l'accès. On simule
    # ce refus sur un dossier de tmp_path : os.scandir (utilisé par
    # Path.walk) lève PermissionError pour lui.
    _creer(tmp_path / "temp_utilisateur" / "a.tmp", 10)
    interdit = tmp_path / "windows_temp"
    _creer(interdit / "b.tmp", 10)

    vrai_scandir = os.scandir

    def faux_scandir(chemin="."):
        if Path(chemin) == interdit:
            raise PermissionError(5, "Accès refusé", str(chemin))
        return vrai_scandir(chemin)

    monkeypatch.setattr(os, "scandir", faux_scandir)
    resultats = temp.analyser(dossiers=[tmp_path / "temp_utilisateur", interdit])
    assert [r.chemin.name for r in resultats] == ["a.tmp"]  # pas de plantage


def test_temp_ignore_un_dossier_absent(tmp_path):
    assert temp.analyser(dossiers=[tmp_path / "absent"]) == []
