#!/usr/bin/env python3
"""Kleiner lokaler Server fuer den Smart Display Hub.
Liefert die Webseite aus ./www und Systemwerte unter /api/stats.

Der Hauptserver hoert nur auf 127.0.0.1:8080 (der Kiosk-Browser). Optional (Einstellungen -> Netzwerk, Standard aus)
laeuft ein zweiter Server auf einem eigenen Port im Heimnetz. Der liefert nur die Anzeige: Einstellungen, Updates,
Backups und Uhrzeit sind von dort nie erreichbar; Geraete schalten und OBS nur, wenn ausdruecklich erlaubt."""
import base64
import hashlib
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from http.cookies import SimpleCookie, CookieError
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import hb
import backup
import lanauth
import settings
import timeset
import updater

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "www")
PORT = 8080
_last_cpu = None

# Windows-PC mit LibreHardwareMonitor (Optionen -> Remote Web Server), Adresse aus settings.json
_pc_cache = {"t": 0, "data": None, "ver": -1}


def pc_url():
    pc = settings.get()["pc"]
    return f"http://{pc['host']}:{pc['port']}/data.json" if pc["host"] else None


def _num(s):
    """'12,5 %' / '45.0 °C' / '7.9 GB' -> float"""
    m = re.search(r"-?\d+(?:[.,]\d+)?", s or "")
    return float(m.group().replace(",", ".")) if m else None


def pc_stats():
    now = time.time()
    if now - _pc_cache["t"] < 2 and _pc_cache["data"] and _pc_cache["ver"] == settings.version:
        return _pc_cache["data"]
    url = pc_url()
    if not url:
        return {"online": False, "unset": True}
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            tree = json.load(r)
    except Exception:
        return {"online": False}

    # Baum flach machen: (Name des Geraets, Sensor). Die SensorId beginnt mit dem
    # Geraet, z.B. /amdcpu/0/load/0, /ram/data/0, /gpu-nvidia/0/temperature/0
    sensors = []

    def walk(node, hw_name=None, depth=0):
        if node.get("SensorId"):
            sensors.append((hw_name, node))
            return
        if depth == 2:                       # Ebene 2 = Hardware (Ebene 1 = Computername)
            hw_name = node.get("Text")
        for k in node.get("Children") or []:
            walk(k, hw_name, depth + 1)
    walk(tree)

    def find(hw_pat, typ, names=None):
        cands = [(hw, n) for hw, n in sensors
                 if re.match(hw_pat, n.get("SensorId", "")) and n.get("Type") == typ]
        for name in (names or [None]):          # Namen in Prioritaets-Reihenfolge
            for hw, n in cands:
                if name is None or name.lower() in (n.get("Text") or "").lower():
                    return hw, _num(n.get("Value"))
        return None, None

    CPU, RAM, GPU = r"/\w*cpu/", r"/(ram|memory)/", r"/gpu"
    cpu_name, cpu_load = find(CPU, "Load", ["CPU Total"])
    _, cpu_temp = find(CPU, "Temperature", ["Package", "Tctl", "Tdie", "Core Average", "Core Max"])
    if cpu_temp is None:
        _, cpu_temp = find(CPU, "Temperature")
    _, ram_load = find(RAM, "Load", ["Memory"])
    _, ram_used = find(RAM, "Data", ["Memory Used", "Used Memory"])
    _, ram_free = find(RAM, "Data", ["Memory Available", "Available Memory"])
    gpu_name, gpu_load = find(GPU, "Load", ["GPU Core", "D3D 3D"])
    _, gpu_temp = find(GPU, "Temperature", ["GPU Core", "GPU Hot Spot"])
    _, vram_used = find(GPU, "SmallData", ["GPU Memory Used", "D3D Dedicated Memory Used"])
    _, vram_total = find(GPU, "SmallData", ["GPU Memory Total"])

    data = {
        "online": True,
        "cpu": {"name": cpu_name, "load": cpu_load, "temp": cpu_temp},
        "ram": {"load": ram_load, "used": ram_used,
                "total": (ram_used + ram_free) if ram_used is not None and ram_free is not None else None},
        "gpu": {"name": gpu_name, "load": gpu_load, "temp": gpu_temp,
                "vram_used": vram_used, "vram_total": vram_total},
    }
    _pc_cache.update(t=now, data=data, ver=settings.version)
    return data


# OBS WebSocket (OBS 28+): Adresse + Passwort aus settings.json.
# Das Passwort verlaesst diesen Server nie - die Seite bekommt nur den fertigen Auth-Hash.
def obs_conf():
    return settings.get()["obs"]


