"""Les écrans de l'application, un par étape.

Chaque écran est un CTkFrame placé dans la fenêtre principale. Il ne fait
aucun traitement lui-même : il affiche des données et appelle les fonctions
que l'application lui a données (par ex. `sur_analyser`) quand on clique.

- EcranAccueil : présentation et bouton « Analyser mon PC » ;
- EcranProgression : barre de progression (analyse ou nettoyage) ;
- EcranResultats : les catégories trouvées, avec cases à cocher ;
- EcranBilan : ce qui a été fait après le nettoyage.
"""

from collections.abc import Callable

import customtkinter as ctk

from scanner import nettoyeur
from scanner.analyse import Analyse
from scanner.nettoyeur import Bilan
from scanner.utils import formater_nombre, formater_taille, pluriel
from ui import style
from ui.dialogues import FenetreDetails
from version import __version__

# Nombre maximal de lignes listées dans le bilan (le journal a tout).
MAX_LIGNES_BILAN = 1000


# --- 1. Accueil -----------------------------------------------------------------
class EcranAccueil(ctk.CTkFrame):
    def __init__(self, parent, sur_analyser: Callable[[], None]):
        super().__init__(parent, fg_color="transparent")
        centre = ctk.CTkFrame(self, fg_color="transparent")
        centre.place(relx=0.5, rely=0.45, anchor="center")

        ctk.CTkLabel(centre, text="PC Cleaner", font=style.police_titre(40)).pack()
        ctk.CTkLabel(
            centre,
            text=(
                "Trouve les fichiers inutiles (temporaires, caches, vieux "
                "téléchargements…)\net les envoie à la corbeille, après votre "
                "accord. Rien n'est supprimé sans vous."
            ),
            text_color=style.TEXTE_DISCRET, justify="center",
        ).pack(pady=(10, 30))
        ctk.CTkButton(
            centre, text="Analyser mon PC", command=sur_analyser,
            width=260, height=56, font=style.police_titre(18),
        ).pack()

        # Numéro de version, discret, collé en bas au centre de l'écran.
        ctk.CTkLabel(
            self, text=f"Version {__version__}",
            text_color=style.TEXTE_DISCRET, font=ctk.CTkFont(size=11),
        ).place(relx=0.5, rely=1.0, y=-8, anchor="s")


# --- 2. Progression (analyse et nettoyage) --------------------------------------
class EcranProgression(ctk.CTkFrame):
    """Un titre, une barre de progression et deux lignes de texte."""

    def __init__(self, parent, titre: str):
        super().__init__(parent, fg_color="transparent")
        centre = ctk.CTkFrame(self, fg_color="transparent")
        centre.place(relx=0.5, rely=0.45, anchor="center")

        ctk.CTkLabel(centre, text=titre, font=style.police_titre(24)).pack()
        self.etape = ctk.CTkLabel(centre, text="Préparation…", font=style.police_titre(15))
        self.etape.pack(pady=(20, 6))
        self.barre = ctk.CTkProgressBar(centre, width=480)
        self.barre.set(0)
        self.barre.pack()
        self.detail = ctk.CTkLabel(centre, text="", text_color=style.TEXTE_DISCRET)
        self.detail.pack(pady=(6, 0))

    def afficher(self, fraction: float, etape: str, detail: str = "") -> None:
        """Met à jour la barre (0 à 1) et les textes. Thread principal seulement !"""
        self.barre.set(max(0.0, min(1.0, fraction)))
        self.etape.configure(text=etape)
        self.detail.configure(text=detail)


