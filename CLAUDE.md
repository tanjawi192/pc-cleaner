# CLAUDE.md — Règles du projet PC Cleaner

Nettoyeur de PC pour Windows en Python 3.14 + CustomTkinter.
Projet d'apprentissage : l'utilisateur est étudiant, explique brièvement chaque fichier créé ou modifié.

## Règles de sécurité (non négociables)

1. **Jamais de suppression sans confirmation** : aucun fichier n'est supprimé sans
   que l'utilisateur ait confirmé explicitement dans l'interface.
2. **Toujours `send2trash`** : utiliser `send2trash.send2trash()` pour envoyer à la
   corbeille. Ne jamais utiliser `os.remove`, `os.unlink`, `shutil.rmtree`,
   `Path.unlink` ou toute autre suppression définitive.
   - **Seule exception : la corbeille.** On ne peut pas envoyer la corbeille à
     la corbeille : son vidage passe par `SHEmptyRecycleBin` (shell32), et
     uniquement après une **confirmation séparée** qui avertit clairement que
     l'opération est **définitive** et irréversible.
3. **Dossiers interdits** (vérifiés par `scanner.securite.est_sur()`) :
   - Ne jamais toucher `C:\Windows`, **sauf** `C:\Windows\Temp`.
   - Ne jamais toucher `C:\Program Files`, `C:\Program Files (x86)`,
     `C:\ProgramData`, ni un dossier `System32`.
   - Ne jamais toucher `AppData`, **sauf** `%TEMP%` et les dossiers de cache
     précis des navigateurs (définis dans `securite.py`).
   - Ne jamais proposer une racine : `C:\` ou le dossier utilisateur entier.
   - Vérifier les chemins après résolution (`Path.resolve()`) pour éviter les
     contournements par liens symboliques ou `..`.
4. **Niveaux de risque** : chaque `Resultat` a un `risque` (`NiveauRisque`).
   `SUR` peut être pré-coché ; `A_VERIFIER` jamais pré-coché ;
   `SIGNALE_SEULEMENT` (gros fichiers) n'est jamais coché ni supprimé
   automatiquement.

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
