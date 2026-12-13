# -*- mode: python ; coding: utf-8 -*-
"""Recette PyInstaller : construit dist/PCCleaner/PCCleaner.exe.

Ne pas lancer directement : utiliser build.ps1, qui appelle
    python -m PyInstaller PCCleaner.spec --noconfirm --clean

Un .spec est un fichier Python que PyInstaller exécute. Il décrit 4 étapes :
- Analysis : part de main.py et suit les « import » pour trouver tous les
  modules nécessaires (et les fichiers de données qu'on lui ajoute) ;
- PYZ : archive compressée des modules Python purs ;
- EXE : le petit programme PCCleaner.exe qui démarre Python et l'app ;
- COLLECT : rassemble l'exe, les DLL et les données dans dist/PCCleaner/
  (c'est le mode « dossier », --onedir).
"""

import os

from PyInstaller.utils.hooks import collect_data_files

# SPECPATH (fourni par PyInstaller) : dossier qui contient ce fichier .spec.
ICONE = os.path.join(SPECPATH, "assets", "icone.ico")

# Fichiers de données (non Python) à copier, sous la forme
# (fichier source, dossier de destination dans l'application) :
# - les thèmes (.json), polices et icônes de CustomTkinter : PyInstaller ne
#   suit que les « import », il ne voit pas ces fichiers, et sans eux l'app
#   plante au démarrage (« theme file not found ») ;
# - notre icône, pour la fenêtre (voir ui/style.py, ressource()).
datas = collect_data_files("customtkinter")
datas.append((ICONE, "assets"))

a = Analysis(
    [os.path.join(SPECPATH, "main.py")],
    pathex=[SPECPATH],
    datas=datas,
    # Outils de développement : jamais utilisés par l'app, inutile de les
    # embarquer même si un import indirect les faisait apparaître.
    excludes=["pytest", "PyInstaller", "PIL"],
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,   # mode dossier : les DLL restent à côté de l'exe
    name="PCCleaner",
    icon=ICONE,
    console=False,           # mode fenêtré : pas de console noire
    # UPX compresse l'exe. Désactivé : les exe compressés ressemblent aux
    # programmes malveillants « emballés » et déclenchent des antivirus.
    upx=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="PCCleaner",        # dossier dist/PCCleaner/
)