def obs_auth(challenge, salt):
    b64 = lambda b: base64.b64encode(b).decode()
    secret = b64(hashlib.sha256((obs_conf()["password"] + salt).encode()).digest())
    return b64(hashlib.sha256((secret + challenge).encode()).digest())


def cpu_percent():
    global _last_cpu
    with open("/proc/stat") as f:
        parts = [int(x) for x in f.readline().split()[1:]]
    idle, total = parts[3] + parts[4], sum(parts)
    pct = 0.0
    if _last_cpu:
        d_idle, d_total = idle - _last_cpu[0], total - _last_cpu[1]
        if d_total > 0:
            pct = 100.0 * (1 - d_idle / d_total)
    _last_cpu = (idle, total)
    return round(pct)


_model = None


def model():
    """Geraetename fuer die Anzeige: Raspberry-Pi-Modell, sonst PC-Modell, sonst Hostname."""
    global _model
    if _model is None:
        _model = ""
        for path in ("/proc/device-tree/model", "/sys/class/dmi/id/product_name"):
            try:
                with open(path) as f:
                    _model = f.read().strip("\x00 \n")
            except OSError:
                continue
            if _model and "to be filled" not in _model.lower():
                break
            _model = ""
        if not _model:
            import socket
            _model = socket.gethostname()
        _model = re.sub(r"\s+Rev\s+\S+$", "", _model)[:32]
    return _model


def stats():
    temp = None
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            temp = round(int(f.read()) / 1000, 1)
    except OSError:
        pass
    mem = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            mem[k] = int(v.split()[0])
    used = mem["MemTotal"] - mem["MemAvailable"]
    du = shutil.disk_usage("/")
    with open("/proc/uptime") as f:
        uptime = int(float(f.read().split()[0]))
    return {
        "temp": temp,
        "cpu": cpu_percent(),
        "ram": round(100 * used / mem["MemTotal"]),
        "disk": round(100 * du.used / du.total),
        "uptime": uptime,
        "model": model(),
        "time": int(time.time()),
    }


class Handler(SimpleHTTPRequestHandler):
    remote = False

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/stats"):
            return self._json(stats())
        if self.path.startswith("/api/pc"):
            return self._json(pc_stats())
        if self.path.startswith("/api/hb"):
            return self._json(hb.accessories())
        if self.path.startswith("/api/obs/info"):
            c = obs_conf()
            return self._json({"host": c["host"], "port": c["port"], "password": bool(c["password"])})
        if self.path.startswith("/api/settings"):
            return self._json(settings.public())
        if self.path.startswith("/api/lan"):
            return self._json(lan_status())
        if self.path.startswith("/api/backup"):
            return self._json({"backups": backup.list_backups(), "keep": backup.KEEP})
        if self.path.startswith("/api/time/zones"):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q", [""])[0].lower().replace(" ", "_")
            try:
                zones = [z for z in timeset.timezones() if q in z.lower()] if q else []
            except timeset.TimeError:
                zones = []
            return self._json({"zones": zones[:40]})
        if self.path.startswith("/api/time"):
            return self._json(timeset.status())
        if self.path.startswith("/api/update/installed"):
            return self._json(updater.installed())
        if self.path.startswith("/api/update"):
            return self._json(updater.check(max_age=0 if "force" in self.path else 600))
        if self.path.startswith("/config.js"):
            body = settings.config_js(self.remote).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        super().do_GET()

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def do_POST(self):
        if self.path.startswith("/api/settings"):
            try:
                r = settings.update(self._body())
            except Exception:
                return self._json({"error": "bad"}, 400)
            lan_sync()
            return self._json(r)
        if self.path.startswith("/api/lan/pair"):
            lanauth.start() if self._body().get("on") else lanauth.stop()
            return self._json(lan_status())
        if self.path.startswith("/api/lan/unpair"):
            lanauth.clear()
            return self._json(lan_status())
        if self.path.startswith("/api/update/apply"):
            try:
                d = self._body()
                r = updater.apply(str(d.get("version", "")), d.get("ui"))
            except updater.UpdateError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            except Exception as e:
                return self._json({"ok": False, "error": type(e).__name__}, 502)
            self._json(r)
            updater.restart_later(r["browser"])
            return None
        if self.path.startswith("/api/backup/create"):
            try:
                return self._json({"ok": True, "id": backup.create("manual", self._body().get("ui"))})
            except Exception as e:
                return self._json({"ok": False, "error": type(e).__name__}, 500)
        if self.path.startswith("/api/backup/restore"):
            try:
                r = backup.restore(self._body().get("id"))
            except ValueError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            except Exception as e:
                return self._json({"ok": False, "error": type(e).__name__}, 500)
            self._json(r)
            updater.restart_later(r["browser"])
            return None
        if self.path.startswith("/api/restart"):
            # z. B. nach Zeitzonen-Wechsel: Server und Browser uebernehmen die neue Zeitzone erst nach Neustart
            self._json({"ok": True})
            updater.restart_later(True)
            return None
        if self.path.startswith("/api/time"):
            try:
                d = self._body()
                a = d.get("action")
                if a == "ntp":
                    timeset.set_ntp(bool(d.get("on")))
                elif a == "tz":
                    timeset.set_timezone(str(d.get("name", "")))
                elif a == "set":
                    timeset.set_local(d.get("y"), d.get("mo"), d.get("d"), d.get("h"), d.get("mi"))
                elif a == "web":
                    timeset.sync_web()
                else:
                    return self._json({"ok": False, "error": "bad"}, 400)
            except timeset.TimeError as e:
                return self._json({"ok": False, "error": str(e)}, 400)
            except (ValueError, TypeError):
                return self._json({"ok": False, "error": "badtime"}, 400)
            return self._json(timeset.status())
        if self.path.startswith("/api/test/hb"):
            return self._json(hb.accessories(max_age=0))
        if self.path.startswith("/api/test/pc"):
            d = pc_stats()
            return self._json({"ok": d.get("online", False), "unset": d.get("unset", False),
                               "cpu": (d.get("cpu") or {}).get("name")})
        if self.path.startswith("/api/obs/auth"):
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(n) or b"{}")
                return self._json({"auth": obs_auth(str(d["challenge"]), str(d["salt"]))})
            except Exception:
                return self._json({"error": "bad"}, 400)
        if self.path.startswith("/api/hb/set"):
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(n) or b"{}")
                hb.set_value(str(d["id"]), str(d["char"]), d["value"])
                return self._json({"ok": True})
            except hb.HBError as e:
                return self._json({"ok": False, "error": str(e)}, 502)
            except Exception:
                return self._json({"ok": False, "error": "bad"}, 400)
        self.send_error(404)


