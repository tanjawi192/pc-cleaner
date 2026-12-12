"""Tests des règles de sécurité (scanner/securite.py).

Aucun fichier système n'est créé ni modifié : est_sur() se contente de
calculer où mène un chemin. Les seuls fichiers créés le sont dans tmp_path.
"""

import os
import tempfile
from pathlib import Path

import pytest

from scanner.securite import NiveauRisque, est_sur

WINDOWS = Path(os.environ.get("SystemRoot", r"C:\Windows"))
LOCAL_APPDATA = Path(os.environ["LOCALAPPDATA"])


def _creer_lien(lien: Path, cible: Path) -> None:
    """Crée un lien vers un dossier : lien symbolique, sinon jonction.

    Sous Windows, un lien symbolique demande le mode développeur ou les droits
    administrateur. À défaut, on crée une « jonction », qui joue le même rôle
    et que resolve() suit aussi.
    """
    try:
        os.symlink(cible, lien, target_is_directory=True)
    except OSError:
        import _winapi  # module interne de Python, disponible sous Windows

        _winapi.CreateJunction(str(cible), str(lien))


# --- Refus ----------------------------------------------------------------------
def test_refuse_system32():
    assert not est_sur(WINDOWS / "System32")
    assert not est_sur(WINDOWS / "System32" / "kernel32.dll")


def test_refuse_program_files():
    assert not est_sur(Path(r"C:\Program Files"))
    assert not est_sur(Path(r"C:\Program Files\x.exe"))
    assert not est_sur(Path(r"C:\Program Files (x86)\x.exe"))


def test_refuse_racine_du_disque():
    assert not est_sur(Path("C:\\"))


def test_refuse_dossier_utilisateur_entier():
    assert not est_sur(Path.home())


def test_refuse_reste_de_appdata():
    # Hors caches précis et %TEMP%, AppData est interdit.
    assert not est_sur(LOCAL_APPDATA / "Google" / "Chrome" / "User Data" / "Default")
    assert not est_sur(Path(os.environ["APPDATA"]) / "Mozilla" / "Firefox")


def test_refuse_remontee_avec_points():
    # Part de C:\Windows\Temp (autorisé) mais remonte vers C:\Windows\System32.
    assert not est_sur(WINDOWS / "Temp" / ".." / "System32")
    # Part de %TEMP% et remonte jusqu'à C:\Windows.
    remontee = Path(tempfile.gettempdir()).joinpath(*[".."] * 10, "Windows")
    assert not est_sur(remontee)


def test_refuse_lien_vers_dossier_interdit(tmp_path):
    # tmp_path est dans %TEMP%, donc autorisé... mais le lien pointe ailleurs.
    lien = tmp_path / "piege"
    _creer_lien(lien, WINDOWS / "System32")
    assert est_sur(tmp_path)  # le dossier lui-même est bien autorisé
    assert not est_sur(lien)
    assert not est_sur(lien / "kernel32.dll")


# --- Acceptation ----------------------------------------------------------------
def test_accepte_temp():
    temp = Path(tempfile.gettempdir())
    assert est_sur(temp)
    assert est_sur(temp / "fichier.tmp")
    assert est_sur(WINDOWS / "Temp" / "x.tmp")


@pytest.mark.parametrize(
    "relatif",
    [
        r"Google\Chrome\User Data\Default\Cache\Cache_Data\data_1",
        r"Microsoft\Edge\User Data\Profile 1\Code Cache\js\abc",
        r"Mozilla\Firefox\Profiles\abc.default\cache2\entries\x",
    ],
)
def test_accepte_cache_navigateur(relatif):
    assert est_sur(LOCAL_APPDATA / relatif)


# --- Niveaux de risque ----------------------------------------------------------
def test_niveaux_de_risque():
    assert NiveauRisque.SUR.coche_par_defaut
    assert not NiveauRisque.A_VERIFIER.coche_par_defaut
    assert not NiveauRisque.SIGNALE_SEULEMENT.coche_par_defaut
    assert not NiveauRisque.SIGNALE_SEULEMENT.supprimable
