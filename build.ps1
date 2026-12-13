# Construit tout d'un coup :
#   1. lance les tests (pytest) : on ne construit rien si un test échoue ;
#   2. construit l'exécutable : dist\PCCleaner\PCCleaner.exe (PyInstaller) ;
#   3. compile l'installateur : dist\PCCleaner-Setup-<version>.exe (Inno Setup).
#
# Usage (depuis le dossier du projet, dans PowerShell) :
#     .\build.ps1
#
# Prérequis : pip install -r requirements-dev.txt (dans le .venv),
# et Inno Setup 6 installé (https://jrsoftware.org/isinfo.php).

# On ne met PAS $ErrorActionPreference = "Stop" : PyInstaller écrit ses
# messages normaux (INFO) sur la sortie d'erreur, et PowerShell 5.1 les
# prendrait pour des erreurs. On vérifie plutôt $LASTEXITCODE (code de
# sortie du programme : 0 = succès) après chaque commande.
Set-Location $PSScriptRoot        # dossier du script, d'où qu'on le lance

# Python du .venv s'il existe, sinon celui du système.
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# Cherche ISCC.exe (le compilateur en ligne de commande d'Inno Setup) :
# d'abord là où le désinstalleur d'Inno Setup dit qu'il est installé
# (registre, pour une installation utilisateur ou pour tous), puis dans les
# dossiers habituels.
function Find-Iscc {
    $cles = @(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
    )
    $dossiers = @()
    foreach ($cle in $cles) {
        $infos = Get-ItemProperty -Path $cle -ErrorAction SilentlyContinue
        if ($infos -and $infos.InstallLocation) { $dossiers += $infos.InstallLocation }
    }
    $dossiers += "$env:LOCALAPPDATA\Programs\Inno Setup 6"
    $dossiers += "${env:ProgramFiles(x86)}\Inno Setup 6"
    $dossiers += "$env:ProgramFiles\Inno Setup 6"
    foreach ($dossier in $dossiers) {
        $iscc = Join-Path $dossier "ISCC.exe"
        if (Test-Path $iscc) { return $iscc }
    }
    return $null
}

# On vérifie Inno Setup dès le début, pour ne pas attendre PyInstaller
# avant de découvrir qu'il manque.
$iscc = Find-Iscc
if (-not $iscc) { throw "ISCC.exe introuvable : Inno Setup 6 est-il installé ?" }

# La version, lue dans version.py (le seul endroit où elle est écrite).
$version = & $python -c "from version import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0 -or -not $version) { throw "Impossible de lire version.py." }
Write-Host "PC Cleaner version $version" -ForegroundColor Cyan

# 1. Les tests.
& $python -m pytest
if ($LASTEXITCODE -ne 0) { throw "Des tests échouent : construction annulée." }

# 2. L'icône : recréée seulement si elle manque.
if (-not (Test-Path "assets\icone.ico")) {
    & $python outils\creer_icone.py
    if ($LASTEXITCODE -ne 0) { throw "Échec de la création de l'icône." }
}

# 3. L'exécutable. --clean : repart de zéro (vide le cache de build\) ;
#    --noconfirm : remplace dist\PCCleaner\ sans poser de question.
& $python -m PyInstaller PCCleaner.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller." }

# 4. L'installateur. /D définit la variable AppVersion utilisée dans le .iss.
& $iscc "/DAppVersion=$version" "installer\PCCleaner.iss"
if ($LASTEXITCODE -ne 0) { throw "Échec d'Inno Setup." }

Write-Host ""
Write-Host "Exécutable prêt   : dist\PCCleaner\PCCleaner.exe" -ForegroundColor Green
Write-Host "Installateur prêt : dist\PCCleaner-Setup-$version.exe" -ForegroundColor Green