# ---------- Zugriff aus dem Heimnetz ----------
LAN_PAGES = {"/", "/index.html"}
LAN_GET = {"/api/stats", "/api/pc", "/api/hb"}
LAN_CONTROL_GET = {"/api/obs/info"}
LAN_CONTROL_POST = {"/api/hb/set", "/api/obs/auth"}
LAN_SUFFIXES = ("local", "lan", "home", "home.arpa", "fritz.box", "localdomain", "speedport.ip")


PAIR_TXT = {
    "de": {"title": "Gerät koppeln", "lead": "Auf dem Dashboard <b>⚙ → 🌐 Netzwerk → 📱 Gerät koppeln</b> antippen und den QR-Code scannen oder den PIN hier eingeben.",
           "btn": "Koppeln", "closed": "Kein Kopplungsfenster offen oder abgelaufen – am Dashboard „Gerät koppeln“ antippen.",
           "locked": "Zu viele falsche Versuche – bitte eine Minute warten.", "wrong": "Falscher PIN."},
    "en": {"title": "Pair device", "lead": "On the dashboard tap <b>⚙ → 🌐 Network → 📱 Pair device</b> and scan the QR code or enter the PIN here.",
           "btn": "Pair", "closed": "No pairing window open or it expired – tap “Pair device” on the dashboard.",
           "locked": "Too many wrong attempts – please wait a minute.", "wrong": "Wrong PIN."},
}


