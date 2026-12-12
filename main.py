"""Point d'entrée de l'application PC Cleaner : ouvre l'interface graphique.

L'interface est dans le paquet ui/, la logique (analyse, nettoyage) dans
scanner/. Pour la version en ligne de commande : python scan.py
"""

from ui.application import lancer

# Ce bloc ne s'exécute que si on lance le fichier directement
# (python main.py), pas quand il est importé par un autre module.
if __name__ == "__main__":
    lancer()
