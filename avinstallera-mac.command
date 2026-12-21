#!/bin/bash
# Stänger av Köksradion och tar bort autostarten på Macen.
LABEL="se.koksradion"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
P="$HOME/Library/LaunchAgents/$LABEL.plist"; [ -f "$P" ] && { [ -x /usr/bin/trash ] && /usr/bin/trash "$P" || rm -f "$P"; }
echo "Klart. Köksradion är avstängd och startar inte längre av sig själv."
echo "Mappen kan nu läggas i papperskorgen."
