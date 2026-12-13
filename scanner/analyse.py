"""Analyse de toutes les catégories et préparation d'un nettoyage.

Logique pure, partagée par le terminal (scan.py) et l'interface (ui/) :
- CATEGORIES : la liste ordonnée des modules de catégorie ;
- Analyse : le résultat d'une catégorie (nom, risque, résultats, totaux) ;
- analyser_tout() : lance chaque catégorie avec un callback de progression ;
- preparer_nettoyage() : à partir des catégories cochées, sépare les fichiers
  à envoyer à la corbeille du vidage de la corbeille (qui est à part).
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from scanner import (corbeille, gros_fichiers, incomplets, navigateurs,
                     telechargements, temp)
from scanner.resultat import Resultat
from scanner.securite import NiveauRisque

# Ordre d'affichage des catégories : (nom, module)
CATEGORIES = [
    (temp.CATEGORIE, temp),
    (navigateurs.CATEGORIE, navigateurs),
    (corbeille.CATEGORIE, corbeille),
    (incomplets.CATEGORIE, incomplets),
    (telechargements.CATEGORIE, telechargements),
    (gros_fichiers.CATEGORIE, gros_fichiers),
]

# Callback de progression de l'analyse complète :
# (indice de la catégorie, nom de la catégorie, fichiers vus, total ou None).
ProgressionAnalyse = Callable[[int, str, int, int | None], None]


@dataclass
class Analyse:
    """Résultat de l'analyse d'une catégorie."""

    nom: str
    risque: NiveauRisque
    resultats: list[Resultat]

    @property
    def nb_fichiers(self) -> int:
        return sum(r.nb_fichiers for r in self.resultats)

    @property
    def taille(self) -> int:
        return sum(r.taille for r in self.resultats)

    @property
    def est_corbeille(self) -> bool:
        return self.nom == corbeille.CATEGORIE

    @property
    def cochable(self) -> bool:
        """Peut-on cocher cette catégorie ? Jamais si « signalé seulement » ou vide."""
        return self.risque.supprimable and bool(self.resultats)

    @property
    def cochee_par_defaut(self) -> bool:
        """Seules les catégories SUR (et non vides) sont pré-cochées."""
        return self.cochable and self.risque.coche_par_defaut


def analyser_tout(progression: ProgressionAnalyse | None = None,
                  categories=None) -> list[Analyse]:
    """Analyse chaque catégorie, dans l'ordre de CATEGORIES.

    Args:
        progression : appelé avec (indice, nom, fait, total) pendant l'analyse,
            dont un premier appel (indice, nom, 0, None) au début de chaque
            catégorie, pour pouvoir afficher son nom tout de suite.
        categories : liste (nom, module) à analyser (CATEGORIES par défaut ;
            les tests en passent une fausse).
    """
    analyses = []
    for indice, (nom, module) in enumerate(categories or CATEGORIES):
        rappel = None
        if progression is not None:
            progression(indice, nom, 0, None)

            # i=indice, n=nom : on « fige » les valeurs de ce tour de boucle
            # (sinon toutes les fonctions verraient la dernière catégorie).
            def rappel(fait, total, i=indice, n=nom):
                progression(i, n, fait, total)

        resultats = module.analyser(progression=rappel)
        analyses.append(Analyse(nom, module.RISQUE, resultats))
    return analyses


def preparer_nettoyage(choisies: Iterable[Analyse]) -> tuple[list[Resultat], bool]:
    """Sépare ce qu'il faut faire pour les catégories cochées.

    Les catégories non cochables (signalées seulement, vides) sont ignorées,
    même si on les passe par erreur.

    Returns:
        (fichiers à envoyer à la corbeille, True s'il faut vider la corbeille)
    """
    a_envoyer: list[Resultat] = []
    vider = False
    for analyse in choisies:
        if not analyse.cochable:
            continue
        if analyse.est_corbeille:
            vider = True
        else:
            a_envoyer.extend(analyse.resultats)
    return a_envoyer, vider
