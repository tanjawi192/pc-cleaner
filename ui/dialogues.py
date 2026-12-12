"""Fenêtres secondaires : liste détaillée des fichiers et confirmations.

- FenetreDetails : la liste des fichiers d'une catégorie (lecture seule) ;
- demander_confirmation() : une fenêtre « modale » (qui bloque la fenêtre
  principale tant qu'on n'a pas répondu) avec deux boutons ; elle renvoie
  True seulement si l'utilisateur clique sur le bouton de confirmation.
  Fermer la fenêtre par la croix équivaut à « Annuler ».
"""

import customtkinter as ctk

from scanner.analyse import Analyse
from scanner.utils import formater_taille
from ui import style

# Au-delà, la liste serait lente à afficher et illisible.
MAX_LIGNES_DETAILS = 2000


def _preparer_fenetre(fenetre: ctk.CTkToplevel, parent, titre: str,
                      taille: str) -> None:
    """Réglages communs : titre, taille, au-dessus de la fenêtre principale."""
    fenetre.title(titre)
    fenetre.geometry(taille)
    fenetre.transient(parent)  # reste devant la fenêtre principale
    # Sous Windows, une CTkToplevel peut s'ouvrir derrière la fenêtre
    # principale : on la ramène devant juste après son affichage.
    fenetre.after(100, fenetre.lift)
    fenetre.after(100, fenetre.focus_force)


class FenetreDetails(ctk.CTkToplevel):
    """Affiche les fichiers d'une catégorie, du plus gros au plus petit."""

    def __init__(self, parent, analyse: Analyse):
        super().__init__(parent)
        _preparer_fenetre(self, parent, f"Détails : {analyse.nom}", "820x520")

        ctk.CTkLabel(
            self, text=analyse.nom, font=style.police_titre(20)
        ).pack(anchor="w", padx=20, pady=(16, 0))
        ctk.CTkLabel(
            self,
            text=f"{analyse.nb_fichiers} fichier(s) — {formater_taille(analyse.taille)}",
        ).pack(anchor="w", padx=20)

        texte = ctk.CTkTextbox(self, font=style.police_mono(), wrap="none")
        texte.pack(fill="both", expand=True, padx=20, pady=(8, 20))
        texte.insert("1.0", self._contenu(analyse))
        texte.configure(state="disabled")  # lecture seule

    @staticmethod
    def _contenu(analyse: Analyse) -> str:
        """Construit le texte : une ligne par fichier (taille, date, chemin)."""
        if not analyse.resultats:
            return "Rien n'a été trouvé dans cette catégorie."
        if analyse.est_corbeille:
            r = analyse.resultats[0]
            return (
                f"La corbeille contient {r.nb_fichiers} élément(s), "
                f"pour {formater_taille(r.taille)} (tous les disques).\n\n"
                "Pour voir son contenu, ouvrez-la depuis le Bureau ou "
                "l'Explorateur Windows.\n"
                "La vider est DÉFINITIF : vérifiez-la avant de la cocher."
            )

        tries = sorted(analyse.resultats, key=lambda r: r.taille, reverse=True)
        lignes = []
        for r in tries[:MAX_LIGNES_DETAILS]:
            date = r.date_modif.strftime("%d/%m/%Y") if r.date_modif else "—"
            lignes.append(f"{formater_taille(r.taille):>10}   {date:<10}   {r.chemin}")
        if len(tries) > MAX_LIGNES_DETAILS:
            lignes.append(
                f"\n… et {len(tries) - MAX_LIGNES_DETAILS} autres fichiers "
                "(les plus petits)."
            )
        return "\n".join(lignes)


class _Confirmation(ctk.CTkToplevel):
    """Fenêtre modale à deux boutons ; voir demander_confirmation()."""

    def __init__(self, parent, titre: str, message: str, texte_oui: str,
                 texte_non: str, danger: bool):
        super().__init__(parent)
        _preparer_fenetre(self, parent, titre, "540x300")
        self.resizable(False, False)
        self.reponse = False  # par défaut (croix, Échap) : annulé

        ctk.CTkLabel(
            self, text=titre, font=style.police_titre(20),
            text_color=style.ROUGE if danger else None,
        ).pack(anchor="w", padx=24, pady=(20, 8))
        ctk.CTkLabel(
            self, text=message, justify="left", anchor="w", wraplength=490,
        ).pack(fill="x", padx=24)

        boutons = ctk.CTkFrame(self, fg_color="transparent")
        boutons.pack(side="bottom", fill="x", padx=24, pady=20)
        # « Annuler » est à droite et a le focus : un appui sur Entrée
        # par réflexe n'enclenche donc pas l'action.
        annuler = ctk.CTkButton(boutons, text=texte_non, command=self.destroy,
                                fg_color=style.GRIS, hover_color=style.GRIS_FONCE)
        annuler.pack(side="right")
        ctk.CTkButton(
            boutons, text=texte_oui, command=self._confirmer,
            fg_color=style.ROUGE if danger else None,
            hover_color=style.ROUGE_FONCE if danger else None,
        ).pack(side="right", padx=(0, 10))

        self.bind("<Escape>", lambda _: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        # grab_set() rend la fenêtre modale ; il faut attendre qu'elle soit
        # visible, sinon Tk refuse.
        self.after(150, self._rendre_modale)
        self.after(150, annuler.focus_set)

    def _rendre_modale(self) -> None:
        if self.winfo_exists():
            self.grab_set()

    def _confirmer(self) -> None:
        self.reponse = True
        self.destroy()


def demander_confirmation(parent, titre: str, message: str, texte_oui: str,
                          texte_non: str = "Annuler", danger: bool = False) -> bool:
    """Ouvre une confirmation et attend la réponse.

    wait_window() fait tourner la boucle d'événements jusqu'à la fermeture
    de la fenêtre : l'interface reste vivante, mais cette fonction ne
    renvoie qu'une fois que l'utilisateur a répondu.

    Returns:
        True uniquement si l'utilisateur a cliqué sur `texte_oui`.
    """
    fenetre = _Confirmation(parent, titre, message, texte_oui, texte_non, danger)
    parent.wait_window(fenetre)
    return fenetre.reponse
