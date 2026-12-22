@echo off
rem Double-click: the window to choose game, disc (language), screen, quality and HD textures (configurator.py).
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 -I configurator.py %* & exit /b)
where pythonw >nul 2>nul && (start "" pythonw -I configurator.py %* & exit /b)
echo Python 3 is missing / Falta Python 3: https://www.python.org/downloads/
echo Keep "Add python.exe to PATH" ticked / Deja marcado "Add python.exe to PATH".
pause
