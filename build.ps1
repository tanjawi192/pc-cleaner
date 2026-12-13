# Construit l'exécutable Windows : dist\PCCleaner\PCCleaner.exe
#
# Usage (depuis le dossier du projet, dans PowerShell) :
#     .\build.ps1
#
# Prérequis : pip install -r requirements-dev.txt (dans le .venv).
# Le dossier dist\PCCleaner\ est autonome : on peut le copier sur un autre
# PC Windows, Python n'y est pas nécessaire.

# On ne met PAS $ErrorActionPreference = "Stop" : PyInstaller écrit ses
# messages normaux (INFO) sur la sortie d'erreur, et PowerShell 5.1 les
# prendrait pour des erreurs. On vérifie plutôt $LASTEXITCODE (code de
# sortie du programme : 0 = succès) après chaque commande.
Set-Location $PSScriptRoot        # dossier du script, d'où qu'on le lance

# Python du .venv s'il existe, sinon celui du système.
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# 1. L'icône : recréée seulement si elle manque.
if (-not (Test-Path "assets\icone.ico")) {
    & $python outils\creer_icone.py
    if ($LASTEXITCODE -ne 0) { throw "Échec de la création de l'icône." }
}

# 2. La construction. --clean : repart de zéro (vide le cache de build\) ;
#    --noconfirm : remplace dist\PCCleaner\ sans poser de question.
& $python -m PyInstaller PCCleaner.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller." }

Write-Host ""
Write-Host "Exécutable prêt : dist\PCCleaner\PCCleaner.exe" -ForegroundColor Green
