"""Exécution d'un travail long dans un thread, sans geler la fenêtre.

Pourquoi un thread ?
    Tkinter n'a qu'une seule boucle d'événements (mainloop), qui tourne dans
    le thread principal. Pendant qu'une fonction s'exécute dans ce thread, la
    boucle est bloquée : plus de redessin, plus de clics, et Windows affiche
    « Ne répond pas ». On lance donc l'analyse (ou le nettoyage) dans un
    thread séparé.

Pourquoi ne pas toucher l'interface depuis ce thread ?
    Tkinter s'appuie sur l'interpréteur Tcl/Tk, qui n'est pas conçu pour être
    appelé depuis plusieurs threads à la fois. Modifier un widget depuis un
    autre thread peut provoquer des erreurs aléatoires (« main thread is not
    in main loop »), des affichages corrompus, voire un plantage : et ce
    genre de bug n'apparaît qu'une fois sur cent, donc il est très difficile
    à trouver. Règle : seul le thread principal touche aux widgets.

Comment faire alors ?
    Le thread de travail ne touche à aucun widget : il dépose des messages
    dans une file (queue.Queue, prévue pour être partagée entre threads).
    Le thread principal relève cette file toutes les 50 ms grâce à after(),
    qui planifie un appel dans la boucle d'événements : c'est donc toujours
    lui qui met l'interface à jour.
"""

import queue
import threading
from collections.abc import Callable
from typing import Any

# Délai entre deux relevés de la file, en millisecondes.
INTERVALLE_MS = 50


class TacheArrierePlan:
    """Lance `travail` dans un thread et relaie ses nouvelles au thread principal.

    Args:
        widget : n'importe quel widget Tkinter (pour utiliser after()).
        travail : fonction exécutée dans le thread. Elle reçoit une fonction
            `signaler(*infos)` à appeler pour donner sa progression, et renvoie
            son résultat final.
        sur_progression : appelée (thread principal) avec les infos de la
            dernière progression signalée.
        sur_fin : appelée (thread principal) avec le résultat du travail.
        sur_erreur : appelée (thread principal) avec l'exception, si le
            travail a planté.
    """

    def __init__(
        self,
        widget,
        travail: Callable[[Callable[..., None]], Any],
        sur_progression: Callable[..., None],
        sur_fin: Callable[[Any], None],
        sur_erreur: Callable[[BaseException], None],
    ):
        self._widget = widget
        self._travail = travail
        self._sur_progression = sur_progression
        self._sur_fin = sur_fin
        self._sur_erreur = sur_erreur
        self._file: queue.Queue = queue.Queue()

    def lancer(self) -> None:
        """Démarre le thread, puis le relevé périodique de la file."""
        # daemon=True : si l'utilisateur ferme la fenêtre pendant l'analyse,
        # le programme peut s'arrêter sans attendre la fin du thread.
        threading.Thread(target=self._executer, daemon=True).start()
        self._widget.after(INTERVALLE_MS, self._relever)

    # --- Dans le thread de travail : AUCUN widget ici ---------------------------
    def _executer(self) -> None:
        try:
            resultat = self._travail(self._signaler)
        except Exception as erreur:  # on remonte tout plantage à l'interface
            self._file.put(("erreur", erreur))
        else:
            self._file.put(("fin", resultat))

    def _signaler(self, *infos) -> None:
        self._file.put(("progression", infos))

    # --- Dans le thread principal (appelé par after) ----------------------------
    def _relever(self) -> None:
        """Vide la file et met à jour l'interface, puis se replanifie."""
        derniere_progression = None
        fin = None
        while True:
            try:
                genre, valeur = self._file.get_nowait()
            except queue.Empty:
                break
            if genre == "progression":
                # Seule la plus récente compte : inutile de redessiner 10 fois.
                derniere_progression = valeur
            else:
                fin = (genre, valeur)

        if derniere_progression is not None:
            self._sur_progression(*derniere_progression)
        if fin is None:
            self._widget.after(INTERVALLE_MS, self._relever)  # on repasse plus tard
        elif fin[0] == "fin":
            self._sur_fin(fin[1])
        else:
            self._sur_erreur(fin[1])
