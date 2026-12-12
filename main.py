"""Point d'entrée de l'application PC Cleaner.

Pour l'instant, ce fichier ouvre seulement une fenêtre vide.
La logique de nettoyage viendra plus tard dans les paquets scanner/ et ui/.
"""

import customtkinter as ctk


def main() -> None:
    """Crée la fenêtre principale et lance la boucle d'événements."""
    # Thème visuel : suit le mode clair/sombre de Windows
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")

    # Fenêtre principale de l'application
    app = ctk.CTk()
    app.title("PC Cleaner")
    app.geometry("800x500")

    # mainloop() garde la fenêtre ouverte et traite les clics, etc.
    app.mainloop()


# Ce bloc ne s'exécute que si on lance le fichier directement
# (python main.py), pas quand il est importé par un autre module.
if __name__ == "__main__":
    main()
