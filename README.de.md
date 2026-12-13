# Smart Display Hub

[English](README.md) · **Deutsch**

Touch-Dashboard für Linux-Geräte mit Touchbildschirm, z. B. einen Raspberry Pi. Es startet beim Hochfahren im Vollbild und zeigt
Uhr, Wetter, Kalender, Timer, System- und PC-Auslastung. Dazu kommen eine Smart-Home-Steuerung über Homebridge und eine OBS-Fernbedienung.
Eingerichtet wird alles direkt am Bildschirm, die Oberfläche gibt es auf Deutsch und Englisch.

> **Getestet nur auf einem Raspberry Pi 3 Model B (1 GB RAM) mit Raspberry Pi OS Trixie und einem 1024 × 600 Touchbildschirm.**
> Das ist die empfohlene Mindest-Hardware. Andere Linux-Systeme mit Desktop sollten funktionieren, sind aber ungetestet.
> Rückmeldungen dazu sind willkommen.

![Hauptansicht](docs/main-de.png)

| Zuhause (Homebridge) | OBS-Fernbedienung |
|---|---|
| ![Zuhause](docs/home-de.png) | ![OBS](docs/obs.png) |
| **Einstellungen am Bildschirm** | **Kacheln verschieben** |
| ![Einstellungen](docs/settings.png) | ![Kacheln verschieben](docs/edit.png) |

<sub>Die Bilder zeigen Beispieldaten. Mit `www/index.html?demo` im Browser kannst du es auch ohne Installation ausprobieren.</sub>

## Voraussetzungen

- **Linux mit grafischem Desktop** und automatischer Anmeldung am Desktop, zum Beispiel:
  - Raspberry Pi OS mit Desktop: **getestet mit Trixie**, Bookworm sollte auch gehen
  - Debian, Ubuntu, Linux Mint, Fedora, Arch, openSUSE — ungetestet; der Installer kann apt, dnf, pacman und zypper
- **Empfohlene Mindest-Hardware:** Raspberry Pi 3 (1 GB RAM) oder vergleichbar
- Python 3 mit PyGObject, GTK 3 und WebKit2GTK 4.1 (installiert der Installer)
- Internet (für Wetter und die Installation der Pakete)
- Ein Touchbildschirm, **empfohlen 1024 × 600 oder größer**. Die Oberfläche passt sich automatisch an jede Auflösung an
  (z. B. 1280 × 800 oder 1920 × 1080); mit „Skalierung“ in den Einstellungen wird alles zusätzlich etwas größer oder kleiner – abgeschnitten wird dabei nichts: Eine Kachel wird nur so weit vergrößert, wie ihr Inhalt hineinpasst.
- Beim Raspberry Pi: ein gutes Netzteil (5 V / 2,5–3 A). Bei Unterspannung wird alles langsam.

Windows und macOS werden nicht unterstützt: Der lokale Server liest Systemwerte aus `/proc`, und der Vollbild-Browser
nutzt WebKitGTK.

## Installation

Auf dem Gerät (per SSH oder im Terminal):

```bash
git clone https://github.com/Backofenkartoffell/smart-display-hub.git
bash smart-display-hub/install.sh
sudo reboot
```

Ohne git: Lade das ZIP von GitHub herunter, kopiere den Ordner auf das Gerät und führe darin `bash install.sh` aus.

Danach öffnet sich das Dashboard automatisch im Vollbild.

## Einrichten (direkt am Bildschirm)

Oben links auf **⚙** tippen. Zu jedem Punkt steht auf dem Bildschirm eine kurze Erklärung.
Beim Antippen eines Eingabefelds erscheint eine Bildschirmtastatur.

