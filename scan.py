"""Lance toutes les catégories du scanner et affiche un tableau récapitulatif.

Usage :
    python scan.py              analyse seulement, rien n'est supprimé
    python scan.py --nettoyer   analyse, puis nettoyage interactif :
                                choix des catégories, simulation, confirmation
"""

import argparse
import time

from scanner import corbeille, nettoyeur
from scanner.analyse import CATEGORIES
from scanner.nettoyeur import Bilan, nettoyer, vider_corbeille
from scanner.resultat import Resultat
from scanner.securite import NiveauRisque
from scanner.utils import formater_nombre, formater_taille, pluriel

# En simulation, nombre maximal de fichiers listés à l'écran
# (la liste complète est dans logs/nettoyage.log).
MAX_LIGNES_SIMULATION = 50


def afficher_progression(fait: int, total: int | None) -> None:
    """Callback de progression pour le terminal : « 3 200 / 12 733 fichiers ».

    Le « \\r » ramène le curseur en début de ligne : chaque appel réécrit la
    même ligne au lieu d'en ajouter une nouvelle. Si le total est inconnu
    (None, pendant une analyse), on affiche seulement le nombre de fichiers vus.
    """
    if total is None:
        texte = f"{pluriel(fait, 'fichier')} {'examiné' if fait < 2 else 'examinés'}"
    else:
        texte = f"{formater_nombre(fait)} / {pluriel(total, 'fichier')}"
    print(f"\r  {texte}   ", end="", flush=True)


def analyser_tout() -> list[tuple[str, NiveauRisque, list[Resultat]]]:
    """Analyse chaque catégorie : renvoie (nom, risque, résultats) par catégorie."""
    analyses = []
    for nom, module in CATEGORIES:
        print(f"Analyse : {nom}...", flush=True)
        debut = time.perf_counter()
        resultats = module.analyser(progression=afficher_progression)
        print()  # termine la ligne de progression
        print(f"  -> terminé en {time.perf_counter() - debut:.1f} s")
        analyses.append((nom, module.RISQUE, resultats))
    return analyses


def afficher_tableau(analyses, numeroter: bool = False) -> None:
    """Affiche le tableau des catégories (avec numéros et risque si demandé)."""
    l_num = 4 if numeroter else 0
    l_nom, l_nb, l_taille, l_risque = 28, 10, 12, 18
    largeur = l_num + l_nom + l_nb + l_taille + 4 + (l_risque + 2 if numeroter else 0)
    separateur = "-" * largeur

    def ligne(num, nom, nb, taille, risque):
        debut = f"{num:<{l_num}}" if numeroter else ""
        fin = f"  {risque:<{l_risque}}" if numeroter else ""
        return f"{debut}{nom:<{l_nom}}  {nb:>{l_nb}}  {taille:>{l_taille}}{fin}"

    print()
    print(ligne("N°", "Catégorie", "Fichiers", "Taille", "Risque"))
    print(separateur)
    for i, (nom, risque, resultats) in enumerate(analyses, start=1):
        nb = sum(r.nb_fichiers for r in resultats)
        taille = formater_taille(sum(r.taille for r in resultats))
        print(ligne(f"{i}.", nom, formater_nombre(nb), taille, risque.value))
    print(separateur)
    total_nb = sum(r.nb_fichiers for _, _, res in analyses for r in res)
    total_taille = sum(r.taille for _, _, res in analyses for r in res)
    print(ligne("", "TOTAL", formater_nombre(total_nb), formater_taille(total_taille), ""))


# --- Nettoyage interactif -------------------------------------------------------
def choisir_categories(analyses) -> list[int]:
    """Demande les catégories à nettoyer ; renvoie leurs indices (base 0).

    - Entrée vide : les catégories SUR (et non vides) sont choisies par défaut.
    - Les catégories A_VERIFIER ne sont prises que si l'utilisateur les tape.
    - Les catégories SIGNALE_SEULEMENT sont toujours refusées.
    """
    par_defaut = [
        i for i, (_, risque, res) in enumerate(analyses)
        if risque is NiveauRisque.SUR and res
    ]
    texte_defaut = ",".join(str(i + 1) for i in par_defaut) or "aucune"

    while True:
        print()
        print("Catégories à nettoyer : numéros séparés par des virgules.")
        print(f"Entrée vide = catégories sûres ({texte_defaut}). « 0 » = aucune.")
        reponse = input("Votre choix : ").strip()
        if reponse == "":
            return par_defaut
        if reponse == "0":
            return []

        choix, valide = [], True
        for morceau in reponse.replace(" ", "").split(","):
            if not morceau.isdigit() or not 1 <= int(morceau) <= len(analyses):
                print(f"  « {morceau} » n'est pas un numéro valide.")
                valide = False
                continue
            i = int(morceau) - 1
            nom, risque, res = analyses[i]
            if not risque.supprimable:
                print(f"  « {nom} » est signalé seulement : jamais nettoyé.")
                valide = False
            elif not res:
                print(f"  « {nom} » est vide : rien à nettoyer.")
            elif i not in choix:
                choix.append(i)
        if valide:
            return choix


