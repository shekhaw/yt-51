@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    python -m pip install pyinstaller
)

echo Building YouTube 5.1.exe...
python -m PyInstaller --noconfirm --onefile --windowed --add-data "mpv_audio_menu.lua;." --add-data "rife_60fps.vpy;." --name "YouTube 5.1" app.py
if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Built: %~dp0dist\YouTube 5.1.exe
pause
