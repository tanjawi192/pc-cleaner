; Recette Inno Setup : construit dist\PCCleaner-Setup-<version>.exe
;
; Ne pas compiler directement : utiliser build.ps1, qui construit d'abord
; dist\PCCleaner\ (PyInstaller) puis appelle
;     ISCC.exe /DAppVersion=<version> installer\PCCleaner.iss
; La version vient de version.py (le seul endroit où elle est écrite).
;
; Un .iss est découpé en sections [Setup], [Files], [Icons]… Les lignes
; commençant par « # » sont traitées par le préprocesseur (ISPP) avant la
; compilation, un peu comme des macros. Les chemins relatifs partent du
; dossier de ce fichier (installer\), d'où les « ..\ ».

#ifndef AppVersion
  #error "Version manquante : lancer build.ps1 (qui lit version.py), ou ISCC /DAppVersion=x.y.z"
#endif

#define AppName "PC Cleaner"
#define AppExe  "PCCleaner.exe"

[Setup]
; Identifiant unique de l'application : Windows s'en sert pour reconnaître
; une mise à jour de la même app. Ne JAMAIS le changer d'une version à
; l'autre. (Les doubles accolades {{ sont l'écriture d'une accolade seule.)
AppId={{FEC4E5D0-C1C8-47D1-BBF4-EBB8F544E275}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Ziyad Salimi

; Installation pour l'utilisateur courant seulement : pas de droits
; administrateur. Avec « lowest », {autopf} vaut %LOCALAPPDATA%\Programs.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes

; Fichier produit : dist\PCCleaner-Setup-1.0.0.exe
OutputDir=..\dist
OutputBaseFilename=PCCleaner-Setup-{#AppVersion}
SetupIconFile=..\assets\icone.ico

; Désinstalleur : visible dans Paramètres > Applications, avec l'icône de l'app.
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}

Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Ferme PC Cleaner s'il est ouvert pendant une mise à jour ou désinstallation.
CloseApplications=yes

[Languages]
; Interface de l'installateur en français.
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
; Case à cocher pour le raccourci Bureau, décochée par défaut (unchecked).
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Tout le dossier produit par PyInstaller (l'exe et son sous-dossier _internal).
Source: "..\dist\PCCleaner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Raccourcis : ils prennent l'icône intégrée à PCCleaner.exe, qui est
; assets\icone.ico (voir PCCleaner.spec, option icon=).
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: bureau

[Run]
; Case « Lancer PC Cleaner » sur la dernière page de l'installation.
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Les fichiers installés sont retirés automatiquement. On ajoute ici le
; dossier des journaux, créé par l'app elle-même (scanner/nettoyeur.py) :
; %LOCALAPPDATA%\PCCleaner.
Type: filesandordirs; Name: "{localappdata}\PCCleaner"
