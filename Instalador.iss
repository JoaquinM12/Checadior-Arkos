#define MyAppName "Arkos Checador"
#define MyAppVersion "1.1.9"
#define MyAppPublisher "ARKOS"
#define AppBuildDir "dist\BuildApp\ArkosChecador"

[Setup]
AppId={{A7632D38-8F3E-48E5-BA2B-E6F31519C8C1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
SetupIconFile=Recursos\ArkosChecador.ico
DefaultDirName={autopf}\Arkos Checador
DefaultGroupName=Arkos Checador
UninstallDisplayIcon={app}\ArkosChecador\ArkosChecador.exe
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64
OutputDir=dist\Instalador
OutputBaseFilename=ArkosChecador-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "{#AppBuildDir}\*"; DestDir: "{app}\ArkosChecador"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "Configuracion\conexion.tidb.ejemplo.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "tools\deployment\conexion_mysql.json"; DestDir: "{localappdata}\ArkosChecador"; Flags: ignoreversion uninsneveruninstall
Source: "tools\deployment\isrgrootx1.pem"; DestDir: "{localappdata}\ArkosChecador"; Flags: ignoreversion uninsneveruninstall

[Icons]
Name: "{autoprograms}\Arkos Checador"; Filename: "{app}\ArkosChecador\ArkosChecador.exe"; WorkingDir: "{app}\ArkosChecador"
Name: "{autodesktop}\Arkos Checador"; Filename: "{app}\ArkosChecador\ArkosChecador.exe"; WorkingDir: "{app}\ArkosChecador"

[Run]
Filename: "{app}\ArkosChecador\ArkosChecador.exe"; Description: "Iniciar Arkos Checador"; WorkingDir: "{app}\ArkosChecador"; Flags: postinstall nowait skipifsilent

