# PC Cleaner

[![Licence : MIT](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)
![Python 3.14](https://img.shields.io/badge/python-3.14-blue.svg)
![Windows](https://img.shields.io/badge/plateforme-Windows-0078D6.svg)

**Un nettoyeur de PC pour Windows qui libère de la place sans jamais rien
effacer dans votre dos : tout passe par la corbeille, après votre accord.**

Écrit en Python avec une interface CustomTkinter, dans le cadre d'un projet
d'apprentissage en développement d'applications.

## Captures d'écran

![Écran d'accueil](docs/captures/accueil.png)

*L'écran d'accueil : un clic sur « Analyser mon PC » lance la recherche.*

![Résultats de l'analyse en thème sombre](docs/captures/resultats-sombre.png)

*Les résultats de l'analyse en thème sombre : espace récupérable et catégories à cocher.*

![Résultats de l'analyse en thème clair](docs/captures/resultats-clair.png)

*Les mêmes résultats en thème clair.*

![Fenêtre de confirmation](docs/captures/confirmation.png)

*La confirmation demandée avant tout nettoyage : rien ne part à la corbeille sans votre accord.*

## Fonctionnalités

- **Analyse en un clic** de six catégories, avec une barre de progression :

  | Catégorie                    | Ce qui est cherché                                     | Risque            |
  |------------------------------|--------------------------------------------------------|-------------------|
  | Fichiers temporaires         | `%TEMP%` et `C:\Windows\Temp`                          | sûr               |
  | Cache des navigateurs        | Chrome, Edge, Firefox (dossiers de cache uniquement)   | sûr               |
  | Téléchargements incomplets   | `.crdownload`, `.part`… abandonnés depuis plus de 24 h | sûr               |
  | Corbeille                    | Contenu actuel de la corbeille                         | à vérifier        |
  | Vieux téléchargements        | Fichiers du dossier Téléchargements de plus de 90 jours | à vérifier       |
  | Gros fichiers                | Fichiers de plus de 500 Mo                             | signalé seulement |

- **Espace récupérable** affiché en grand et mis à jour à chaque case cochée.
- **Détails par catégorie** : liste des fichiers trouvés, avec un lien
  « Ouvrir l'emplacement » qui les montre dans l'Explorateur.
- **Bilan** après le nettoyage, et un **journal** de chaque opération.
- **Version terminal** (`python scan.py`) pour analyser sans interface.
- **Exécutable et installateur Windows**, sans droits administrateur.

## Sécurité

Un nettoyeur touche à vos fichiers : la prudence passe avant tout.

- **Rien n'est supprimé sans confirmation.** L'analyse ne fait que lister ;
  le nettoyage ne démarre qu'après une confirmation explicite.
- **Tout va à la corbeille** (bibliothèque `send2trash`) : en cas d'erreur, il
  suffit de restaurer le fichier. Aucune suppression définitive n'est utilisée.
- **Seule exception : vider la corbeille**, qui est forcément définitif. Cela
  demande une **seconde confirmation**, séparée, qui le dit clairement.
- **Trois niveaux de risque** : seules les catégories *sûres* sont pré-cochées ;
  les catégories *à vérifier* ne le sont jamais ; les *gros fichiers* sont
  seulement signalés et ne peuvent pas être supprimés par l'application.
- **Dossiers protégés**, vérifiés avant chaque proposition :
  - `C:\Windows` (sauf `C:\Windows\Temp`) et tout dossier `System32` ;
  - `C:\Program Files`, `C:\Program Files (x86)`, `C:\ProgramData` ;
  - `AppData` (sauf `%TEMP%` et les dossiers de cache précis des navigateurs) ;
  - une racine de disque (`C:\`) ou le dossier utilisateur entier.

  Les chemins sont vérifiés **après résolution** (`Path.resolve()`), pour qu'un
  lien symbolique ou un `..` ne permette pas de contourner ces règles.

## Installation

### Avec l'installateur

Lancez `PCCleaner-Setup-<version>.exe` (voir [Construire depuis le code](#construire-depuis-le-code)).
L'application s'installe dans `%LOCALAPPDATA%\Programs\PC Cleaner`, sans droits
administrateur, avec un raccourci dans le menu Démarrer (et sur le Bureau si
vous cochez la case). Elle se désinstalle depuis Paramètres > Applications.

### Depuis le code

Prérequis : Windows et [Python 3.14](https://www.python.org/downloads/).

```powershell
git clone <adresse-du-dépôt>
cd pc-cleaner
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Construire depuis le code

Prérequis supplémentaire : [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
pip install -r requirements-dev.txt
.\build.ps1
```

`build.ps1` fait tout d'un coup :

1. lance les tests (`pytest`) et s'arrête si l'un échoue ;
2. construit l'exécutable avec PyInstaller : le dossier `dist\PCCleaner\`
   (`PCCleaner.exe` se lance sans Python et sans droits administrateur) ;
3. compile l'installateur avec Inno Setup (`ISCC.exe` est trouvé
   automatiquement) : `dist\PCCleaner-Setup-<version>.exe`.

En .exe, le journal est écrit dans `%LOCALAPPDATA%\PCCleaner\logs\nettoyage.log`
(la désinstallation le retire aussi).

La version est écrite à un seul endroit : `version.py`. Elle est affichée en
bas de l'écran d'accueil et donne son nom à l'installateur.

## Tests

```powershell
pytest
```

Les tests travaillent uniquement dans des dossiers temporaires, jamais sur de
vrais fichiers système.

## Structure

```
pc-cleaner/
├── main.py           # Point d'entrée : lance la fenêtre
├── scan.py           # Version terminal de l'analyse
├── version.py        # Numéro de version (seul endroit où il est écrit)
├── scanner/          # Logique de recherche et de nettoyage (sans interface)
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

## Licence

Distribué sous licence MIT : vous pouvez utiliser, modifier et redistribuer ce
code librement, à condition de conserver la mention de copyright. Voir le
fichier [LICENSE](LICENSE).

© 2026 Ziyad Salimi