# --- 3. Résultats ---------------------------------------------------------------
class EcranResultats(ctk.CTkFrame):
    """Une ligne par catégorie ; l'espace récupérable se met à jour en direct.

    La liste n'est pas défilante : il n'y a que quelques catégories, et la
    fenêtre ajuste sa hauteur à l'écran (voir Application._ajuster_hauteur).
    """

    def __init__(self, parent, analyses: list[Analyse],
                 sur_nettoyer: Callable[[list[Analyse]], None],
                 sur_reanalyser: Callable[[], None]):
        super().__init__(parent, fg_color="transparent")
        self.analyses = analyses
        self._sur_nettoyer = sur_nettoyer
        # Une variable par catégorie cochable : True = cochée.
        self.coches: dict[str, ctk.BooleanVar] = {}

        # En-tête : titre, puis le grand chiffre de l'espace récupérable
        ctk.CTkLabel(self, text="Résultats de l'analyse",
                     font=style.police_titre(22)).pack(anchor="w", padx=24, pady=(4, 0))
        self.total = ctk.CTkLabel(self, text="", font=style.police_titre(40),
                                  text_color=style.VERT_TITRE)
        self.total.pack(anchor="w", padx=24)
        self.detail_total = ctk.CTkLabel(self, text="", text_color=style.TEXTE_DISCRET)
        self.detail_total.pack(anchor="w", padx=24, pady=(0, 8))

        liste = ctk.CTkFrame(self)
        liste.pack(fill="x", padx=24)
        liste.grid_columnconfigure(2, weight=1)
        for ligne, analyse in enumerate(analyses):
            self._ajouter_ligne(liste, ligne, analyse)

        # Pied : boutons
        pied = ctk.CTkFrame(self, fg_color="transparent")
        pied.pack(fill="x", padx=24, pady=14)
        self.bouton_nettoyer = ctk.CTkButton(
            pied, text="Nettoyer la sélection…", command=self._nettoyer,
            height=40, font=style.police_titre(15),
        )
        self.bouton_nettoyer.pack(side="right")
        ctk.CTkButton(
            pied, text="Nouvelle analyse", command=sur_reanalyser, height=40,
            fg_color=style.GRIS, hover_color=style.GRIS_FONCE,
        ).pack(side="right", padx=10)
        ctk.CTkLabel(
            pied, text="Les fichiers partent à la corbeille : vous pourrez les récupérer.",
            text_color=style.TEXTE_DISCRET,
        ).pack(side="left")

        self._maj_total()

    def _ajouter_ligne(self, liste, ligne: int, analyse: Analyse) -> None:
        """Case | icône | nom (+ explication) | nb fichiers | taille | badge | Détails."""
        pad = {"pady": 8, "padx": 6}

        # Colonne 0 : case à cocher, sauf pour « signalé seulement »
        if analyse.risque.supprimable:
            var = ctk.BooleanVar(value=analyse.cochee_par_defaut)
            case = ctk.CTkCheckBox(liste, text="", width=24, variable=var,
                                   command=self._maj_total)
            if not analyse.cochable:  # catégorie vide : rien à cocher
                var.set(False)
                case.configure(state="disabled")
            else:
                self.coches[analyse.nom] = var
            case.grid(row=ligne, column=0, **pad)

        # Colonne 1 : icône de la catégorie
        ctk.CTkLabel(liste, text=style.icone(analyse.nom), width=30,
                     font=ctk.CTkFont(size=22)).grid(row=ligne, column=1, pady=8)

        # Colonne 2 : nom, avec une explication en dessous si besoin
        bloc = ctk.CTkFrame(liste, fg_color="transparent")
        bloc.grid(row=ligne, column=2, sticky="w", **pad)
        ctk.CTkLabel(bloc, text=analyse.nom, font=style.police_titre(15),
                     anchor="w").pack(anchor="w")
        explication = self._explication(analyse)
        if explication:
            ctk.CTkLabel(bloc, text=explication, text_color=style.TEXTE_DISCRET,
                         anchor="w", font=ctk.CTkFont(size=12)).pack(anchor="w")

        nb = pluriel(analyse.nb_fichiers,
                     "élément" if analyse.est_corbeille else "fichier")
        ctk.CTkLabel(liste, text=nb, width=130, anchor="e").grid(
            row=ligne, column=3, **pad)
        ctk.CTkLabel(liste, text=formater_taille(analyse.taille), width=90,
                     anchor="e", font=style.police_titre(14)).grid(
            row=ligne, column=4, **pad)

        texte, couleur = style.BADGES[analyse.risque]
        ctk.CTkLabel(liste, text=texte, fg_color=couleur, text_color="white",
                     corner_radius=8, width=130).grid(row=ligne, column=5, **pad)

        ctk.CTkButton(
            liste, text="Détails", width=80,
            command=lambda a=analyse: FenetreDetails(self, a),
            state="normal" if analyse.resultats else "disabled",
        ).grid(row=ligne, column=6, **pad)

    @staticmethod
    def _explication(analyse: Analyse) -> str:
        if not analyse.resultats:
            return "Rien trouvé."
        if not analyse.risque.supprimable:
            return "À vérifier vous-même : PC Cleaner ne les supprime jamais."
        if analyse.est_corbeille:
            return "Vider la corbeille est définitif (confirmation séparée)."
        if not analyse.risque.coche_par_defaut:
            return "Regardez les détails avant de cocher."
        return ""

    def selection(self) -> list[Analyse]:
        """Les catégories actuellement cochées."""
        return [a for a in self.analyses
                if a.nom in self.coches and self.coches[a.nom].get()]

    def _maj_total(self) -> None:
        choisies = self.selection()
        nb = sum(a.nb_fichiers for a in choisies)
        taille = sum(a.taille for a in choisies)
        accord = "récupérable" if taille < 2 else "récupérables"  # « 0 o récupérable »
        self.total.configure(text=f"{formater_taille(taille)} {accord}")
        if choisies:
            self.detail_total.configure(
                text=(f"Sélection : {pluriel(len(choisies), 'catégorie')}, "
                      f"{pluriel(nb, 'fichier')}"))
        else:
            self.detail_total.configure(text="Cochez les catégories à nettoyer.")
        self.bouton_nettoyer.configure(state="normal" if choisies else "disabled")

    def _nettoyer(self) -> None:
        choisies = self.selection()
        if choisies:
            self._sur_nettoyer(choisies)


