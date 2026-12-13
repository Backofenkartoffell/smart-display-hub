"""Updates direkt aus dem GitHub-Repository.

- check(): fragt bei GitHub den neuesten Stand von REPO/BRANCH ab und vergleicht ihn mit version.json
- apply(): laedt genau diesen Stand als Archiv, prueft die Python-Dateien und ersetzt nur Programmdateien.
  settings.json und alles andere bleibt unangetastet. Bei einem Fehler bleibt die alte Version erhalten.

Wer das Projekt forkt, traegt hier sein eigenes Repository ein.
"""
import io
import json
import os
import shutil
import stat
import tarfile
import tempfile
import threading
import time
import urllib.request

import backup

REPO = "Backofenkartoffell/smart-display-hub"
BRANCH = "main"

DIR = os.path.dirname(os.path.abspath(__file__))
VERSION_FILE = os.path.join(DIR, "version.json")
UA = {"User-Agent": "smart-display-hub-updater", "Accept": "application/vnd.github+json"}
MAX_SIZE = 30 * 1024 * 1024
EXEC = {"kiosk.sh", "install.sh", "uninstall.sh", "server.py", "browser.py"}

_lock = threading.Lock()
_cache = {"t": 0, "data": None}


class UpdateError(Exception):
    pass


def installed():
    try:
        with open(VERSION_FILE, encoding="utf-8") as f:
            v = json.load(f)
            return {"sha": str(v.get("sha", "")), "date": str(v.get("date", ""))}
    except (OSError, ValueError):
        return {"sha": "", "date": ""}


def _get_json(url, timeout=8):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def check(max_age=600):
    """Neuester Stand auf GitHub + Liste der neuen Aenderungen."""
    now = time.time()
    if _cache["data"] and now - _cache["t"] < max_age:
        return _cache["data"]
    cur = installed()
    try:
        c = _get_json(f"https://api.github.com/repos/{REPO}/commits/{BRANCH}")
        latest = {"sha": c["sha"], "date": c["commit"]["committer"]["date"],
                  "message": c["commit"]["message"].split("\n")[0]}
        changes, ahead = [], None
        if cur["sha"] and cur["sha"] != latest["sha"]:
            try:
                cmp = _get_json(f"https://api.github.com/repos/{REPO}/compare/{cur['sha']}...{latest['sha']}")
                ahead = cmp.get("ahead_by")
                changes = [x["commit"]["message"].split("\n")[0] for x in cmp.get("commits", [])][::-1][:15]
            except Exception:
                pass
        data = {"ok": True, "repo": REPO, "installed": cur, "latest": latest,
                "available": cur["sha"] != latest["sha"], "ahead": ahead, "changes": changes}
    except Exception as e:
        data = {"ok": False, "repo": REPO, "installed": cur, "error": type(e).__name__}
    _cache.update(t=now, data=data)
    return data


def _wanted(rel):
    """Nur Programmdateien ersetzen: *.py, *.sh, READMEs, LICENSE und www/."""
    if rel.startswith("www/"):
        return True
    if "/" in rel:
        return False
    return rel.endswith((".py", ".sh")) or rel.startswith("README") or rel == "LICENSE"


def apply(sha, ui=None):
    """Laedt den Stand `sha` und installiert ihn (vorher automatisches Backup).
    Gibt zurueck, ob der Browser neu starten muss."""
    if not (isinstance(sha, str) and len(sha) == 40 and all(ch in "0123456789abcdef" for ch in sha)):
        raise UpdateError("bad version")
    if not _lock.acquire(blocking=False):
        raise UpdateError("busy")
    try:
        req = urllib.request.Request(f"https://codeload.github.com/{REPO}/tar.gz/{sha}", headers=UA)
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
            need = {"server.py", "settings.py", "browser.py", "kiosk.sh", "www/index.html"}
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

        latest = (_cache["data"] or {}).get("latest") or {}
        tmp = VERSION_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"sha": sha, "date": latest.get("date", "") if latest.get("sha") == sha else ""}, f)
        os.replace(tmp, VERSION_FILE)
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
