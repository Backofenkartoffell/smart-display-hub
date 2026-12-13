# Smart Display Hub

**English** · [Deutsch](README.de.md)

A touch dashboard for a Raspberry Pi with an HDMI touch screen. It starts full screen at boot and shows a clock,
weather, a calendar, a timer, and Pi and PC load. It also has smart-home control through Homebridge and an OBS remote
that works like a stream deck. Everything is set up on the screen itself, and the interface is in English or German.

Built for a Raspberry Pi 3 (1 GB) at 1024 × 600. It is light enough to run next to Homebridge.

![Main screen](docs/main.png)

| Home (Homebridge) | OBS remote |
|---|---|
| ![Home](docs/home.png) | ![OBS](docs/obs.png) |
| **Settings on the screen** | **Move tiles** |
| ![Settings](docs/settings.png) | ![Edit layout](docs/edit.png) |

<sub>Screenshots use demo data. Open `www/index.html?demo` in a browser to try it without a Pi.</sub>

## Features

- **Clock**: digital or analog, optional seconds, night mode (dim red clock)
- **Weather**: current weather and a 5-day forecast from [Open-Meteo](https://open-meteo.com) (no account or API key)
- **Calendar**: week numbers and German public holidays; swipe to change months
- **Timer**, **Pi stats** (temperature, CPU, RAM, storage)
- **PC stats** from a Windows PC running [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
- **Home**: switch lights, outlets and blinds through [Homebridge](https://homebridge.io). Pick and order your devices, set
  brightness with a large slider, and show a room temperature sensor below the weather.
- **OBS remote**: switch scenes, start or stop recording, toggle the replay buffer and save replays
  (obs-websocket, built into OBS 28+)
- **Layout**: tap two tiles to swap them, or drag one onto another; the large tile can go on the left or the right
- **Design**: 4 color schemes (incl. OLED black), accent colors, bold text, scaling 80–130 %
- On-screen keyboard for all input fields; mouse support with a pointer that hides itself

## Requirements

- Raspberry Pi 3 or newer with **Raspberry Pi OS with desktop** (Bookworm or Trixie), auto-login to the desktop (the default)
- A touch screen, **1024 × 600 or larger recommended**. The layout scales automatically to any resolution
  (e.g. 1280 × 800, 1920 × 1080); the scaling option makes everything a bit bigger or smaller on top.
- A good power supply (5 V / 2.5–3 A). Under-voltage makes everything slow.

## Install

On the Pi (via SSH or a terminal):

```bash
git clone https://github.com/Backofenkartoffell/smart-display-hub.git
bash smart-display-hub/install.sh
sudo reboot
```

Without git, download the ZIP from GitHub, copy the folder to the Pi and run `bash install.sh` inside it.

The installer:

1. installs `python3-gi`, `gir1.2-webkit2-4.1` and the emoji font
2. copies the files to `~/dashboard`
3. adds an autostart entry
4. turns off screen blanking

To uninstall, run `bash ~/dashboard/uninstall.sh`.

## Setup (on the screen)

Tap **⚙** in the top left. Every option has a short explanation next to it.

| Section    | What to set                                                                           |
|------------|---------------------------------------------------------------------------------------|
| 🎨 Design  | Language, color scheme, accent color, clock type, seconds, bold text, scaling         |
| 🧩 Tiles   | Move tiles, large tile left or right, reset                                           |
| ⛅ Weather | Search your town and tap the result                                                   |
| 🏠 Home    | Homebridge address and login, then the devices to show and the temperature sensor     |
| 🎬 OBS     | PC IP, port 4455, password, then the scenes to show                                   |
| 🖥️ PC      | IP of the PC running LibreHardwareMonitor (port 8085)                                 |

All settings are stored in `~/dashboard/settings.json` with permissions 600. Passwords stay on the Pi and are never
sent to the page. For OBS, the Pi computes the login hash itself.

### Windows PC (OBS and PC stats)

- **OBS**: Tools → WebSocket Server Settings → enable the server. The password is under *Show Connect Info*.
- **LibreHardwareMonitor**: Options → Remote Web Server → Run.
- **Firewall**: allow TCP 4455 (OBS) and 8085 (LibreHardwareMonitor) only from the Pi. Run this in PowerShell as administrator:

  ```powershell
  New-NetFirewallRule -DisplayName "Smart Display Hub" -Direction Inbound -Protocol TCP -LocalPort 4455,8085 -RemoteAddress <PI-IP> -Action Allow -Profile Private
  ```

## Files

| File             | Purpose                                                              |
|------------------|----------------------------------------------------------------------|
| `install.sh`     | installation and autostart                                           |
| `kiosk.sh`       | starts the server and the full-screen browser (run at login)         |
| `browser.py`     | minimal full-screen browser on WebKitGTK (low RAM, black from the first frame) |
| `server.py`      | local web server on 127.0.0.1:8080: system stats, PC stats, OBS auth |
| `hb.py`          | Homebridge client (cameras and alarm systems are never shown)        |
| `settings.py`    | reads and writes `settings.json`                                     |
| `www/index.html` | the whole interface (HTML/CSS/JS, no build step)                     |

### Larger screens

The dashboard is designed for 1024 × 600 and scales up automatically, here at 1920 × 1080:

![1920 × 1080](docs/res-1920x1080.png)

## Tips

- Always shut the Pi down before you unplug it (`sudo shutdown now`), or settings and Wi-Fi credentials can get lost.
- The server only listens on `127.0.0.1`, so other devices on the network can't reach it.

## License

MIT, see [LICENSE](LICENSE).
