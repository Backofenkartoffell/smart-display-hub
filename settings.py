"""Einstellungen des Dashboards in settings.json (neben dieser Datei, chmod 600).

Die Datei wird ueber die Einstellungsseite des Dashboards geschrieben.
Passwoerter werden nie an die Webseite zurueckgegeben (nur "gesetzt: ja/nein")."""
import copy
import json
import os
import re
import threading

DIR = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(DIR, "settings.json")

DEFAULTS = {
    # Wetter-Ort (Open-Meteo, kein API-Key noetig)
    "place": {"name": "Berlin", "lat": 52.52, "lon": 13.405},
    # Homebridge UI (homebridge-config-ui-x)
    "homebridge": {"url": "http://127.0.0.1:8581", "username": "", "password": ""},
    "homeDevices": [],          # leer = alle Geraete zeigen
    "homeClimate": "",          # Sensor fuer "Zuhause"-Temperatur unter dem Wetter
    # OBS WebSocket (OBS 28+)
    "obs": {"host": "", "port": 4455, "password": ""},
    "obsScenes": [],            # Szenen auf der OBS-Seite (leer = alle)
    # Windows-PC mit LibreHardwareMonitor (Remote Web Server)
    "pc": {"host": "", "port": 8085},
    # Einmal am Tag bei GitHub nach einer neuen Version schauen (nur Hinweis, installiert nichts)
    "updateCheck": True,
    # Zugriff aus dem Heimnetz (http://<IP>:port). Standard aus. control = Geraete schalten / OBS steuern erlaubt.
    "lan": {"on": False, "port": 8091, "control": False},
}
# Ports, die das Dashboard im Heimnetz nie benutzt: eigener lokaler Server, Homebridge-UI, Homebridge-Bridge,
# OBS WebSocket, LibreHardwareMonitor, Home Assistant, Node-RED, Pi-hole/Proxy-Klassiker
RESERVED_PORTS = {8080, 8581, 51826, 4455, 8085, 8123, 1880, 8443, 3000, 5000, 9000}
SECRETS = (("homebridge", "password"), ("obs", "password"))

_lock = threading.Lock()
_data = None
version = 0          # steigt bei jeder Aenderung (z.B. fuer neuen Homebridge-Login)


def _merge(base, patch):
    for k, v in patch.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        elif k in base:
            base[k] = v
    return base


def _migrate():
    """Uebernimmt Werte aus den alten Dateien (config.js, homebridge.json, obs.json)."""
    d = copy.deepcopy(DEFAULTS)
    try:
        js = open(os.path.join(DIR, "www", "config.js"), encoding="utf-8").read()
        m = re.search(r'ortName:\s*"([^"]*)"', js)
        if m:
            d["place"]["name"] = m.group(1)
        for k in ("lat", "lon"):
            m = re.search(k + r":\s*(-?[\d.]+)", js)
            if m:
                d["place"][k] = float(m.group(1))
        m = re.search(r"homeDevices:\s*\[([^\]]*)\]", js)
        if m:
            d["homeDevices"] = re.findall(r'"([^"]+)"', m.group(1))
        m = re.search(r'homeClimate:\s*"([^"]*)"', js)
        if m:
            d["homeClimate"] = m.group(1)
    except OSError:
        pass
    for name, key in (("homebridge.json", "homebridge"), ("obs.json", "obs")):
        try:
            with open(os.path.join(DIR, name)) as f:
                _merge(d[key], json.load(f))
        except (OSError, ValueError):
            pass
    return d


def _write(d):
    tmp = FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, FILE)


def get():
    global _data
    with _lock:
        if _data is None:
            try:
                with open(FILE, encoding="utf-8") as f:
                    _data = _merge(copy.deepcopy(DEFAULTS), json.load(f))
            except (OSError, ValueError):
                _data = _migrate()
                _write(_data)
        return _data


def public():
    """Einstellungen ohne Passwoerter (fuer die Webseite)."""
    d = copy.deepcopy(get())
    for sec, key in SECRETS:
        d[sec][key + "Set"] = bool(d[sec].pop(key))
    return d


def update(patch):
    """Aendert Einstellungen. Leeres Passwortfeld = Passwort bleibt unveraendert."""
    global version
    cur = get()
    with _lock:
        new = copy.deepcopy(cur)
        for sec, key in SECRETS:
            p = patch.get(sec)
            if isinstance(p, dict):
                p.pop(key + "Set", None)
                if p.get("clear" + key.title()):
                    p[key] = ""
                elif not p.get(key):
                    p.pop(key, None)
                p.pop("clear" + key.title(), None)
        _merge(new, patch)
        # Typen absichern
        new["place"]["lat"] = float(new["place"]["lat"])
        new["place"]["lon"] = float(new["place"]["lon"])
        new["obs"]["port"] = int(new["obs"]["port"] or 4455)
        new["pc"]["port"] = int(new["pc"]["port"] or 8085)
        new["homeDevices"] = [str(x) for x in new["homeDevices"]]
        new["obsScenes"] = [str(x) for x in new["obsScenes"]]
        new["updateCheck"] = bool(new["updateCheck"])
        new["lan"]["on"] = bool(new["lan"]["on"])
        new["lan"]["control"] = bool(new["lan"]["control"])
        port = int(new["lan"]["port"] or 8091)
        if not (1024 <= port <= 65535) or port in RESERVED_PORTS:
            raise ValueError("bad port")
        new["lan"]["port"] = port
        _write(new)
        cur.clear()
        cur.update(new)
        version += 1
    return public()


def config_js(remote=False):
    """Werte fuer die Oberflaeche als window.DASH_CONFIG. remote = Aufruf aus dem Heimnetz."""
    d = get()
    cfg = {"remote": remote, "control": (not remote) or d["lan"]["control"],
           "ortName": d["place"]["name"], "lat": d["place"]["lat"], "lon": d["place"]["lon"],
           "homeDevices": d["homeDevices"], "homeClimate": d["homeClimate"], "obsScenes": d["obsScenes"], "updateCheck": d["updateCheck"]}
    return "window.DASH_CONFIG = " + json.dumps(cfg, ensure_ascii=False) + ";\n"
