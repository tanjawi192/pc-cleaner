"""Couleurs et polices partagées par l'interface.

Une couleur peut être un tuple (clair, sombre) : CustomTkinter choisit
automatiquement la bonne selon le thème actif.
"""

import customtkinter as ctk

from scanner.securite import NiveauRisque

VERT = "#2e7d32"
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


def police_titre(taille: int = 28) -> ctk.CTkFont:
    return ctk.CTkFont(size=taille, weight="bold")


def police_mono() -> ctk.CTkFont:
    """Police à chasse fixe : les colonnes de la liste restent alignées."""
    return ctk.CTkFont(family="Consolas", size=12)
