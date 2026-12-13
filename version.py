"""Numéro de version de PC Cleaner : le SEUL endroit où il est écrit.

- l'application l'affiche en bas de l'écran d'accueil (ui/ecrans.py) ;
- build.ps1 le lit ici et le transmet à Inno Setup pour nommer
  l'installateur (PCCleaner-Setup-<version>.exe).

Pour sortir une nouvelle version : changer ce numéro, puis lancer build.ps1.
Format « majeur.mineur.correctif » : 1.0.0 -> 1.0.1 (correction de bug),
1.1.0 (nouvelle fonction), 2.0.0 (gros changement).
"""

__version__ = "1.0.0"