| Bereich     | Was einstellen                                                                    |
|-------------|-----------------------------------------------------------------------------------|
| 🎨 Design   | Sprache (Deutsch/Englisch), Farbschema, Akzentfarbe, Digital-/Analoguhr, Sekunden, fette Schrift, Skalierung |
| 🧩 Kacheln  | Kacheln verschieben (zwei Kacheln nacheinander antippen oder ziehen), große Kachel links oder rechts |
| ⛅ Wetter   | Ort suchen und antippen (Open-Meteo, kein Konto nötig)                            |
| 🏠 Zuhause  | Homebridge-Adresse und Login, danach Geräte und Raumtemperatur-Sensor auswählen  |
| 🎬 OBS      | IP des PCs, Port 4455 und Passwort aus OBS → Werkzeuge → WebSocket-Server-Einstellungen, danach die angezeigten Szenen |
| 🖥️ PC       | IP des PCs, auf dem LibreHardwareMonitor mit „Remote Web Server“ läuft (Port 8085) |
| 🕒 Uhrzeit  | Systemzeit, Zeitzone, automatische Zeit an/aus, Zeit aus dem Internet, manuell stellen |
| 🌐 Netzwerk | Zugriff aus dem Heimnetz an/aus, Geräte koppeln (QR-Code/PIN), ansehen oder steuern |
| 🔄 Update   | Nach Updates suchen und installieren, Backups erstellen und wiederherstellen      |

Alle Einstellungen liegen in `~/dashboard/settings.json`. Nur der Benutzer kann die Datei lesen.
Passwörter bleiben auf dem Gerät und werden in der Oberfläche nie angezeigt.

### Uhrzeit

**⚙ → 🕒 Uhrzeit** zeigt Systemzeit und Zeitzone. Stimmt die Zeit nicht, kann man die automatische Internetzeit
einschalten, die Zeit einmalig von einem Webserver holen (hilft, wenn Zeitserver blockiert sind), Datum und Uhrzeit von
Hand stellen oder die Zeitzone ändern (suchen oder mit einem Tipp die Zeitzone des Wetter-Orts übernehmen). Das Stellen
läuft über `timedatectl` und braucht Admin-Rechte ohne Passwortabfrage – bei Raspberry Pi OS ist das Standard. Auf
anderen Systemen z. B. per sudoers-Regel für `timedatectl` freigeben, sonst zeigt die Seite einen Hinweis.

### Zugriff aus dem Heimnetz

Standardmäßig aus. Unter **⚙ → 🌐 Netzwerk** lässt sich das Dashboard für Handys, Tablets und PCs im Heimnetz
freigeben, auf einem eigenen Port (Standard `http://<Geräte-IP>:8091`). Es teilt sich nie einen Port mit anderen
Web-Oberflächen auf dem Gerät (Homebridge, OBS …): Bekannte Ports werden abgelehnt, und ist der Port schon belegt, startet
das Dashboard dort nicht und zeigt einen Hinweis.

- **Koppeln**: **📱 Gerät koppeln** antippen und den QR-Code mit der Handykamera scannen oder die Adresse öffnen und den
  6-stelligen PIN eingeben. Ein PIN gilt 5 Minuten und für ein Gerät, nach 5 Fehlversuchen ist eine Minute Pause. Der Browser
  behält die Kopplung ein Jahr (HttpOnly-Cookie); auf dem Gerät liegt nur ein Hash davon (`lan_pairs.json`).
  **Alle entfernen** meldet alle Geräte ab.
- **Nur ansehen** (Standard) oder **Erlauben**, dass gekoppelte Geräte Geräte schalten und OBS steuern.
- **Handys** bekommen automatisch eine eigene Ansicht: Widgets untereinander zum Scrollen. Unter **☰ Ansicht** wählt jedes
  Handy, welche Widgets es zeigt, die Reihenfolge und sein eigenes Design; OBS bleibt eine eigene Seite.
  `?mobile` / `?desktop` erzwingen eine Ansicht.
- Einstellungen, Updates, Backups und Uhrzeit lassen sich aus dem Netzwerk nie ändern – nur am Gerät selbst.
- Einfaches HTTP: gedacht fürs eigene Heimnetz, nicht fürs Internet. Den Port nicht im Router freigeben.

### Updates und Backups

