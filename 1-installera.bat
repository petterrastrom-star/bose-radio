@echo off
rem Installerar Koksradion pa Windows-datorn.
rem Hogerklicka och valj "Kor som administrator".
setlocal
cd /d "%~dp0"

net session >nul 2>&1
if errorlevel 1 (
  echo.
  echo  Hogerklicka pa filen och valj "Kor som administrator".
  echo.
  pause
  exit /b 1
)

where py >nul 2>&1
if errorlevel 1 (
  echo.
  echo  Python saknas. Installera det forst fran https://www.python.org/downloads/
  echo  och kryssa i "Add python.exe to PATH" i installationen.
  echo.
  pause
  exit /b 1
)

echo [1/4] Skapar egen Python-miljo for radion...
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv || goto fel

echo [2/4] Installerar AirPlay-delen (pyatv)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fel

echo [3/4] Oppnar brandvaggen for hemnatet (sa att hogtalaren kan svara)...
for /f "delims=" %%i in ('".venv\Scripts\python.exe" -c "import sys,os;print(sys.base_prefix)"') do set BASE=%%i
netsh advfirewall firewall delete rule name="Koksradion" >nul 2>&1
netsh advfirewall firewall add rule name="Koksradion" dir=in action=allow program="%BASE%\python.exe"  remoteip=localsubnet enable=yes >nul
netsh advfirewall firewall add rule name="Koksradion" dir=in action=allow program="%BASE%\pythonw.exe" remoteip=localsubnet enable=yes >nul
netsh advfirewall firewall add rule name="Koksradion" dir=in action=allow program="%~dp0.venv\Scripts\python.exe"  remoteip=localsubnet enable=yes >nul
netsh advfirewall firewall add rule name="Koksradion" dir=in action=allow program="%~dp0.venv\Scripts\pythonw.exe" remoteip=localsubnet enable=yes >nul

echo [4/4] Staller in att radion startar av sig sjalv nar datorn startar...
schtasks /delete /tn "Koksradion" /f >nul 2>&1
schtasks /create /tn "Koksradion" /sc onstart /delay 0001:00 /ru SYSTEM /rl HIGHEST ^
  /tr "\"%~dp0.venv\Scripts\pythonw.exe\" \"%~dp0bose_radio.py\"" /f || goto fel
schtasks /run /tn "Koksradion" >nul

echo.
echo  Klart! Radion kor nu i bakgrunden och startar sjalv efter omstart.
echo  Installningar: http://localhost:8742  (eller fran mobilen: http://DATORNS-NAMN:8742)
echo  Prova: tryck pa knapp 1 pa hogtalaren.
echo.
pause
exit /b 0

:fel
echo.
echo  Nagot gick fel. Ta en bild pa texten ovan.
echo.
pause
exit /b 1
