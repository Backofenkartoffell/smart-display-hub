# Smart Display Hub

[English](README.md) · **Deutsch**

Touch-Dashboard für den Raspberry Pi mit HDMI-Touchbildschirm. Es startet beim Hochfahren im Vollbild und zeigt
Uhr, Wetter, Kalender, Timer, Pi- und PC-Auslastung. Dazu kommen eine Smart-Home-Steuerung über Homebridge und eine OBS-Fernbedienung.
Eingerichtet wird alles direkt am Bildschirm, die Oberfläche gibt es auf Deutsch und Englisch.

![Hauptansicht](docs/main-de.png)

| Zuhause (Homebridge) | OBS-Fernbedienung |
|---|---|
| ![Zuhause](docs/home-de.png) | ![OBS](docs/obs.png) |
| **Einstellungen am Bildschirm** | **Kacheln verschieben** |
| ![Einstellungen](docs/settings.png) | ![Kacheln verschieben](docs/edit.png) |

<sub>Die Bilder zeigen Beispieldaten. Mit `www/index.html?demo` im Browser kannst du es auch ohne Pi ausprobieren.</sub>

## Voraussetzungen

- Raspberry Pi 3 oder neuer mit **Raspberry Pi OS mit Desktop** (Bookworm oder Trixie)
- Automatische Anmeldung am Desktop (Standard bei Raspberry Pi OS)
- Internet (für Wetter und die Installation der Pakete)
- Ein Touchbildschirm, **empfohlen 1024 × 600 oder größer**. Die Oberfläche passt sich automatisch an jede Auflösung an
  (z. B. 1280 × 800 oder 1920 × 1080); mit „Skalierung“ in den Einstellungen wird alles zusätzlich etwas größer oder kleiner.
- Ein gutes Netzteil (5 V / 2,5–3 A). Bei Unterspannung blitzt oben rechts ein ⚡ auf.

## Installation

Auf dem Pi (per SSH oder im Terminal):

```bash
git clone https://github.com/Backofenkartoffell/smart-display-hub.git
bash smart-display-hub/install.sh
sudo reboot
```

Ohne git: Lade das ZIP von GitHub herunter, kopiere den Ordner auf den Pi und führe darin `bash install.sh` aus.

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

Alle Einstellungen liegen in `~/dashboard/settings.json`. Nur der Benutzer kann die Datei lesen.
Passwörter bleiben auf dem Pi und werden in der Oberfläche nie angezeigt.

### Windows-PC (für OBS und PC-Auslastung)

- **OBS:** Werkzeuge → WebSocket-Server-Einstellungen → „WebSocket-Server aktivieren“. Das Passwort steht unter „Verbindungsinformationen anzeigen“.
- **LibreHardwareMonitor:** Options → Remote Web Server → Run.
- **Firewall:** In der Windows-Firewall eingehende Verbindungen auf TCP 4455 (OBS) und 8085 (LibreHardwareMonitor) nur von der IP des Pi erlauben.
  Beispiel in PowerShell als Administrator:

  ```
  New-NetFirewallRule -DisplayName "Smart Display Hub" -Direction Inbound -Protocol TCP -LocalPort 4455,8085 -RemoteAddress <IP-DES-PI> -Action Allow -Profile Private
  ```

## Bedienung

- **Uhr antippen:** Nachtmodus (dunkle, rote Uhr), nochmal tippen zum Beenden
- **Kalender:** wischen oder ‹ › für andere Monate
- **Zuhause:** Gerät antippen schaltet es an oder aus, mit dem Balken stellt man die Helligkeit ein
- **🎬 OBS** (oben rechts): Szenen wechseln, Aufnahme, Replaypuffer und Replay speichern

## Tipps

- Den Pi vor dem Ausstecken immer herunterfahren (`sudo shutdown now`). Sonst können Einstellungen oder das WLAN-Passwort verloren gehen.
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
| `www/index.html` | die komplette Oberfläche                                     |

## Lizenz

MIT, siehe [LICENSE](LICENSE).
