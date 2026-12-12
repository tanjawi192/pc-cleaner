"""Tests du scanner, uniquement sur des dossiers temporaires (tmp_path)."""

import os
import time
from pathlib import Path

from scanner import gros_fichiers, navigateurs, telechargements
from scanner.securite import NiveauRisque
from scanner.utils import formater_taille, taille_dossier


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
                         (navigateurs, (tmp_path,))]:
        appels = []
        module.analyser(*args, progression=lambda f, t: appels.append((f, t)))
        assert appels == [(0, 0)]  # dossier vide : 0 fichier examiné
