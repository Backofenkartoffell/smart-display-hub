#!/usr/bin/env python3
"""Minimaler Kiosk-Browser fuer das Dashboard (WebKitGTK).
Vollbild, schwarzer Hintergrund vom ersten Frame an, keine Bedienelemente."""
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GLib, Gtk, WebKit2  # noqa: E402

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/"
# Browser-Daten (Design/Kachel-Einstellungen). Alte Installationen nutzten ~/.local/share/vimb.
_OLD = os.path.expanduser("~/.local/share/vimb")
DATA = _OLD if os.path.isdir(_OLD) else os.path.expanduser("~/.local/share/dashboard-browser")
CACHE = os.path.expanduser("~/.cache/dashboard-browser")

GLib.set_prgname("dashboard")
BLACK = Gdk.RGBA(0, 0, 0, 1)

css = Gtk.CssProvider()
css.load_from_data(b"window, webkitwebview { background-color: #000; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                         Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

dm = WebKit2.WebsiteDataManager(base_data_directory=DATA, base_cache_directory=CACHE)
ctx = WebKit2.WebContext.new_with_website_data_manager(dm)
view = WebKit2.WebView.new_with_context(ctx)
view.set_background_color(BLACK)

s = view.get_settings()
s.set_enable_html5_local_storage(True)
s.set_enable_webgl(False)
s.set_enable_smooth_scrolling(False)
s.set_enable_developer_extras(False)
s.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)

view.connect("context-menu", lambda *a: True)            # kein Rechtsklick-Menue
view.connect("web-process-terminated", lambda v, r: GLib.timeout_add_seconds(2, lambda: v.reload() and False))

win = Gtk.Window(title="Smart Display Hub")
win.set_default_size(1024, 600)
win.connect("destroy", Gtk.main_quit)
win.add(view)
win.fullscreen()
win.show_all()
view.load_uri(URL)
Gtk.main()
