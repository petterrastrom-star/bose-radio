@echo off
rem Tar bort autostart och brandvaggsregeln. Kor som administrator.
schtasks /end /tn "Koksradion" >nul 2>&1
schtasks /delete /tn "Koksradion" /f
netsh advfirewall firewall delete rule name="Koksradion"
echo Klart. Mappen kan nu raderas.
pause
