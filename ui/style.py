"""Couleurs et polices partagées par l'interface.

Une couleur peut être un tuple (clair, sombre) : CustomTkinter choisit
automatiquement la bonne selon le thème actif.

Contient aussi l'icône de l'application, partagée par toutes les fenêtres.
"""

import sys
import tkinter
from pathlib import Path

import customtkinter as ctk

from scanner import (corbeille, gros_fichiers, incomplets, navigateurs,
                     telechargements, temp)
from scanner.securite import NiveauRisque

VERT = "#2e7d32"
# Grand chiffre de l'écran Résultats : vert plus clair en thème sombre
VERT_TITRE = ("#2e7d32", "#66bb6a")
ORANGE = "#e67e00"
GRIS = "#757575"
GRIS_FONCE = "#5a5a5a"
ROUGE = "#c62828"
ROUGE_FONCE = "#8e1c1c"
# Texte secondaire, lisible dans les deux thèmes
TEXTE_DISCRET = ("#555555", "#aaaaaa")

# Badge de chaque niveau de risque : (texte, couleur de fond)
BADGES = {
    NiveauRisque.SUR: ("Sûr", VERT),
    NiveauRisque.A_VERIFIER: ("À vérifier", ORANGE),
    NiveauRisque.SIGNALE_SEULEMENT: ("Signalé seulement", GRIS),
}

# Icône de chaque catégorie. Ce sont des symboles « simples » (Unicode de
# base) : les émojis récents (🌐, 📁…) s'affichent mal avec Tk 8.6 sous
# Windows, alors que ceux-ci viennent de la police Segoe UI Symbol.
ICONES = {
    temp.CATEGORIE: "⏳",
    navigateurs.CATEGORIE: "⚡",
    corbeille.CATEGORIE: "♻",
    incomplets.CATEGORIE: "⏸",
    telechargements.CATEGORIE: "⬇",
    gros_fichiers.CATEGORIE: "⚖",
}
ICONE_PAR_DEFAUT = "•"


def icone(categorie: str) -> str:
    return ICONES.get(categorie, ICONE_PAR_DEFAUT)


# --- Icône ----------------------------------------------------------------------
def ressource(chemin_relatif: str) -> Path:
    """Chemin d'un fichier fourni avec l'application (icône...).

    Avec Python, c'est relatif à la racine du projet. Dans le .exe, PyInstaller
    range ces fichiers dans un dossier qu'il indique dans sys._MEIPASS
    (le sous-dossier _internal à côté de PCCleaner.exe).
    """
    racine = getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parent.parent
    return Path(racine) / chemin_relatif


CHEMIN_ICONE = ressource("assets/icone.ico")


def poser_icone(fenetre) -> None:
    """Met l'icône de PC Cleaner sur une fenêtre (principale ou secondaire).

    Sans cet appel, CustomTkinter pose sa propre icône. Si le fichier
    manque, on garde l'icône par défaut plutôt que de planter.
    """
    try:
        fenetre.iconbitmap(str(CHEMIN_ICONE))
    except tkinter.TclError:
        pass


def police_titre(taille: int = 28) -> ctk.CTkFont:
    return ctk.CTkFont(size=taille, weight="bold")


def police_mono() -> ctk.CTkFont:
    """Police à chasse fixe : les colonnes de la liste restent alignées."""
    return ctk.CTkFont(family="Consolas", size=12)
