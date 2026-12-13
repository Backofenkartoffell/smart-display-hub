"""Anbindung an die Homebridge UI (homebridge-config-ui-x).

Adresse und Zugangsdaten kommen aus settings.json (Einstellungsseite -> Zuhause)."""
import json
import os
import threading
import time
import urllib.error
import urllib.request

import settings

# Geraetetypen, die als Kachel erscheinen (Kameras, Alarmanlagen, Schloesser bewusst nicht)
CONTROL = {"Lightbulb", "Switch", "Outlet", "Fan", "Fanv2", "WindowCovering", "Window", "Door"}
SENSOR = {"TemperatureSensor", "HumiditySensor"}

_lock = threading.Lock()
_token = {"value": None, "exp": 0, "ver": -1}
_cache = {"t": 0, "data": None}


class HBError(Exception):
    pass


def _ui():
    return settings.get()["homebridge"]["url"].rstrip("/")


def _login():
    cred = settings.get()["homebridge"]
    if not cred["username"] or not cred["password"]:
        raise HBError("nocred")
    _token["ver"] = settings.version
    req = urllib.request.Request(_ui() + "/api/auth/login", method="POST",
                                 data=json.dumps({"username": cred["username"],
                                                  "password": cred["password"]}).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        raise HBError("login" if e.code in (401, 403) else f"http{e.code}")
    except Exception:
        raise HBError("offline")
    _token["value"] = d["access_token"]
    _token["exp"] = time.time() + int(d.get("expires_in", 3600)) - 60


def _call(path, method="GET", body=None, retry=True):
    with _lock:
        if not _token["value"] or time.time() > _token["exp"] or _token["ver"] != settings.version:
            _login()
        tok = _token["value"]
    req = urllib.request.Request(_ui() + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + tok,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if e.code == 401 and retry:
            _token["value"] = None
            return _call(path, method, body, retry=False)
        raise HBError(f"http{e.code}")
    except HBError:
        raise
    except Exception:
        raise HBError("offline")


def _simplify(acc):
    t = acc.get("type")
    vals = acc.get("values") or {}
    chars = {c.get("type"): c for c in acc.get("serviceCharacteristics") or []}
    item = {
        "id": acc.get("uniqueId"),
        "name": acc.get("serviceName") or acc.get("accessoryInformation", {}).get("Name"),
        "type": t,
        "room": None,
    }
    if t in CONTROL:
        if "On" in vals:
            item["on"] = bool(vals["On"])
        if "Active" in vals and "On" not in vals:
            item["on"] = bool(vals["Active"])
            item["onChar"] = "Active"
        if "Brightness" in vals and chars.get("Brightness", {}).get("canWrite", True):
            item["brightness"] = vals["Brightness"]
        if "CurrentPosition" in vals:
            item["position"] = vals["CurrentPosition"]
            item["target"] = vals.get("TargetPosition", vals["CurrentPosition"])
    elif t == "TemperatureSensor":
        item["temp"] = vals.get("CurrentTemperature")
    elif t == "HumiditySensor":
        item["humidity"] = vals.get("CurrentRelativeHumidity")
    return item


def _is_security(acc):
    """Schalter von Kamera-/Alarm-Plugins (z.B. Blink scharf schalten) nicht aufs Display.
    Deren Sensoren (Temperatur) bleiben erlaubt."""
    if acc.get("type") in SENSOR:
        return False
    info = acc.get("accessoryInformation") or {}
    text = " ".join(str(x) for x in (info.get("Manufacturer"), info.get("Model"),
                                     acc.get("serviceName"), (acc.get("instance") or {}).get("name"))).lower()
    return any(w in text for w in ("blink", "camera", "kamera", "alarm", "security"))


_SUFFIXES = (" temperature sensor", " humidity sensor", " temperature", " humidity",
             " temperatursensor", " feuchtigkeitssensor")


def _base(name):
    n = (name or "").strip()
    for s in _SUFFIXES:
        if n.lower().endswith(s):
            return n[: -len(s)].strip()
    return n


def _merge_sensors(items):
    """Temperatur + Luftfeuchte desselben Geraets zu einer Kachel zusammenfassen."""
    out, by_name = [], {}
    for it in items:
        if it["type"] not in SENSOR:
            out.append(it)
            continue
        base = _base(it["name"])
        if base.lower().startswith("blink "):
            base = base[6:].strip()
        s = by_name.get(base)
        if s is None:
            s = by_name[base] = {"id": it["id"], "name": base, "type": "Climate", "room": it["room"]}
            out.append(s)
        if "temp" in it:
            s["temp"] = it["temp"]
        if "humidity" in it:
            s["humidity"] = it["humidity"]
    return out


def accessories(max_age=3):
    now = time.time()
    if _cache["data"] is not None and now - _cache["t"] < max_age and _cache.get("ver") == settings.version:
        return _cache["data"]
    _cache["ver"] = settings.version
    try:
        raw = _call("/api/accessories")
    except HBError as e:
        return {"ok": False, "error": str(e)}
    items = [_simplify(a) for a in raw if a.get("type") in CONTROL | SENSOR and not _is_security(a)]
    items = _merge_sensors(items)
    # Raum-Zuordnung aus dem Layout der Homebridge UI uebernehmen (falls vorhanden)
    try:
        for room in _call("/api/accessories/layout") or []:
            ids = {s.get("uniqueId") for s in room.get("services") or []}
            for it in items:
                if it["id"] in ids:
                    it["room"] = room.get("name")
    except HBError:
        pass
    data = {"ok": True, "items": items}
    _cache.update(t=now, data=data)
    return data


def set_value(uid, char, value):
    if char not in ("On", "Active", "Brightness", "TargetPosition"):
        raise HBError("badchar")
    _call(f"/api/accessories/{uid}", "PUT", {"characteristicType": char, "value": value})
    _cache["t"] = 0  # naechster Abruf holt frische Werte