def _afficheur_limite():
    """Crée une fonction d'affichage qui s'arrête après MAX_LIGNES_SIMULATION."""
    compteur = {"n": 0}

    def afficher(texte: str) -> None:
        compteur["n"] += 1
        if compteur["n"] <= MAX_LIGNES_SIMULATION:
            print(texte)
        elif compteur["n"] == MAX_LIGNES_SIMULATION + 1:
            print(f"  ... (liste complète dans {nettoyeur.CHEMIN_JOURNAL})")

    return afficher


def afficher_bilan(bilan: Bilan) -> None:
    """Affiche un bilan de nettoyage ou de simulation."""
    verbe = "seraient envoyés" if bilan.simulation else "envoyés"
    print(f"  Fichiers {verbe} à la corbeille : {formater_nombre(bilan.nb_envoyes)}")
    envoye = "Serait envoyé à la corbeille" if bilan.simulation else "Envoyé à la corbeille"
    print(f"  {envoye} : {formater_taille(bilan.taille_envoyee)}")
    if bilan.nb_envoyes:
        print("  (Ces fichiers occupent encore le disque : videz la corbeille "
              "pour libérer réellement l'espace.)")
    if bilan.ignores:
        print(f"  Fichiers ignorés : {formater_nombre(len(bilan.ignores))}")
        for raison, nb in bilan.par_raison().items():
            print(f"    - {formater_nombre(nb)} : {raison.value}")


def confirmer(question: str) -> bool:
    """Vrai seulement si l'utilisateur tape exactement « oui »."""
    return input(f"{question} Tapez « oui » pour confirmer : ").strip().lower() == "oui"


def nettoyage_interactif(analyses) -> None:
    """Choix des catégories, simulation, confirmation(s), puis nettoyage."""
    afficher_tableau(analyses, numeroter=True)
    indices = choisir_categories(analyses)
    if not indices:
        print("Aucune catégorie choisie : rien n'est fait.")
        return

    vider = any(analyses[i][0] == corbeille.CATEGORIE for i in indices)
    a_nettoyer = [
        r for i in indices if analyses[i][0] != corbeille.CATEGORIE
        for r in analyses[i][2]
    ]

    # 1. Simulation : rien n'est touché.
    print("\n=== SIMULATION (aucun fichier n'est touché) ===")
    simulation = nettoyer(a_nettoyer, simulation=True, afficher=_afficheur_limite())
    afficher_bilan(simulation)
    if vider:
        contenu = next(res for n, _, res in analyses if n == corbeille.CATEGORIE)
        nb = sum(r.nb_fichiers for r in contenu)
        taille = formater_taille(sum(r.taille for r in contenu))
        print(f"  Corbeille : {pluriel(nb, 'élément')} ({taille}) "
              f"{'serait supprimé' if nb < 2 else 'seraient supprimés'} DÉFINITIVEMENT.")

    if simulation.nb_envoyes == 0 and not vider:
        print("Rien à nettoyer.")
        return

    # 2. Confirmation finale.
    print()
    if not confirmer("Lancer le nettoyage réel ?"):
        print("Annulé : rien n'a été touché.")
        return

    # 3. Corbeille d'abord, avec une 2e confirmation : ainsi les fichiers
    #    envoyés à la corbeille juste après restent récupérables.
    if vider:
        print()
        print("ATTENTION : vider la corbeille est DÉFINITIF et IRRÉVERSIBLE.")
        print("Les fichiers qu'elle contient ne pourront plus être récupérés.")
        if confirmer("Vider définitivement la corbeille ?"):
            if vider_corbeille(confirme=True):
                print("  Corbeille vidée.")
            else:
                print("  Échec du vidage de la corbeille (voir le journal).")
        else:
            print("  Corbeille conservée.")

    # 4. Envoi des fichiers à la corbeille.
    if a_nettoyer:
        print("\n=== NETTOYAGE ===")
        bilan = nettoyer(a_nettoyer, simulation=False, progression=afficher_progression)
        print()  # termine la ligne de progression
        afficher_bilan(bilan)
    print(f"Détail de chaque action : {nettoyeur.CHEMIN_JOURNAL}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse (et nettoie) le PC.")
    parser.add_argument(
        "--nettoyer", action="store_true",
        help="après l'analyse, propose un nettoyage (simulation puis confirmation)",
    )
    args = parser.parse_args()

    analyses = analyser_tout()
    if args.nettoyer:
        nettoyage_interactif(analyses)
    else:
        afficher_tableau(analyses)


if __name__ == "__main__":
    main()
