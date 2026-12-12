"""Tests de scanner/analyse.py : analyse complète et préparation du nettoyage.

On utilise de faux modules de catégorie : aucun vrai dossier n'est analysé.
"""

from pathlib import Path
from types import SimpleNamespace

from scanner import corbeille
from scanner.analyse import Analyse, analyser_tout, preparer_nettoyage
from scanner.resultat import Resultat
from scanner.securite import NiveauRisque


def _resultat(nom: str, taille: int, categorie: str, risque: NiveauRisque,
              nb: int = 1) -> Resultat:
    return Resultat(Path(nom), taille, None, categorie, risque, nb)


def _faux_module(risque: NiveauRisque, resultats: list[Resultat]):
    """Imite un module de catégorie : RISQUE et analyser(progression=...)."""
    def analyser(progression=None):
        if progression is not None:
            progression(len(resultats), None)
        return resultats
    return SimpleNamespace(RISQUE=risque, analyser=analyser)


def test_analyser_tout_appelle_la_progression_par_categorie():
    sur = [_resultat("a", 10, "A", NiveauRisque.SUR)]
    categories = [("A", _faux_module(NiveauRisque.SUR, sur)),
                  ("B", _faux_module(NiveauRisque.A_VERIFIER, []))]
    appels = []

    analyses = analyser_tout(lambda *infos: appels.append(infos), categories)

    assert [a.nom for a in analyses] == ["A", "B"]
    assert analyses[0].taille == 10 and analyses[0].nb_fichiers == 1
    # Un appel d'ouverture (0, None), puis celui du module, pour chaque catégorie
    assert appels == [(0, "A", 0, None), (0, "A", 1, None),
                      (1, "B", 0, None), (1, "B", 0, None)]


def test_cases_cochees_par_defaut_selon_le_risque():
    r = [_resultat("x", 1, "X", NiveauRisque.SUR)]
    assert Analyse("X", NiveauRisque.SUR, r).cochee_par_defaut
    assert not Analyse("X", NiveauRisque.A_VERIFIER, r).cochee_par_defaut
    assert Analyse("X", NiveauRisque.A_VERIFIER, r).cochable
    assert not Analyse("X", NiveauRisque.SIGNALE_SEULEMENT, r).cochable
    assert not Analyse("X", NiveauRisque.SUR, []).cochable  # vide


def test_preparer_nettoyage_separe_la_corbeille_et_refuse_les_signales():
    temp = Analyse("Temp", NiveauRisque.SUR,
                   [_resultat("t", 5, "Temp", NiveauRisque.SUR)])
    poubelle = Analyse(corbeille.CATEGORIE, NiveauRisque.A_VERIFIER,
                       [_resultat("c", 99, corbeille.CATEGORIE,
                                  NiveauRisque.A_VERIFIER, nb=3)])
    gros = Analyse("Gros", NiveauRisque.SIGNALE_SEULEMENT,
                   [_resultat("g", 10**9, "Gros", NiveauRisque.SIGNALE_SEULEMENT)])

    a_envoyer, vider = preparer_nettoyage([temp, poubelle, gros])

    assert [r.chemin for r in a_envoyer] == [Path("t")]  # ni corbeille, ni gros
    assert vider is True
    assert preparer_nettoyage([temp]) == (temp.resultats, False)
