# Smart Display Hub

**English** · [Deutsch](README.de.md)

A touch dashboard for Linux devices with a touch screen, such as a Raspberry Pi. It starts full screen at boot and shows
a clock, weather, a calendar, a timer, and system and PC load. It also has smart-home control through Homebridge and an OBS remote
that works like a stream deck. Everything is set up on the screen itself, and the interface is in English or German.

Light enough to run on a Raspberry Pi 3 next to Homebridge.

> **Tested only on a Raspberry Pi 3 Model B (1 GB RAM) with Raspberry Pi OS Trixie and a 1024 × 600 touch screen.**
> That setup is the recommended minimum. Other Linux systems with a desktop should work, but are untested.
> If you run it somewhere else, feedback is welcome.

![Main screen](docs/main.png)

| Home (Homebridge) | OBS remote |
|---|---|
| ![Home](docs/home.png) | ![OBS](docs/obs.png) |
| **Settings on the screen** | **Move tiles** |
| ![Settings](docs/settings.png) | ![Edit layout](docs/edit.png) |

<sub>Screenshots use demo data. Open `www/index.html?demo` in a browser to try it without installing anything.</sub>

## Features

- **Clock**: digital or analog, optional seconds, night mode (dim red clock)
- **Weather**: current weather and a 5-day forecast from [Open-Meteo](https://open-meteo.com) (no account or API key)
- **Calendar**: week numbers and German public holidays; swipe to change months
- **Timer**, **system stats** of the device itself (temperature, CPU, RAM, storage)
- **PC stats** from a Windows PC running [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
- **Home**: switch lights, outlets and blinds through [Homebridge](https://homebridge.io). Pick and order your devices, set
  brightness with a large slider, and show a room temperature sensor below the weather.
- **OBS remote**: switch scenes, start or stop recording, toggle the replay buffer and save replays
  (obs-websocket, built into OBS 28+)
- **Layout**: tap two tiles to swap them, or drag one onto another; the large tile can go on the left or the right
- **Design**: 4 color schemes (incl. OLED black), accent colors, bold text, scaling 80–130 % (nothing gets cut off:
  a tile whose content would not fit is scaled up only as far as it fits)
- On-screen keyboard for all input fields; mouse support with a pointer that hides itself

## Requirements

- **Linux with a graphical desktop** and automatic login to the desktop, for example:
  - Raspberry Pi OS with desktop: **tested on Trixie**, Bookworm should work too
  - Debian, Ubuntu, Linux Mint, Fedora, Arch, openSUSE — untested; the installer supports apt, dnf, pacman and zypper
- **Recommended minimum hardware:** Raspberry Pi 3 (1 GB RAM) or comparable
- Python 3 with PyGObject, GTK 3 and WebKit2GTK 4.1 (installed by the installer)
- Internet access (weather and package installation)
- A touch screen, **1024 × 600 or larger recommended**. The layout scales automatically to any resolution
  (e.g. 1280 × 800, 1920 × 1080); the scaling option makes everything a bit bigger or smaller on top.
- On a Raspberry Pi: a good power supply (5 V / 2.5–3 A). Under-voltage makes everything slow.

Windows and macOS are not supported: the local server reads system values from `/proc` and the full-screen browser
uses WebKitGTK.

## Install

On the device (via SSH or a terminal):

```bash
git clone https://github.com/Backofenkartoffell/smart-display-hub.git
bash smart-display-hub/install.sh
sudo reboot
```

Without git, download the ZIP from GitHub, copy the folder to the device and run `bash install.sh` inside it.

The installer:

1. installs Python GObject, WebKit2GTK 4.1 and an emoji font with your package manager
2. copies the files to `~/dashboard`
3. adds an autostart entry (`~/.config/autostart`, works with most desktops)
4. turns off screen blanking (Raspberry Pi OS and GNOME; on other desktops do it in the settings)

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
| 🕒 Time    | System time, time zone, automatic time on/off, get time from the internet, set manually |
| 🌐 Network | Home network access on/off, pair devices (QR code / PIN), view only or control       |
| 🔄 Update  | Check for and install updates, create and restore backups                             |

All settings are stored in `~/dashboard/settings.json` with permissions 600. Passwords stay on the device and are never
sent to the page. For OBS, the local server computes the login hash itself.

### Time

**⚙ → 🕒 Time** shows the system time and time zone. If the time is wrong you can switch the automatic (internet)
time on, take the time once from a web server (helps when time servers are blocked), set date and time by hand, or
change the time zone (search, or one tap for the weather location's zone). Changing the time uses `timedatectl` and
needs admin rights without a password prompt; this is the default on Raspberry Pi OS. On other systems allow it e.g. with
a sudoers rule for `timedatectl`, otherwise the page shows a hint.

### Home network access

Off by default. Under **⚙ → 🌐 Network** the dashboard can be made available to phones, tablets and PCs in your home
network at its own port (default `http://<device-IP>:8091`). It never shares a port with other web interfaces on the
device (Homebridge, OBS …): well-known ports are refused, and if the port is already taken the dashboard does not start
there and says so.

- **Pairing**: tap **📱 Pair device** and scan the QR code with the phone camera, or open the address and type the 6-digit
  PIN. A PIN is valid for 5 minutes and one device, 5 wrong tries lock it for a minute. The browser keeps the pairing for a
  year (HttpOnly cookie); only a hash of it is stored on the device (`lan_pairs.json`). **Remove all** logs every device out.
- **View only** (default) or **Allow** switching devices and OBS from paired devices.
- **Phones** get their own view automatically: widgets stacked for scrolling. Under **☰ View** each phone chooses which
  widgets it shows, their order and its own design; OBS stays a separate page. `?mobile` / `?desktop` force a view.
- Settings, updates, backups and time can never be changed from the network – only on the device itself.
- Plain HTTP: meant for your own home network, not for the internet. Don't forward the port on your router.

### Updates and backups

Versions are named **year.number** – 26.1 is the first release of 2026, 26.2 the second, a bug fix becomes 26.2.1.
The installed version is in `VERSION` and shown under ⚙ → Help; what changed is in [CHANGELOG.md](CHANGELOG.md) and on the
[releases page](https://github.com/Backofenkartoffell/smart-display-hub/releases).

Under **⚙ → 🔄 Update** the dashboard checks GitHub for a newer release (automatically once a day, can be turned off;
a dot on ⚙ shows when one is available) and shows its changes. **Update** downloads it and replaces only the program files, your
settings stay. Before every update a backup is made automatically.

A backup contains the program files, `settings.json` (including passwords) and the design/tile layout. Backups are stored
on the device in `~/dashboard/backups` (readable only by your user); the last 5 are kept. **Restore** brings everything back
and restarts the dashboard. New system packages are not installed by an update.

Forks: set your own repository in `updater.py` (`REPO = "user/repo"`) and publish releases with tags like `v26.1`;
the repository must contain a `VERSION` file with the same number. Only published releases count – pushes to `main` and
pre-releases are not offered as updates.

### Windows PC (OBS and PC stats)

- **OBS**: Tools → WebSocket Server Settings → enable the server. The password is under *Show Connect Info*.
- **LibreHardwareMonitor**: Options → Remote Web Server → Run.
- **Firewall**: allow TCP 4455 (OBS) and 8085 (LibreHardwareMonitor) only from the dashboard device. Run this in PowerShell as administrator:

  ```powershell
  New-NetFirewallRule -DisplayName "Smart Display Hub" -Direction Inbound -Protocol TCP -LocalPort 4455,8085 -RemoteAddress <DASHBOARD-IP> -Action Allow -Profile Private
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
| `updater.py`     | update check and installation from GitHub releases                   |
| `VERSION`        | installed version number (e.g. 26.1)                                 |
| `backup.py`      | create, list and restore backups                                     |
| `timeset.py`     | system time and time zone (timedatectl)                              |
| `lanauth.py`     | pairing for home network access (PIN, cookie)                        |
| `www/index.html` | the whole interface (HTML/CSS/JS, no build step)                     |

### Larger screens

The dashboard is designed for 1024 × 600 and scales up automatically, here at 1920 × 1080:

![1920 × 1080](docs/res-1920x1080.png)

## Tips

- Always shut the device down before you unplug it (`sudo shutdown now`), or settings and Wi-Fi credentials can get lost.
- The server only listens on `127.0.0.1`, so other devices on the network can't reach it.

## License

MIT, see [LICENSE](LICENSE).
