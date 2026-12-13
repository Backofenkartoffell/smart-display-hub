"""Kopplung fuer den Zugriff aus dem Heimnetz.

Am Dashboard selbst wird ein Kopplungsfenster geoeffnet (5 Minuten, ein Geraet). Es zeigt einen 6-stelligen PIN
(auch im QR-Code). Wer den PIN richtig eingibt, bekommt ein zufaelliges Cookie; gespeichert wird davon nur der
SHA-256-Hash in lan_pairs.json (nur fuer den eigenen Benutzer lesbar). 5 falsche Versuche = 1 Minute Sperre.
"""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

DIR = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(DIR, "lan_pairs.json")
COOKIE = "sdh_lan"
COOKIE_AGE = 365 * 86400
PAIR_SECONDS = 300
MAX_DEVICES = 20
MAX_FAILS = 5
LOCK_SECONDS = 60

_lock = threading.Lock()
_pair = {"pin": None, "until": 0.0, "done": 0.0}
_fails = {"n": 0, "until": 0.0}
_list = None


def _h(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _load():
    global _list
    if _list is None:
        try:
            with open(FILE, encoding="utf-8") as f:
                _list = [x for x in json.load(f) if isinstance(x, dict) and isinstance(x.get("h"), str)]
        except (OSError, ValueError):
            _list = []
    return _list


def _save(lst):
    global _list
    tmp = FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(lst, f)
    os.replace(tmp, FILE)
    try:
        os.chmod(FILE, 0o600)
    except OSError:
        pass
    _list = lst


def start():
    """Neues Kopplungsfenster mit frischem PIN."""
    with _lock:
        _pair.update(pin=f"{secrets.randbelow(10 ** 6):06d}", until=time.time() + PAIR_SECONDS, done=0.0)
        _fails.update(n=0, until=0.0)


def stop():
    with _lock:
        _pair.update(pin=None, until=0.0)


def status():
    now = time.time()
    active = bool(_pair["pin"]) and now < _pair["until"]
    return {"active": active, "pin": _pair["pin"] if active else "", "left": int(_pair["until"] - now) if active else 0,
            "justPaired": now - _pair["done"] < 10, "devices": len(_load())}


def try_pin(pin, ua=""):
    """Gibt (token, fehler) zurueck. fehler: closed | locked | wrong."""
    pin = "".join(ch for ch in str(pin or "") if ch.isdigit())
    with _lock:
        now = time.time()
        if not _pair["pin"] or now > _pair["until"]:
            return None, "closed"
        if now < _fails["until"]:
            return None, "locked"
        if not hmac.compare_digest(pin.encode(), _pair["pin"].encode()):
            _fails["n"] += 1
            if _fails["n"] >= MAX_FAILS:
                _fails.update(n=0, until=now + LOCK_SECONDS)
                return None, "locked"
            return None, "wrong"
        token = secrets.token_urlsafe(32)
        lst = _load() + [{"h": _h(token), "t": int(now), "ua": str(ua)[:80]}]
        _save(lst[-MAX_DEVICES:])
        _pair.update(pin=None, until=0.0, done=now)     # ein PIN = ein Geraet
        return token, ""


def valid(token):
    if not token or len(token) > 100:
        return False
    h = _h(token)
    return any(hmac.compare_digest(h, x["h"]) for x in _load())


def clear():
    with _lock:
        _save([])