Versionen heißen **Jahr.Nummer** – 26.1 ist die erste Version 2026, 26.2 die zweite, eine Fehlerkorrektur wird 26.2.1.
Die installierte Version steht in `VERSION` und unter ⚙ → Hilfe; was sich geändert hat, steht in [CHANGELOG.md](CHANGELOG.md)
und auf der [Release-Seite](https://github.com/Backofenkartoffell/smart-display-hub/releases).

Unter **⚙ → 🔄 Update** schaut das Dashboard bei GitHub nach einer neuen Version (automatisch einmal am Tag, abschaltbar;
ein Punkt am ⚙ zeigt an, wenn es eine gibt) und zeigt die Änderungen. **Aktualisieren** lädt sie herunter und ersetzt nur die Programmdateien,
deine Einstellungen bleiben erhalten. Vor jedem Update wird automatisch ein Backup angelegt.

Ein Backup enthält die Programmdateien, `settings.json` (mit Passwörtern) und Design/Kachel-Anordnung. Backups liegen auf
dem Gerät in `~/dashboard/backups` (nur für deinen Benutzer lesbar), die letzten 5 bleiben erhalten. **Wiederherstellen**
holt alles zurück und startet das Dashboard neu. Neue Systempakete installiert ein Update nicht.

Für Forks: Das eigene Repository in `updater.py` eintragen (`REPO = "user/repo"`) und Releases mit Tags wie `v26.1`
veröffentlichen; im Repository muss eine Datei `VERSION` mit derselben Nummer liegen. Nur veröffentlichte Releases zählen –
Änderungen auf `main` und Vorabversionen werden nicht als Update angeboten.

### Windows-PC (für OBS und PC-Auslastung)

- **OBS:** Werkzeuge → WebSocket-Server-Einstellungen → „WebSocket-Server aktivieren“. Das Passwort steht unter „Verbindungsinformationen anzeigen“.
- **LibreHardwareMonitor:** Options → Remote Web Server → Run.
- **Firewall:** In der Windows-Firewall eingehende Verbindungen auf TCP 4455 (OBS) und 8085 (LibreHardwareMonitor) nur von der IP des Dashboard-Geräts erlauben.
  Beispiel in PowerShell als Administrator:

  ```
  New-NetFirewallRule -DisplayName "Smart Display Hub" -Direction Inbound -Protocol TCP -LocalPort 4455,8085 -RemoteAddress <IP-DES-DASHBOARDS> -Action Allow -Profile Private
  ```

## Bedienung

- **Uhr antippen:** Nachtmodus (dunkle, rote Uhr), nochmal tippen zum Beenden
- **Kalender:** wischen oder ‹ › für andere Monate
- **Zuhause:** Gerät antippen schaltet es an oder aus, mit dem Balken stellt man die Helligkeit ein
- **🎬 OBS** (oben rechts): Szenen wechseln, Aufnahme, Replaypuffer und Replay speichern

## Tipps

- Das Gerät vor dem Ausstecken immer herunterfahren (`sudo shutdown now`). Sonst können Einstellungen oder das WLAN-Passwort verloren gehen.
- Deinstallieren: `bash ~/dashboard/uninstall.sh`. Damit werden der Autostart entfernt und das Dashboard beendet.

## Dateien

| Datei          | Zweck                                                          |
|----------------|----------------------------------------------------------------|
| `install.sh`   | Installation und Autostart                                      |
| `kiosk.sh`     | startet Server und Vollbild-Browser (wird beim Anmelden aufgerufen) |
| `browser.py`   | schlanker Vollbild-Browser auf WebKitGTK (wenig RAM, schwarzer Start) |
| `server.py`    | lokaler Webserver auf 127.0.0.1:8080, Systemwerte, OBS-Anmeldung |
| `hb.py`        | Anbindung an Homebridge                                         |
| `settings.py`  | liest und speichert `settings.json`                            |
| `updater.py`   | Update-Suche und -Installation aus GitHub-Releases             |
| `VERSION`      | installierte Versionsnummer (z. B. 26.1)                       |
| `backup.py`    | Backups erstellen, auflisten, wiederherstellen                 |
| `timeset.py`   | Systemzeit und Zeitzone (timedatectl)                          |
| `lanauth.py`   | Kopplung für den Heimnetz-Zugriff (PIN, Cookie)                |
| `www/index.html` | die komplette Oberfläche                                     |

## Lizenz

MIT, siehe [LICENSE](LICENSE).
