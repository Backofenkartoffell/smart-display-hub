#!/bin/bash
# Startet das Dashboard im Vollbild (wird beim Login automatisch aufgerufen).
# Browser: browser.py - minimaler Kiosk-Browser auf WebKitGTK, sparsam auf dem Pi 3,
# schwarzer Hintergrund vom ersten Frame an.
DIR="$(cd "$(dirname "$0")" && pwd)"

# Server starten, falls er noch nicht laeuft
if ! pgrep -f "$DIR/server.py" >/dev/null; then
  python3 "$DIR/server.py" &
fi

# Warten bis der Server antwortet
for i in $(seq 1 30); do
  curl -s -o /dev/null http://127.0.0.1:8080/ && break
  sleep 1
done

# Software-Rendering: der Grafiktreiber des Pi 3 macht mit WebKit-Beschleunigung Probleme
export WEBKIT_DISABLE_DMABUF_RENDERER=1
export WEBKIT_DISABLE_COMPOSITING_MODE=1
export GTK_THEME=Adwaita:dark

# Browser neu starten, falls er abstuerzt
while true; do
  python3 "$DIR/browser.py" http://127.0.0.1:8080/
  sleep 3
done
