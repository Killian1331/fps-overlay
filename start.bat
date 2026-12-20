@echo off
cd /d "%~dp0"
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" & exit /b)
py -3 -c "import tkinter" >nul 2>&1 || (echo Python wird installiert. Das dauert etwas ... & winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements & echo Fertig. Bitte start.bat noch einmal starten. & pause & exit /b)
if not exist PresentMon.exe powershell -NoProfile -Command "$a=(Invoke-RestMethod https://api.github.com/repos/GameTechDev/PresentMon/releases/latest).assets | Where-Object {$_.name -like 'PresentMon-*-x64.exe'} | Select-Object -First 1; Invoke-WebRequest $a.browser_download_url -OutFile PresentMon.exe"
powershell -NoProfile -Command "try{Invoke-WebRequest https://raw.githubusercontent.com/Killian1331/fps-overlay/main/fps_overlay.py -OutFile fps_overlay.new -ErrorAction Stop;Move-Item fps_overlay.new fps_overlay.py -Force}catch{}"
start "" pyw -3 fps_overlay.py
