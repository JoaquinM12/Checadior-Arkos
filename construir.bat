@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0venv312\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo No se encontro venv312\Scripts\python.exe.
    pause
    exit /b 1
)

set "ISCC=%~dp0tools\InnoPortable\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo No se encontro Inno Setup. Instala Inno Setup 7 para crear el instalador.
    pause
    exit /b 1
)

echo Construyendo Arkos Checador...
"%PYTHON%" -m PyInstaller --noconfirm --clean --distpath "%~dp0dist\BuildApp" --workpath "%~dp0build\app" ArkosChecador.spec
if errorlevel 1 goto :error

echo Creando instalador con asistente...
"%ISCC%" "%~dp0Instalador.iss"
if errorlevel 1 goto :error

echo.
echo Instalador creado en dist\Instalador.
pause
exit /b 0

:error
echo.
echo La compilacion o el instalador tuvo un error. Revisa el mensaje anterior.
pause
exit /b 1


