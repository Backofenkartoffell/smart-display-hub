"""Backups von Programm, Einstellungen und Oberflaechen-Layout.

Ein Backup ist ein Ordner unter backups/ (nur fuer den eigenen Benutzer lesbar, weil settings.json
Passwoerter enthaelt):  backups/2026-12-13_14-05-00_update/
    files/      Programmdateien (*.py, *.sh, VERSION, www/ ...)
    settings.json
    ui.json     Design und Kachel-Anordnung aus dem Browser (localStorage)
    meta.json   Zeitpunkt, Anlass, Version
Vor jedem Update wird automatisch eins angelegt. Die letzten KEEP Backups bleiben erhalten.
"""
import json
import os
import re
import shutil
import threading
import time

DIR = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(DIR, "backups")
KEEP = 5
UI_KEYS = ("design", "layout")
_lock = threading.Lock()


def program_files(base=DIR):
    """Relative Pfade der Programmdateien (gleiche Auswahl wie beim Update)."""
    out = []
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isfile(p) and (name.endswith((".py", ".sh")) or name.startswith(("README", "CHANGELOG"))
                                  or name in ("LICENSE", "VERSION")):
            out.append(name)
    www = os.path.join(base, "www")
    for root, _dirs, files in os.walk(www):
        for f in files:
            out.append(os.path.relpath(os.path.join(root, f), base).replace(os.sep, "/"))
    return out


def _copy(src, dst, mode):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp-restore"
    shutil.copyfile(src, tmp)
    os.chmod(tmp, mode)
    os.replace(tmp, dst)                     # atomar: laufende Skripte lesen die alte Datei weiter


def _clean_ui(ui):
    ui = ui if isinstance(ui, dict) else {}
    return {k: str(ui[k]) for k in UI_KEYS if isinstance(ui.get(k), str) and len(ui[k]) < 20000}


def create(reason="manual", ui=None):
    reason = "update" if reason == "update" else "manual"
    with _lock:
        os.makedirs(BACKUP_DIR, mode=0o700, exist_ok=True)
        os.chmod(BACKUP_DIR, 0o700)
        bid = time.strftime("%Y-%m-%d_%H-%M-%S") + "_" + reason
        dst = os.path.join(BACKUP_DIR, bid)
        n = 1
        while os.path.exists(dst):
            n += 1
            dst = os.path.join(BACKUP_DIR, f"{bid}-{n}")
        tmp = dst + ".partial"
        os.makedirs(tmp, mode=0o700)
        try:
            for rel in program_files():
                _copy(os.path.join(DIR, rel), os.path.join(tmp, "files", rel), 0o600)
            if os.path.isfile(os.path.join(DIR, "settings.json")):
                _copy(os.path.join(DIR, "settings.json"), os.path.join(tmp, "settings.json"), 0o600)
            ver = ""
            try:
                with open(os.path.join(DIR, "VERSION"), encoding="utf-8") as f:
                    ver = f.read().strip()[:12]
            except OSError:
                pass
            for name, data in (("ui.json", _clean_ui(ui)),
                               ("meta.json", {"created": int(time.time()), "reason": reason, "version": ver})):
                fd = os.open(os.path.join(tmp, name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
            os.rename(tmp, dst)
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        for old in list_backups()[KEEP:]:
            shutil.rmtree(os.path.join(BACKUP_DIR, old["id"]), ignore_errors=True)
        return os.path.basename(dst)


def list_backups():
    out = []
    if not os.path.isdir(BACKUP_DIR):
        return out
    for name in os.listdir(BACKUP_DIR):
        p = os.path.join(BACKUP_DIR, name)
        if name.endswith(".partial") or not os.path.isdir(p):
            continue
        try:
            with open(os.path.join(p, "meta.json"), encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        out.append({"id": name, "created": int(m.get("created", 0)), "reason": m.get("reason", "manual"),
                    "version": str(m.get("version", ""))[:12],
                    "settings": os.path.isfile(os.path.join(p, "settings.json"))})
    out.sort(key=lambda b: (b["created"], b["id"]), reverse=True)
    return out


def restore(bid):
    """Stellt Programm + Einstellungen wieder her. Gibt das gesicherte UI-Layout zurueck."""
    if not re.fullmatch(r"[\w-]+", str(bid or "")) or bid not in {b["id"] for b in list_backups()}:
        raise ValueError("unknown backup")
    src = os.path.join(BACKUP_DIR, bid)
    with _lock:
        files = os.path.join(src, "files")
        browser_changed = False
        for rel in program_files(files):
            a, b = os.path.join(files, rel), os.path.join(DIR, rel)
            try:
                with open(a, "rb") as x, open(b, "rb") as y:
                    if x.read() == y.read():
                        continue
            except OSError:
                pass
            if rel == "browser.py":
                browser_changed = True
            base = os.path.basename(rel)
            exe = base.endswith(".sh") or base in ("server.py", "browser.py")
            _copy(a, b, 0o755 if exe else 0o644)
        if os.path.isfile(os.path.join(src, "settings.json")):
            _copy(os.path.join(src, "settings.json"), os.path.join(DIR, "settings.json"), 0o600)
        if not os.path.isfile(os.path.join(files, "VERSION")):
            # Backup aus der Zeit vor den Versionsnummern -> Version unbekannt statt die neue zu behaupten
            for name in ("VERSION", "version.json"):
                try:
                    os.remove(os.path.join(DIR, name))
                except OSError:
                    pass
        try:
            with open(os.path.join(src, "ui.json"), encoding="utf-8") as f:
                ui = _clean_ui(json.load(f))
        except (OSError, ValueError):
            ui = {}
    return {"ok": True, "ui": ui, "browser": browser_changed}
