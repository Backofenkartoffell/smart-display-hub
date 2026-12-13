#!/bin/bash
# Startet das Dashboard im Vollbild (wird beim Login automatisch aufgerufen).
# Browser: browser.py - minimaler Kiosk-Browser auf WebKitGTK, sparsam (auch auf einem Raspberry Pi 3),
# schwarzer Hintergrund vom ersten Frame an.
DIR="$(cd "$(dirname "$0")" && pwd)"

# Python waehlen, das GTK/WebKit kennt: zuerst das System-Python (/usr/bin/python3), weil ein anderes
# python3 im PATH (conda, pyenv, venv ...) die Systembibliotheken oft nicht hat.
# Pick a Python that has GTK/WebKit: system Python first, since conda/pyenv/venv often lack them.
PY=python3
for p in /usr/bin/python3 /usr/local/bin/python3 "$(command -v python3)"; do
  if [ -x "$p" ] && "$p" -c "import gi; gi.require_version('WebKit2', '4.1')" 2>/dev/null; then PY="$p"; break; fi
done

# Server starten, falls er noch nicht laeuft
if ! pgrep -f "$DIR/server.py" >/dev/null; then
  "$PY" "$DIR/server.py" &
fi

# Warten bis der Server antwortet
for _ in $(seq 1 30); do
  curl -s -o /dev/null http://127.0.0.1:8080/ && break
  sleep 1
done

# Software-Rendering: stabil auf allen Grafiktreibern (z. B. Pi 3, bei dem WebKit-Beschleunigung Probleme macht)
export WEBKIT_DISABLE_DMABUF_RENDERER=1
export WEBKIT_DISABLE_COMPOSITING_MODE=1
export GTK_THEME=Adwaita:dark

# Browser neu starten, falls er abstuerzt
while true; do
  "$PY" "$DIR/browser.py" http://127.0.0.1:8080/
  sleep 3
done
