"""Updates aus den GitHub-Releases des Projekts.

Versionen heissen Jahr.Nummer, z. B. 26.1 = erste Version 2026, 26.2 = zweite, 26.2.1 = Fehlerkorrektur.
Die installierte Version steht in der Datei VERSION. Ein Release auf GitHub heisst v26.2 (Tag) und enthaelt
im Text die Aenderungen.

- check(): fragt die Releases ab und vergleicht mit VERSION
- apply(): laedt genau dieses Release, prueft die Python-Dateien, legt ein Backup an und ersetzt nur
  Programmdateien. settings.json und alles andere bleibt unangetastet. Bei einem Fehler bleibt die alte Version.

Wer das Projekt forkt, traegt hier sein eigenes Repository ein.
"""
import io
import json
import os
import re
import shutil
import tarfile
import tempfile
import threading
import time
import urllib.request

import backup

REPO = "Backofenkartoffell/smart-display-hub"

DIR = os.path.dirname(os.path.abspath(__file__))
VERSION_FILE = os.path.join(DIR, "VERSION")
UA = {"User-Agent": "smart-display-hub-updater", "Accept": "application/vnd.github+json"}
MAX_SIZE = 30 * 1024 * 1024
EXEC = {"kiosk.sh", "install.sh", "uninstall.sh", "server.py", "browser.py"}
VER_RE = re.compile(r"^\d{2}\.\d{1,3}(\.\d{1,3})?$")

_lock = threading.Lock()
_cache = {"t": 0, "data": None, "releases": {}}


class UpdateError(Exception):
    pass


def vtuple(v):
    v = str(v or "").strip().lstrip("vV")
    return tuple(int(x) for x in v.split(".")) if VER_RE.match(v) else ()


def installed():
    try:
        with open(VERSION_FILE, encoding="utf-8") as f:
            v = f.read().strip()
        return {"version": v if vtuple(v) else ""}
    except OSError:
        return {"version": ""}


def _get_json(url, timeout=8):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def check(max_age=600):
    """Neueste veroeffentlichte Version + Aenderungen aller neueren Versionen."""
    now = time.time()
    if _cache["data"] and now - _cache["t"] < max_age:
        return _cache["data"]
    cur = installed()
    try:
        rel = _get_json(f"https://api.github.com/repos/{REPO}/releases?per_page=30")
        releases = []
        for r in rel:
            v = str(r.get("tag_name", "")).lstrip("vV")
            if r.get("draft") or r.get("prerelease") or not vtuple(v):
                continue
            releases.append({"version": v, "tag": r["tag_name"], "date": r.get("published_at") or "",
                             "notes": (r.get("body") or "").strip()[:3000]})
        releases.sort(key=lambda x: vtuple(x["version"]), reverse=True)
        mine = vtuple(cur["version"])
        newer = [r for r in releases if vtuple(r["version"]) > mine]
        _cache["releases"] = {r["version"]: r["tag"] for r in releases}
        data = {"ok": True, "repo": REPO, "installed": cur,
                "latest": ({k: releases[0][k] for k in ("version", "date")} if releases else None),
                "available": bool(newer), "changes": [{k: r[k] for k in ("version", "date", "notes")} for r in newer[:10]]}
    except Exception as e:
        data = {"ok": False, "repo": REPO, "installed": cur, "error": type(e).__name__}
    _cache.update(t=now, data=data)
    return data


def _wanted(rel):
    """Nur Programmdateien ersetzen: *.py, *.sh, READMEs, LICENSE, VERSION, CHANGELOG und www/."""
    if rel.startswith("www/"):
        return True
    if "/" in rel:
        return False
    return (rel.endswith((".py", ".sh")) or rel.startswith(("README", "CHANGELOG"))
            or rel in ("LICENSE", "VERSION"))


def apply(version, ui=None):
    """Laedt Release `version` (z. B. "26.2") und installiert es (vorher automatisches Backup).
    Gibt zurueck, ob der Browser neu starten muss."""
    version = str(version or "").lstrip("vV")
    if not vtuple(version):
        raise UpdateError("bad version")
    if not _lock.acquire(blocking=False):
        raise UpdateError("busy")
    try:
        if version not in _cache["releases"]:
            check(max_age=0)
        tag = _cache["releases"].get(version)
        if not tag:
            raise UpdateError("unknown version")
        req = urllib.request.Request(f"https://codeload.github.com/{REPO}/tar.gz/refs/tags/{tag}", headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            blob = r.read(MAX_SIZE + 1)
        if len(blob) > MAX_SIZE:
            raise UpdateError("too big")

        stage = tempfile.mkdtemp(prefix=".update-", dir=DIR)
        try:
            files = []
            with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
                for m in tar.getmembers():
                    parts = m.name.split("/", 1)
                    if len(parts) < 2 or not m.isfile():
                        continue
                    rel = parts[1]
                    if rel.startswith("/") or ".." in rel.split("/") or not _wanted(rel):
                        continue
                    dst = os.path.join(stage, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with tar.extractfile(m) as src, open(dst, "wb") as out:
                        shutil.copyfileobj(src, out)
                    files.append(rel)
            need = {"server.py", "settings.py", "browser.py", "kiosk.sh", "www/index.html", "VERSION"}
            if not need.issubset(files):
                raise UpdateError("incomplete")
            for rel in files:                       # kaputte Python-Datei = Abbruch, alte Version bleibt
                if rel.endswith(".py"):
                    try:
                        with open(os.path.join(stage, rel), "rb") as f:
                            compile(f.read(), rel, "exec")
                    except (SyntaxError, ValueError):
                        raise UpdateError("broken " + rel)

            bid = backup.create("update", ui)       # vorher sichern -> "Wiederherstellen" geht immer
            browser_changed = False
            for rel in files:
                src, dst = os.path.join(stage, rel), os.path.join(DIR, rel)
                try:
                    with open(src, "rb") as a, open(dst, "rb") as b:
                        if a.read() == b.read():
                            continue
                except OSError:
                    pass
                if rel == "browser.py":
                    browser_changed = True
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                mode = 0o755 if os.path.basename(rel) in EXEC else 0o644
                os.chmod(src, mode)
                os.replace(src, dst)                # atomar: laufende Skripte lesen die alte Datei weiter
        finally:
            shutil.rmtree(stage, ignore_errors=True)

        try:                                        # Altlast der ersten Update-Version (Commit-Kennung)
            os.remove(os.path.join(DIR, "version.json"))
        except OSError:
            pass
        _cache.update(t=0, data=None)
        return {"ok": True, "browser": browser_changed, "backup": bid}
    finally:
        _lock.release()


def restart_later(browser):
    """Server nach der Antwort neu starten; bei geaendertem browser.py auch den Browser
    (kiosk.sh startet ihn automatisch wieder)."""
    import subprocess
    import sys

    def go():
        time.sleep(1.5)
        if browser:
            subprocess.call(["pkill", "-f", os.path.join(DIR, "browser.py")])
        os.execv(sys.executable, [sys.executable, os.path.join(DIR, "server.py")])
    threading.Thread(target=go, daemon=True).start()