# --- 5. Bilan -------------------------------------------------------------------
class EcranBilan(ctk.CTkFrame):
    """Ce qui est parti à la corbeille, ce qui a été ignoré et pourquoi."""

    def __init__(self, parent, bilan: Bilan | None, corbeille_videe: bool | None,
                 sur_ouvrir_corbeille: Callable[[], None],
                 sur_accueil: Callable[[], None]):
        super().__init__(parent, fg_color="transparent")
        bilan = bilan or Bilan(simulation=False)

        ctk.CTkLabel(self, text="Nettoyage terminé",
                     font=style.police_titre(22)).pack(anchor="w", padx=24, pady=(10, 4))

        resume = [f"Envoyés à la corbeille : {pluriel(bilan.nb_envoyes, 'fichier')}, "
                  f"{formater_taille(bilan.taille_envoyee)}"]
        if bilan.ignores:
            resume.append(f"Fichiers ignorés : {formater_nombre(len(bilan.ignores))}")
        if corbeille_videe is True:
            resume.append("Corbeille vidée définitivement (avant l'envoi des fichiers).")
        elif corbeille_videe is False:
            resume.append("Échec du vidage de la corbeille (voir le journal ci-dessous).")
        ctk.CTkLabel(self, text="\n".join(resume), justify="left").pack(
            anchor="w", padx=24)

        # Message important : rien n'est encore libéré sur le disque.
        if bilan.nb_envoyes:
            cadre = ctk.CTkFrame(self, fg_color=(style.ORANGE, style.ORANGE))
            cadre.pack(fill="x", padx=24, pady=10)
            ctk.CTkLabel(
                cadre, text_color="white", font=style.police_titre(15),
                text=(f"Videz la corbeille pour libérer réellement "
                      f"{formater_taille(bilan.taille_envoyee)}."),
            ).pack(side="left", padx=14, pady=10)
            ctk.CTkButton(cadre, text="Ouvrir la corbeille",
                          command=sur_ouvrir_corbeille,
                          fg_color="white", text_color=style.ORANGE,
                          hover_color="#f3f3f3").pack(side="right", padx=14)

        # Deux onglets : la liste des envoyés et celle des ignorés.
        onglets = ctk.CTkTabview(self)
        onglets.pack(fill="both", expand=True, padx=24)
        envoyes = onglets.add(f"Envoyés ({formater_nombre(bilan.nb_envoyes)})")
        ignores = onglets.add(f"Ignorés ({formater_nombre(len(bilan.ignores))})")
        self._remplir(envoyes, [str(c) for c in bilan.envoyes],
                      "Aucun fichier envoyé à la corbeille.")
        if bilan.ignores:
            par_raison = "\n".join(f"  {formater_nombre(nb)} : {raison.value}"
                                   for raison, nb in bilan.par_raison().items())
            ctk.CTkLabel(ignores, text="Par raison :\n" + par_raison,
                         justify="left").pack(anchor="w")
        self._remplir(ignores, [f"{c}   ({r.value})" for c, r in bilan.ignores],
                      "Aucun fichier ignoré.")

        pied = ctk.CTkFrame(self, fg_color="transparent")
        pied.pack(fill="x", padx=24, pady=14)
        ctk.CTkButton(pied, text="Retour à l'accueil", command=sur_accueil,
                      height=40).pack(side="right")
        # Le journal n'est pas au même endroit en .exe : on affiche le vrai chemin.
        ctk.CTkLabel(pied, text=f"Détail de chaque action : {nettoyeur.CHEMIN_JOURNAL}",
                     text_color=style.TEXTE_DISCRET).pack(side="left")

    @staticmethod
    def _remplir(onglet, lignes: list[str], si_vide: str) -> None:
        texte = ctk.CTkTextbox(onglet, font=style.police_mono(), wrap="none")
        texte.pack(fill="both", expand=True)
        if len(lignes) > MAX_LIGNES_BILAN:
            reste = len(lignes) - MAX_LIGNES_BILAN
            lignes = lignes[:MAX_LIGNES_BILAN] + [
                f"… et {formater_nombre(reste)} {'autre' if reste < 2 else 'autres'} "
                "(voir le journal)."]
        texte.insert("1.0", "\n".join(lignes) or si_vide)
        texte.configure(state="disabled")
