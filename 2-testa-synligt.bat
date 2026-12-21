@echo off
rem Kor radion i ett synligt fonster, for felsokning.
rem Stanger forst bakgrundsversionen sa att de inte krockar.
cd /d "%~dp0"
schtasks /end /tn "Koksradion" >nul 2>&1
echo Radion kor. Stang fonstret for att avsluta.
".venv\Scripts\python.exe" bose_radio.py
pause
