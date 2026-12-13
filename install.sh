#!/bin/bash
# Smart Display Hub - installs the touch dashboard on a Raspberry Pi (Raspberry Pi OS with desktop, Bookworm/Trixie).
# Installiert das Touch-Dashboard auf einem Raspberry Pi (Raspberry Pi OS mit Desktop, Bookworm/Trixie).
#
#   bash install.sh
#
# Was passiert:
#   1. noetige Pakete installieren (WebKit-Browser-Bibliothek, Emoji-Schrift)
#   2. Dateien nach ~/dashboard kopieren (vorhandene Einstellungen bleiben erhalten)
#   3. Autostart beim Anmelden einrichten
#   4. Bildschirmschoner/Abschalten des Bildschirms deaktivieren
# Danach den Pi neu starten. Alles Weitere (Wetter-Ort, Homebridge, OBS, PC) wird
# direkt auf dem Bildschirm unter ⚙ Einstellungen eingerichtet.
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/dashboard"

if [ "$(id -u)" = "0" ]; then
  echo "Please run as your normal user, NOT with sudo:  bash install.sh"
  echo "Bitte NICHT mit sudo starten, sondern als normaler Benutzer:  bash install.sh"
  exit 1
fi

echo "==> 1/4 Installing packages / Pakete installieren (sudo)"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends \
  python3 python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 fonts-noto-color-emoji curl

echo "==> 2/4 Copying files / Dateien kopieren -> $DEST"
mkdir -p "$DEST/www"
if [ "$SRC" != "$DEST" ]; then
  cp "$SRC"/server.py "$SRC"/hb.py "$SRC"/settings.py "$SRC"/browser.py "$SRC"/kiosk.sh "$DEST"/
  cp "$SRC"/www/index.html "$DEST"/www/
  for f in README.md README.de.md LICENSE uninstall.sh; do if [ -f "$SRC/$f" ]; then cp "$SRC/$f" "$DEST"/; fi; done
fi
chmod +x "$DEST"/kiosk.sh "$DEST"/server.py "$DEST"/browser.py
[ -f "$DEST/settings.json" ] && chmod 600 "$DEST/settings.json"

echo "==> 3/4 Autostart"
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/dashboard.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Smart Display Hub
Comment=Touch-Dashboard im Vollbild
Exec=$DEST/kiosk.sh
X-GNOME-Autostart-enabled=true
EOF

echo "==> 4/4 Disabling screen blanking / Bildschirm nicht abschalten"
if command -v raspi-config >/dev/null; then
  sudo raspi-config nonint do_blanking 1 || true
else
  echo "    raspi-config not found - disable screen blanking yourself if needed."
fi

echo
echo "Done! Reboot now / Fertig! Jetzt neu starten:   sudo reboot"
echo "The dashboard opens full screen after boot. Tap ⚙ (top left) to set it up."
echo "Das Dashboard startet danach im Vollbild. Einrichten: oben links auf ⚙ tippen."
