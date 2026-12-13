# Changelog

Versions are named **year.number**: 26.1 is the first release of 2026, 26.2 the second, and so on.
Small bug-fix releases add a third number (26.2.1). Updates are published as
[GitHub releases](https://github.com/Backofenkartoffell/smart-display-hub/releases) and can be installed on the
device under **⚙ → 🔄 Update**.

Versionen heißen **Jahr.Nummer**: 26.1 ist die erste Version 2026, 26.2 die zweite usw. Kleine Fehlerkorrekturen
bekommen eine dritte Zahl (26.2.1). Updates erscheinen als GitHub-Releases und lassen sich am Gerät unter
**⚙ → 🔄 Update** installieren.

## 26.3 – 2026-12-13

### Deutsch
- Behoben: **„Replay speichern“** im OBS-Tab hat nichts gespeichert (der Knopf war doppelt belegt und hat stattdessen die OBS-Einstellungen neu gespeichert). Fehler zeigt der Knopf jetzt an.
- Neu: **Handy-Ansicht** beim Aufruf aus dem Heimnetz – wird automatisch erkannt, Widgets untereinander zum Scrollen.
- Unter **☰ Ansicht** pro Handy auswählen, welche Widgets angezeigt werden (Uhr, Wetter, Zuhause, Kalender, System, Timer, PC) und in welcher Reihenfolge, dazu Design (Farbschema, Akzentfarbe, Uhr, Schrift, Sprache).
- OBS bleibt auf dem Handy eine eigene Seite (🎬 OBS oben rechts).

### English
- Fixed: **"Save replay"** in the OBS tab saved nothing (the button was wired twice and re-saved the OBS settings instead). The button now shows errors.
- New: **phone view** for home network access – detected automatically, widgets stacked for scrolling.
- Under **☰ View**, choose per phone which widgets are shown (clock, weather, home, calendar, system, timer, PC) and in which order, plus design (color scheme, accent, clock, font, language).
- On phones OBS stays a separate page (🎬 OBS top right).

## 26.2 – 2026-12-13

### Deutsch
- Neu: **Zugriff aus dem Heimnetz** (⚙ → 🌐 Netzwerk, standardmäßig aus). Eigener Port (8091), der sich nicht mit anderen Web-Oberflächen wie Homebridge beißt.
- Geräte **koppeln per QR-Code oder 6-stelligem PIN**; die Kopplung bleibt per Cookie ein Jahr gespeichert, „Alle entfernen“ meldet alle ab.
- Aus dem Netzwerk nur ansehen oder auf Wunsch auch Geräte schalten und OBS steuern. Einstellungen, Updates, Backups und Uhrzeit nur am Gerät.

### English
- New: **home network access** (⚙ → 🌐 Network, off by default). Own port (8091) that doesn't collide with other web interfaces like Homebridge.
- **Pair devices via QR code or 6-digit PIN**; the pairing is kept for a year in a cookie, "Remove all" logs everyone out.
- From the network view only, or optionally also switch devices and control OBS. Settings, updates, backups and time only on the device.

## 26.1 – 2026-12-13

### Deutsch
- Erste Version mit Versionsnummer. Updates kommen ab jetzt nur noch als veröffentlichte Versionen.
- Neue Einstellungsseite **Uhrzeit**: Systemzeit und Zeitzone, automatische Zeit an/aus, Zeit aus dem Internet holen, Datum und Uhrzeit von Hand stellen.
- **Skalierung** schneidet nichts mehr ab: Eine Kachel wird nur so weit vergrößert, wie ihr Inhalt hineinpasst.
- **Update & Backup**: Updates mit einem Tipp, automatisches Backup vor jedem Update, Backups wiederherstellen.
- Wetter: eigene Offline-Ansicht, letztes Wetter bleibt mit „offline · Stand“ sichtbar; wächst auf hohen Bildschirmen mit.
- Läuft auf Linux allgemein (apt, dnf, pacman, zypper); getestet auf Raspberry Pi 3.

### English
- First release with a version number. From now on, updates only come as published releases.
- New settings page **Time**: system time and time zone, automatic time on/off, get the time from the internet, set date and time by hand.
- **Scaling** no longer cuts anything off: a tile is enlarged only as far as its content fits.
- **Update & backup**: one-tap updates, automatic backup before every update, restore backups.
- Weather: proper offline view, the last weather stays visible with "offline · as of"; grows on tall screens.
- Runs on Linux in general (apt, dnf, pacman, zypper); tested on a Raspberry Pi 3.
