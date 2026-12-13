"""Fenêtre principale : enchaîne les écrans et lance les tâches en arrière-plan.

Déroulement :
    Accueil -> Analyse (thread) -> Résultats -> Confirmation(s)
            -> Nettoyage (thread) -> Bilan -> Accueil

Le travail lui-même (analyse, nettoyage) est fait par le paquet scanner ;
ce fichier ne fait que l'appeler et afficher où on en est.
"""

import ctypes
from tkinter import messagebox

import customtkinter as ctk

from scanner import corbeille
from scanner.analyse import CATEGORIES, Analyse, analyser_tout, preparer_nettoyage
from scanner.nettoyeur import nettoyer, vider_corbeille
from scanner.resultat import Resultat
from scanner.utils import formater_nombre, formater_taille, pluriel
from ui import style
from ui.dialogues import demander_confirmation
from ui.ecrans import EcranAccueil, EcranBilan, EcranProgression, EcranResultats
from ui.taches import TacheArrierePlan


# Taille de la fenêtre au démarrage (avant mise à l'échelle Windows).
LARGEUR, HAUTEUR = 960, 620


class Application(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("PC Cleaner")
        style.poser_icone(self)
        self.geometry(f"{LARGEUR}x{HAUTEUR}")
        self.minsize(820, 440)

        self.ecran: ctk.CTkFrame | None = None
        self.nettoyage_en_cours = False

        # Barre du haut, commune à tous les écrans : bouton de thème.
        barre = ctk.CTkFrame(self, fg_color="transparent")
        barre.pack(fill="x", padx=16, pady=(10, 0))
        self.bouton_theme = ctk.CTkButton(
            barre, width=140, command=self.basculer_theme,
            fg_color="transparent", border_width=1,
            text_color=("gray10", "gray90"),
        )
        self.bouton_theme.pack(side="right")
        self._maj_bouton_theme()

        self.zone = ctk.CTkFrame(self, fg_color="transparent")
        self.zone.pack(fill="both", expand=True)

        # Fermer la fenêtre pendant un nettoyage couperait l'envoi en plein
        # milieu : on l'empêche.
        self.protocol("WM_DELETE_WINDOW", self._fermer)
        self.afficher_accueil()

    # --- Navigation -------------------------------------------------------------
    def _changer_ecran(self, ecran: ctk.CTkFrame) -> None:
        """Détruit l'écran courant et affiche le nouveau."""
        if self.ecran is not None:
            self.ecran.destroy()
        self.ecran = ecran
        ecran.pack(in_=self.zone, fill="both", expand=True)

    def afficher_accueil(self) -> None:
        self._changer_ecran(EcranAccueil(self.zone, sur_analyser=self.lancer_analyse))

    # --- Thème ------------------------------------------------------------------
    def basculer_theme(self) -> None:
        sombre = ctk.get_appearance_mode() == "Dark"
        ctk.set_appearance_mode("light" if sombre else "dark")
        self._maj_bouton_theme()

    def _maj_bouton_theme(self) -> None:
        sombre = ctk.get_appearance_mode() == "Dark"
        self.bouton_theme.configure(text="Thème clair" if sombre else "Thème sombre")

    # --- 2. Analyse -------------------------------------------------------------
    def lancer_analyse(self) -> None:
        ecran = EcranProgression(self.zone, "Analyse en cours…")
        self._changer_ecran(ecran)
        nb_categories = len(CATEGORIES)

        def montrer(indice: int, nom: str, fait: int, total: int | None) -> None:
            # Appelée dans le thread PRINCIPAL par TacheArrierePlan.
            # Le total de fichiers d'une catégorie est inconnu pendant
            # l'analyse : la barre avance donc d'une case par catégorie.
            ecran.afficher(
                indice / nb_categories,
                f"{nom} ({indice + 1}/{nb_categories})",
                (f"{pluriel(fait, 'fichier')} "
                 f"{'examiné' if fait < 2 else 'examinés'}") if fait else "",
            )

        def fin(analyses: list[Analyse]) -> None:
            ecran.afficher(1, "Analyse terminée")
            self.afficher_resultats(analyses)

        # analyser_tout reçoit `signaler` comme callback de progression : il
        # tourne dans le thread de travail et ne fait que poster un message.
        TacheArrierePlan(
            self, travail=lambda signaler: analyser_tout(progression=signaler),
            sur_progression=montrer, sur_fin=fin, sur_erreur=self._erreur,
        ).lancer()

    # --- 3. Résultats -----------------------------------------------------------
    def afficher_resultats(self, analyses: list[Analyse]) -> None:
        self.analyses = analyses
        self._changer_ecran(EcranResultats(
            self.zone, analyses,
            sur_nettoyer=self.confirmer_nettoyage,
            sur_reanalyser=self.lancer_analyse,
        ))
        self._ajuster_hauteur()

    # --- 4. Confirmation(s) -----------------------------------------------------
    def confirmer_nettoyage(self, choisies: list[Analyse]) -> None:
        a_envoyer, vider = preparer_nettoyage(choisies)
        nb = len(a_envoyer)
        taille = formater_taille(sum(r.taille for r in a_envoyer))
        contenu_corbeille = next((a for a in choisies if a.est_corbeille), None)

        verbe = "va être envoyé" if nb < 2 else "vont être envoyés"
        message = (f"{pluriel(nb, 'fichier')}, {taille}, {verbe} à la corbeille.\n"
                   "Vous pourrez les récupérer depuis la corbeille.")
        if vider:
            message += ("\n\nLa corbeille est aussi cochée : son vidage vous sera "
                        "demandé séparément, juste après.")
        if not demander_confirmation(
            self, "Confirmer le nettoyage", message,
            texte_oui="Envoyer à la corbeille" if nb else "Continuer",
        ):
            return  # Annuler : rien n'est touché

        if vider:
            vider = demander_confirmation(
                self, "Vider la corbeille : DÉFINITIF",
                (f"ATTENTION : la corbeille contient "
                 f"{pluriel(contenu_corbeille.nb_fichiers, 'élément')} "
                 f"({formater_taille(contenu_corbeille.taille)}).\n\n"
                 "Les vider est DÉFINITIF et IRRÉVERSIBLE : ces fichiers ne "
                 "pourront plus jamais être récupérés.\n\n"
                 "« Ne pas vider » garde la corbeille telle quelle "
                 "(le reste du nettoyage continue)."),
                texte_oui="Vider définitivement", texte_non="Ne pas vider",
                danger=True,
            )

        if not a_envoyer and not vider:
            messagebox.showinfo("PC Cleaner", "Rien n'a été touché.", parent=self)
            return
        self.lancer_nettoyage(a_envoyer, vider)

    # --- 5. Nettoyage -----------------------------------------------------------
    def lancer_nettoyage(self, a_envoyer: list[Resultat], vider: bool) -> None:
        """Lance le VRAI nettoyage. N'est appelé qu'après confirmation(s)."""
        ecran = EcranProgression(self.zone, "Nettoyage en cours…")
        self._changer_ecran(ecran)
        self.nettoyage_en_cours = True

        def travail(signaler):
            # Thread de travail. La corbeille est vidée AVANT l'envoi des
            # fichiers : ceux-ci restent ainsi récupérables dans la corbeille.
            corbeille_videe = None
            if vider:
                signaler(0, None, "Vidage de la corbeille…")
                corbeille_videe = vider_corbeille(confirme=True)
            bilan = None
            if a_envoyer:
                bilan = nettoyer(
                    a_envoyer, simulation=False, afficher=None,
                    progression=lambda fait, total: signaler(
                        fait, total, "Envoi à la corbeille…"),
                )
            return bilan, corbeille_videe

        def montrer(fait: int, total: int | None, etape: str) -> None:
            if total:
                ecran.afficher(fait / total, etape,
                               f"{formater_nombre(fait)} / {pluriel(total, 'fichier')}")
            else:
                ecran.afficher(0, etape)

        def fin(resultat) -> None:
            self.nettoyage_en_cours = False
            bilan, corbeille_videe = resultat
            self._changer_ecran(EcranBilan(
                self.zone, bilan, corbeille_videe,
                sur_ouvrir_corbeille=corbeille.ouvrir,
                sur_accueil=self.afficher_accueil,
            ))
            # Le bilan a des onglets extensibles : on rend sa hauteur
            # d'origine à la fenêtre si l'écran Résultats l'avait réduite.
            self._ajuster_hauteur(minimum=HAUTEUR)

        def erreur(e: BaseException) -> None:
            self.nettoyage_en_cours = False
            self._erreur(e)

        TacheArrierePlan(self, travail, sur_progression=montrer,
                         sur_fin=fin, sur_erreur=erreur).lancer()

    # --- Divers -----------------------------------------------------------------
    def _ajuster_hauteur(self, minimum: int = 0) -> None:
        """Donne à la fenêtre la hauteur dont l'écran a besoin (au moins `minimum`).

        winfo_reqheight() est la hauteur « demandée » par le contenu, en vrais
        pixels. geometry() de CustomTkinter, lui, multiplie par le facteur de
        mise à l'échelle de Windows (ex. 125 %) : on divise donc d'abord.
        Si la fenêtre est agrandie (plein écran), on n'y touche pas.
        """
        if self.state() == "zoomed":
            return
        self.update_idletasks()  # calcule la taille des nouveaux widgets
        echelle = self._get_window_scaling()
        hauteur = max(round(self.winfo_reqheight() / echelle), minimum)
        # Fenêtre pas encore affichée : sa largeur vaut 1, on garde la largeur d'origine.
        largeur = round(self.winfo_width() / echelle) if self.winfo_ismapped() else LARGEUR
        self.geometry(f"{largeur}x{hauteur}")

    def _erreur(self, e: BaseException) -> None:
        messagebox.showerror("PC Cleaner", f"Une erreur est survenue :\n{e}", parent=self)
        self.afficher_accueil()

    def _fermer(self) -> None:
        if self.nettoyage_en_cours:
            messagebox.showwarning(
                "PC Cleaner", "Nettoyage en cours : attendez la fin avant de fermer.",
                parent=self)
            return
        self.destroy()


def lancer() -> None:
    """Point d'entrée de l'interface."""
    # Lancé avec python.exe, Windows regrouperait la fenêtre sous l'icône de
    # Python dans la barre des tâches. Un identifiant d'application à nous
    # lui fait afficher notre propre icône (inutile mais sans effet en .exe).
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PCCleaner")
    except (AttributeError, OSError):
        pass
    ctk.set_appearance_mode("system")  # suit le thème de Windows au départ
    ctk.set_default_color_theme("blue")
    Application().mainloop()
