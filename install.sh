#!/bin/bash
# Smart Display Hub - installs the touch dashboard on Linux with a desktop
# (tested on Raspberry Pi OS Trixie; apt, dnf, pacman and zypper are supported).
# Installiert das Touch-Dashboard unter Linux mit Desktop
# (getestet auf Raspberry Pi OS Trixie; apt, dnf, pacman und zypper werden unterstuetzt).
#
#   bash install.sh
#
# Was passiert:
#   1. noetige Pakete installieren (WebKit-Browser-Bibliothek, Emoji-Schrift)
#   2. Dateien nach ~/dashboard kopieren (vorhandene Einstellungen bleiben erhalten)
#   3. Autostart beim Anmelden einrichten
#   4. Bildschirmschoner/Abschalten des Bildschirms deaktivieren
# Danach neu starten. Alles Weitere (Wetter-Ort, Homebridge, OBS, PC) wird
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
if command -v apt-get >/dev/null; then          # Debian, Ubuntu, Raspberry Pi OS, Mint ...
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends \
    python3 python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 fonts-noto-color-emoji curl
elif command -v dnf >/dev/null; then            # Fedora
  sudo dnf install -y python3 python3-gobject gtk3 webkit2gtk4.1 google-noto-emoji-color-fonts curl
elif command -v pacman >/dev/null; then         # Arch, Manjaro
  sudo pacman -S --needed --noconfirm python python-gobject gtk3 webkit2gtk-4.1 noto-fonts-emoji curl
elif command -v zypper >/dev/null; then         # openSUSE
  sudo zypper install -y python3 python3-gobject typelib-1_0-Gtk-3_0 typelib-1_0-WebKit2-4_1 google-noto-coloremoji-fonts curl
else
  echo "    Unknown package manager. Please install yourself / Bitte selbst installieren:"
  echo "    python3, PyGObject (python3-gi), GTK 3, WebKit2GTK 4.1, an emoji font, curl"
fi
# Python waehlen, das GTK/WebKit kennt: zuerst das System-Python (/usr/bin/python3), weil ein anderes
# python3 im PATH (conda, pyenv, venv ...) die Systembibliotheken oft nicht hat.
# Pick a Python that has GTK/WebKit: system Python first, since conda/pyenv/venv often lack them.
PY=python3
for p in /usr/bin/python3 /usr/local/bin/python3 "$(command -v python3)"; do
  if [ -x "$p" ] && "$p" -c "import gi; gi.require_version('WebKit2', '4.1')" 2>/dev/null; then PY="$p"; break; fi
done
if ! "$PY" -c "import gi; gi.require_version('WebKit2', '4.1')" 2>/dev/null; then
  echo "    WARNING: WebKit2GTK 4.1 for Python not found - the full-screen browser will not start."
  echo "    WARNUNG: WebKit2GTK 4.1 fuer Python fehlt - der Vollbild-Browser startet nicht."
fi

echo "==> 2/4 Copying files / Dateien kopieren -> $DEST"
mkdir -p "$DEST/www"
if [ "$SRC" != "$DEST" ]; then
  cp "$SRC"/*.py "$SRC"/kiosk.sh "$DEST"/
  cp -r "$SRC"/www/. "$DEST"/www/
  for f in README.md README.de.md LICENSE uninstall.sh; do if [ -f "$SRC/$f" ]; then cp "$SRC/$f" "$DEST"/; fi; done
fi
chmod +x "$DEST"/kiosk.sh "$DEST"/server.py "$DEST"/browser.py "$DEST"/uninstall.sh 2>/dev/null || true
[ -f "$DEST/settings.json" ] && chmod 600 "$DEST/settings.json"
# Installierte Version merken (fuer "Update" in den Einstellungen), wenn aus einem git-Clone installiert wird
SHA="$(git -C "$SRC" rev-parse HEAD 2>/dev/null || true)"
if [ -n "$SHA" ]; then
  DATE="$(git -C "$SRC" log -1 --format=%cI 2>/dev/null || true)"
  printf '{"sha": "%s", "date": "%s"}\n' "$SHA" "$DATE" > "$DEST/version.json"
fi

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
elif command -v gsettings >/dev/null && gsettings list-schemas 2>/dev/null | grep -q org.gnome.desktop.session; then
  gsettings set org.gnome.desktop.session idle-delay 0 || true
  gsettings set org.gnome.desktop.screensaver lock-enabled false || true
else
  echo "    Please turn off screen blanking / sleep in your desktop settings."
  echo "    Bitte Bildschirmschoner/Abschalten in den Desktop-Einstellungen ausschalten."
fi

echo
echo "Done! Reboot now (or log out and in) / Fertig! Jetzt neu starten:   sudo reboot"
echo "The dashboard opens full screen after boot. Tap ⚙ (top left) to set it up."
echo "Das Dashboard startet danach im Vollbild. Einrichten: oben links auf ⚙ tippen."
