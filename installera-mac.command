#!/bin/bash
# Installerar Köksradion på en Mac. Dubbelklicka, eller kör: bash installera-mac.command
set -e
cd "$(dirname "$0")"
DIR="$(pwd)"
LABEL="se.koksradion"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

echo "== Köksradion: installation =="

# 1) Python
PY=""
for c in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
  if [ -x "$c" ] && "$c" -c "import sys; assert sys.version_info >= (3, 9)" 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo
  echo "Python saknas. Installera det från https://www.python.org/downloads/ och kör sedan den här filen igen."
  open "https://www.python.org/downloads/" || true
  exit 1
fi
echo "[1/3] Python: $PY"

# 2) Egen Python-miljö med AirPlay-delen
echo "[2/3] Installerar AirPlay-delen (pyatv)..."
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt

# 3) Autostart (startar när någon loggar in, och startas om om det kraschar)
echo "[3/3] Ställer in autostart..."
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$DIR/.venv/bin/python</string>
    <string>$DIR/bose_radio.py</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$DIR/bose-radio-fel.log</string>
</dict>
</plist>
EOF
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"

echo
echo "Klart! Radion körs nu i bakgrunden och startar av sig själv."
echo "OBS: Om Macen frågar om Python får hitta enheter på lokalt nätverk"
echo "     eller ta emot inkommande anslutningar: svara Tillåt."
echo "Inställningar: http://localhost:8742"
echo "Prova: tryck på knapp 1 på högtalaren."
sleep 2
open "http://localhost:8742" || true
