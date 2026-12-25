@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Installing Python dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install Python packages. Make sure Python 3.10+ is installed.
    pause
    exit /b 1
)

echo [2/3] Checking yt-dlp...
where yt-dlp >nul 2>&1
if errorlevel 1 (
    echo Installing yt-dlp via winget...
    winget install -e --id yt-dlp.yt-dlp
) else (
    echo yt-dlp is already installed.
)

echo [3/3] Checking mpv...
where mpv >nul 2>&1
if errorlevel 1 (
    echo Installing mpv via winget...
    winget install -e --id shinchiro.mpv
) else (
    echo mpv is already installed.
)

echo.
echo Setup complete! Run run.bat to start YouTube 5.1.
pause
