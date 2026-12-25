@echo off
setlocal
cd /d "%~dp0"

set "HOST_MANIFEST=%~dp0com.yt51.player.json"
set "HOST_BAT=%~dp0native_host.bat"
set "EXT_ID=kfocoioijdncgikepgelkdddojcekakb"

python -c "import json, sys; json.dump({'name': 'com.yt51.player', 'description': 'YouTube 5.1 Native Messaging Host', 'path': sys.argv[1], 'type': 'stdio', 'allowed_origins': [f'chrome-extension://{sys.argv[2]}/']}, open(sys.argv[3], 'w', encoding='utf-8'), indent=2)" "%HOST_BAT%" "%EXT_ID%" "%HOST_MANIFEST%"

reg add "HKCU\Software\Google\Chrome\NativeMessagingHosts\com.yt51.player" /ve /t REG_SZ /d "%HOST_MANIFEST%" /f >nul
reg add "HKCU\Software\Microsoft\Edge\NativeMessagingHosts\com.yt51.player" /ve /t REG_SZ /d "%HOST_MANIFEST%" /f >nul

echo Native messaging host registered for Chrome and Edge.
echo Manifest: %HOST_MANIFEST%
echo.
echo Next step:
echo   1. Open chrome://extensions or edge://extensions
echo   2. Enable "Developer mode"
echo   3. Click "Load unpacked" and select:
echo      %~dp0extension
pause
