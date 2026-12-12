"""Lance toutes les catégories du scanner et affiche un tableau récapitulatif.

Aucun fichier n'est supprimé : on mesure seulement.
Usage : python scan.py
"""

import time

from scanner import corbeille, gros_fichiers, navigateurs, telechargements, temp
from scanner.utils import formater_taille

# Ordre d'affichage des catégories : (nom, module)
CATEGORIES = [
    (temp.CATEGORIE, temp),
    (navigateurs.CATEGORIE, navigateurs),
    (corbeille.CATEGORIE, corbeille),
    (telechargements.CATEGORIE, telechargements),
    (gros_fichiers.CATEGORIE, gros_fichiers),
]


def main() -> None:
    """Analyse chaque catégorie puis affiche le tableau."""
    lignes = []  # (catégorie, nombre de fichiers, taille totale)
    for nom, module in CATEGORIES:
        print(f"Analyse : {nom}...", flush=True)
        debut = time.perf_counter()
        resultats = module.analyser()
        duree = time.perf_counter() - debut
        nb = sum(r.nb_fichiers for r in resultats)
        taille = sum(r.taille for r in resultats)
        lignes.append((nom, nb, taille))
        print(f"  -> terminé en {duree:.1f} s")

    # Largeurs des colonnes
    l_nom, l_nb, l_taille = 25, 10, 12
    separateur = "-" * (l_nom + l_nb + l_taille + 4)

    print()
    print(f"{'Catégorie':<{l_nom}}  {'Fichiers':>{l_nb}}  {'Taille':>{l_taille}}")
    print(separateur)
    for nom, nb, taille in lignes:
        print(f"{nom:<{l_nom}}  {nb:>{l_nb}}  {formater_taille(taille):>{l_taille}}")
    print(separateur)
    total_nb = sum(nb for _, nb, _ in lignes)
    total_taille = sum(t for _, _, t in lignes)
    print(
        f"{'TOTAL':<{l_nom}}  {total_nb:>{l_nb}}  {formater_taille(total_taille):>{l_taille}}"
    )


if __name__ == "__main__":
    main()