class LanHandler(Handler):
    """Zugriff aus dem Heimnetz: nur gekoppelte Geraete, nur Anzeige (+ optional Steuerung). Alles andere: 403."""
    remote = True

    def _host_ok(self):
        # Schutz gegen DNS-Rebinding: nur Aufrufe ueber IP-Adresse oder den eigenen Rechnernamen
        h = (self.headers.get("Host") or "").strip().lower()
        h = h[1:h.find("]")] if h.startswith("[") else h.split(":")[0]
        try:
            ipaddress.ip_address(h)
            return True
        except ValueError:
            pass
        name = socket.gethostname().lower()
        return h == name or any(h == f"{name}.{s}" for s in LAN_SUFFIXES)

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        return not origin or urllib.parse.urlparse(origin).netloc.lower() == (self.headers.get("Host") or "").lower()

    def _paired(self):
        c = SimpleCookie()
        try:
            c.load(self.headers.get("Cookie") or "")
        except CookieError:
            return False
        m = c.get(lanauth.COOKIE)
        return bool(m) and lanauth.valid(m.value)

    def _pair_page(self, err=""):
        lang = "de" if (self.headers.get("Accept-Language") or "").lower().startswith("de") else "en"
        t = PAIR_TXT[lang]
        msg = f'<p class="err">{t[err]}</p>' if err else ""
        body = f"""<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Smart Display Hub – {t['title']}</title>
<style>body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f1218;color:#e8ecf2;
font:17px system-ui,sans-serif}}main{{max-width:360px;padding:24px;text-align:center}}h1{{font-size:24px}}
p{{color:#9aa4b2;line-height:1.45}}b{{color:#e8ecf2}}input{{width:100%;box-sizing:border-box;font-size:32px;letter-spacing:8px;
text-align:center;padding:12px;border-radius:12px;border:2px solid #2b3340;background:#171c24;color:#fff}}
button{{margin-top:14px;width:100%;font-size:20px;padding:14px;border:0;border-radius:12px;background:#4ea1ff;color:#08111f;font-weight:600}}
.err{{color:#ff8a8a}}</style></head><body><main><h1>📱 {t['title']}</h1><p>{t['lead']}</p>{msg}
<form method="post" action="/pair"><input name="pin" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="[0-9]{{6}}" required autofocus placeholder="••••••">
<button>{t['btn']}</button></form></main></body></html>""".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _pair(self, pin):
        token, err = lanauth.try_pin(pin, self.headers.get("User-Agent", ""))
        if not token:
            return self._pair_page(err)
        self.send_response(303)
        self.send_header("Set-Cookie", f"{lanauth.COOKIE}={token}; Max-Age={lanauth.COOKIE_AGE}; Path=/; HttpOnly; SameSite=Lax")
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if not self._host_ok():
            return self.send_error(403)
        u = urllib.parse.urlparse(self.path)
        path = u.path
        if path == "/pair":                        # Link aus dem QR-Code: /pair?pin=123456
            pin = urllib.parse.parse_qs(u.query).get("pin", [""])[0]
            return self._pair(pin) if pin else self._pair_page()
        if not self._paired():
            return self._pair_page() if path in LAN_PAGES else self.send_error(401)
        if path in LAN_PAGES:
            self.path = "/index.html"
        elif path == "/config.js" or path in LAN_GET or (path in LAN_CONTROL_GET and settings.get()["lan"]["control"]):
            self.path = path
        else:
            return self.send_error(403)
        return super().do_GET()

    def do_POST(self):
        if not self._host_ok() or not self._origin_ok():
            return self.send_error(403)            # fremde Webseite im Browser eines Heimnetz-Geraets
        path = urllib.parse.urlparse(self.path).path
        if path == "/pair":
            n = min(int(self.headers.get("Content-Length", 0) or 0), 200)
            pin = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace")).get("pin", [""])[0]
            return self._pair(pin)
        if not self._paired() or not settings.get()["lan"]["control"]:
            return self.send_error(403)
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self.send_error(403)
        if path not in LAN_CONTROL_POST:
            return self.send_error(403)
        self.path = path
        return super().do_POST()


_lan = {"srv": None, "port": None, "error": ""}
_lan_lock = threading.Lock()


def _port_busy(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def lan_sync():
    """Heimnetz-Server passend zu den Einstellungen starten / stoppen / Port wechseln."""
    c = settings.get()["lan"]
    want = c["port"] if c["on"] else None
    if not want:
        lanauth.stop()
    with _lan_lock:
        if _lan["srv"] and _lan["port"] != want:
            _lan["srv"].shutdown()
            _lan["srv"].server_close()
            _lan.update(srv=None, port=None)
        _lan["error"] = ""
        if want and not _lan["srv"]:
            if _port_busy(want):                   # anderer Dienst (z. B. eine andere Web-Oberflaeche) -> nicht anfassen
                _lan["error"] = "busy"
                return
            try:
                srv = ThreadingHTTPServer(("0.0.0.0", want), LanHandler)
            except OSError:
                _lan["error"] = "busy"
                return
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            _lan.update(srv=srv, port=want)


def lan_ips():
    ips = []
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=3).stdout.split()
        ips = [x for x in out if ":" not in x and not x.startswith("127.")]
    except (OSError, subprocess.SubprocessError):
        pass
    if not ips:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))            # schickt nichts, ermittelt nur die eigene Adresse
                ips = [s.getsockname()[0]]
        except OSError:
            pass
    return ips


def lan_status():
    c = settings.get()["lan"]
    return {"on": c["on"], "port": c["port"], "control": c["control"], "running": bool(_lan["srv"]),
            "error": _lan["error"], "ips": lan_ips(), "host": socket.gethostname(), "pair": lanauth.status()}


if __name__ == "__main__":
    main = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    lan_sync()
    main.serve_forever()
