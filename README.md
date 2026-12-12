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
└── requirements.txt  # Dépendances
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
