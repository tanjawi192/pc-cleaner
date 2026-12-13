# PC Cleaner

Nettoyeur de PC pour Windows, écrit en Python 3.14 avec une interface CustomTkinter.
Projet d'apprentissage en développement d'applications.

## Objectif

Repérer les fichiers inutiles (fichiers temporaires, caches…) et permettre à
l'utilisateur de les envoyer à la corbeille, **toujours après confirmation**.
Aucun fichier n'est supprimé définitivement : on utilise `send2trash`.

## Structure

```
pc-cleaner/
├── main.py           # Point d'entrée : lance la fenêtre
├── scanner/          # Logique de recherche des fichiers (sans interface)
├── ui/               # Interface graphique CustomTkinter
├── tests/            # Tests automatisés (pytest)
├── assets/           # Icône de l'application
├── outils/           # Scripts de développement (création de l'icône)
├── PCCleaner.spec    # Recette PyInstaller de l'exécutable
├── build.ps1         # Construit l'exécutable
├── requirements.txt      # Dépendances de l'application
└── requirements-dev.txt  # Outils de développement (PyInstaller, Pillow)
```

## Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Utilisation

```powershell
python main.py
```

## Tests

```powershell
pytest
```

## Exécutable Windows

```powershell
pip install -r requirements-dev.txt
.\build.ps1
```

Le résultat est le dossier `dist\PCCleaner\` (à copier en entier) :
`PCCleaner.exe` se lance sans Python et sans droits administrateur.
En .exe, le journal est écrit dans `%LOCALAPPDATA%\PCCleaner\logs\nettoyage.log`.
