# CLAUDE.md — Règles du projet PC Cleaner

Nettoyeur de PC pour Windows en Python 3.14 + CustomTkinter.
Projet d'apprentissage : l'utilisateur est étudiant, explique brièvement chaque fichier créé ou modifié.

## Règles de sécurité (non négociables)

1. **Jamais de suppression sans confirmation** : aucun fichier n'est supprimé sans
   que l'utilisateur ait confirmé explicitement dans l'interface.
2. **Toujours `send2trash`** : utiliser `send2trash.send2trash()` pour envoyer à la
   corbeille. Ne jamais utiliser `os.remove`, `os.unlink`, `shutil.rmtree`,
   `Path.unlink` ou toute autre suppression définitive.
3. **Dossiers interdits** :
   - Ne jamais toucher `C:\Windows`, **sauf** `C:\Windows\Temp`.
   - Ne jamais toucher `C:\Program Files` ni `C:\Program Files (x86)`.
   - Vérifier les chemins après résolution (`Path.resolve()`) pour éviter les
     contournements par liens symboliques ou `..`.

## Conventions de code

- Code, commentaires et docstrings **en français**.
- `scanner/` : logique pure, sans dépendance à l'interface (testable).
- `ui/` : interface CustomTkinter uniquement.
- `tests/` : tests pytest ; ne jamais tester sur de vrais fichiers système,
  utiliser des dossiers temporaires (`tmp_path`).

## Commandes

- Lancer : `python main.py`
- Tests : `pytest`
- Dépendances : `pip install -r requirements.txt`
