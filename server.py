#!/usr/bin/env python3
"""Kleiner lokaler Server fuer den Smart Display Hub.
Liefert die Webseite aus ./www und Systemwerte unter /api/stats."""
import base64
import hashlib
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import hb
import backup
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
            body = settings.config_js().encode()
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
                return self._json(settings.update(self._body()))
            except Exception:
                return self._json({"error": "bad"}, 400)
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


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
