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
├── version.py        # Numéro de version (seul endroit où il est écrit)
├── scanner/          # Logique de recherche des fichiers (sans interface)
├── ui/               # Interface graphique CustomTkinter
├── tests/            # Tests automatisés (pytest)
├── assets/           # Icône de l'application
├── outils/           # Scripts de développement (création de l'icône)
├── PCCleaner.spec    # Recette PyInstaller de l'exécutable
├── installer/        # Recette Inno Setup de l'installateur (PCCleaner.iss)
├── build.ps1         # Tests + exécutable + installateur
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

## Exécutable et installateur Windows

Prérequis : les outils de développement et [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
pip install -r requirements-dev.txt
.\build.ps1
```

`build.ps1` fait tout d'un coup :

1. lance les tests (`pytest`) et s'arrête si l'un échoue ;
2. construit l'exécutable avec PyInstaller : le dossier `dist\PCCleaner\`
   (`PCCleaner.exe` se lance sans Python et sans droits administrateur) ;
3. compile l'installateur avec Inno Setup (`ISCC.exe` est trouvé
   automatiquement) : `dist\PCCleaner-Setup-1.0.0.exe`.

L'installateur (en français, sans droits administrateur) installe l'app dans
`%LOCALAPPDATA%\Programs\PC Cleaner`, ajoute un raccourci au menu Démarrer
(et au Bureau si on coche la case), et un désinstalleur visible dans
Paramètres > Applications. La désinstallation retire aussi les journaux.

En .exe, le journal est écrit dans `%LOCALAPPDATA%\PCCleaner\logs\nettoyage.log`.

### Changer de version

La version est écrite à un seul endroit : `version.py`. Elle est affichée en
bas de l'écran d'accueil et donne son nom à l'installateur.
