#!/bin/bash
# Entfernt den Autostart des Dashboards und beendet es. Die Dateien in ~/dashboard
# (inkl. settings.json mit den Zugangsdaten) bleiben liegen - bei Bedarf selbst loeschen:
#   rm -r ~/dashboard
rm -f "$HOME/.config/autostart/dashboard.desktop"
pkill -f "dashboard/kiosk[.]sh" || true
pkill -f "dashboard/browser[.]py" || true
pkill -f "dashboard/server[.]py" || true
echo "Autostart entfernt und Dashboard beendet."
