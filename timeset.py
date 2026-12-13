"""Systemzeit und Zeitzone anzeigen und stellen (ueber timedatectl / systemd).

Zum Aendern braucht es Admin-Rechte: zuerst wird timedatectl direkt versucht (polkit), dann
"sudo -n timedatectl" (ohne Passwort, z. B. Standard bei Raspberry Pi OS). Geht beides nicht,
bekommt die Oberflaeche "noperm" und zeigt einen Hinweis.
"""
import email.utils
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

TIMEOUT = 15
_tz_cache = None


class TimeError(Exception):
    pass


def _run(args, admin=False):
    if not shutil.which("timedatectl"):
        raise TimeError("notimedatectl")
    cmds = [["timedatectl", *args]]
    if admin:
        cmds = [["timedatectl", "--no-ask-password", *args], ["sudo", "-n", "timedatectl", *args]]
    err = ""
    for cmd in cmds:
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as e:
            err = str(e)
            continue
        if p.returncode == 0:
            return p.stdout
        err = (p.stderr or p.stdout).strip()
    if admin and re.search(r"auth|permission|password|sudo|polkit|interactive", err, re.I):
        raise TimeError("noperm")
    raise TimeError(err[:200] or "failed")


def status():
    out = {"now": time.time(), "timezone": "", "ntp": None, "synced": None, "canNtp": None}
    try:
        for line in _run(["show", "-p", "Timezone", "-p", "NTP", "-p", "NTPSynchronized", "-p", "CanNTP"]).splitlines():
            k, _, v = line.partition("=")
            if k == "Timezone":
                out["timezone"] = v
            elif k in ("NTP", "NTPSynchronized", "CanNTP"):
                out[{"NTP": "ntp", "NTPSynchronized": "synced", "CanNTP": "canNtp"}[k]] = v == "yes"
        out["ok"] = True
    except TimeError as e:
        out.update(ok=False, error=str(e))
    return out


def timezones():
    global _tz_cache
    if _tz_cache is None:
        _tz_cache = [z for z in _run(["list-timezones"]).split() if z]
    return _tz_cache


def set_timezone(name):
    if name not in timezones():
        raise TimeError("badtz")
    _run(["set-timezone", name], admin=True)


def set_ntp(on):
    _run(["set-ntp", "true" if on else "false"], admin=True)


def _set_epoch(epoch):
    # set-time erwartet Ortszeit; Automatik vorher aus, sonst lehnt timedatectl ab
    st = status()
    if st.get("ntp"):
        set_ntp(False)
    time.tzset()
    _run(["set-time", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(epoch))], admin=True)


def set_local(y, mo, d, h, mi):
    vals = [int(x) for x in (y, mo, d, h, mi)]
    y, mo, d, h, mi = vals
    if not (2000 <= y <= 2099 and 1 <= mo <= 12 and 1 <= d <= 31 and 0 <= h <= 23 and 0 <= mi <= 59):
        raise TimeError("badtime")
    try:
        time.strptime(f"{y}-{mo}-{d}", "%Y-%m-%d")
    except ValueError:
        raise TimeError("badtime")
    st = status()
    if st.get("ntp"):
        set_ntp(False)
    _run(["set-time", f"{y:04d}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}:00"], admin=True)


def sync_web():
    """Zeit einmalig aus dem Date-Header eines Webservers uebernehmen (wenn NTP blockiert ist)."""
    last = None
    for url in ("https://api.open-meteo.com/", "https://www.google.com/", "https://github.com/"):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "smart-display-hub"})
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=8) as r:
                    date = r.headers.get("Date")
            except urllib.error.HTTPError as e:            # auch 404/405 liefern einen Date-Header
                date = e.headers.get("Date")
            if not date:
                continue
            epoch = email.utils.parsedate_to_datetime(date).timestamp() + (time.time() - t0) / 2
            _set_epoch(epoch)
            return epoch
        except TimeError:
            raise
        except Exception as e:
            last = e
    raise TimeError("offline" if last else "nodate")
