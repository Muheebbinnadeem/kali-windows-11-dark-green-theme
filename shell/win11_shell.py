#!/usr/bin/env python3
"""
Windows 11 Pro (Dark Green Edition) Complete Shell Suite — Made by Muheeb
Modes:
  - start         : Centered Windows 11 Start Menu (Win / Ctrl+Esc)
  - search        : Customizable Windows 11 Search with Live Taskbar Style Customizer (Win+S)
  - control       : Quick Settings + Full In-Panel Wi-Fi & Bluetooth & Audio Managers (Win+A)
  - notifications : Two-Card Notification Center + Interactive Month Calendar (Win+N)
  - widgets       : Left Windows 11 Widgets Board (Win+W)
  - snip          : Top-Center Windows 11 Snipping Tool Overlay (Win+Shift+S / Print)
  - snip-full     : Instant Windows 11 Fullscreen Screenshot to ~/Pictures/Screenshots + Clipboard (Win+Print)
  - run           : Bottom-Left Windows 11 Run Dialog (Win+R)
  - winx          : Windows 11 Power User Quick Link Menu (Win+X)
  - settings      : Windows 11 Personalization, Wallpaper & Search Settings (Win+I)
  - winver        : About Windows 11 Dialog (Made by Muheeb)
"""
import ast
import calendar
import datetime
import getpass
import hashlib
import json
import math
import operator
import os
import re
import shlex
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
from zoneinfo import ZoneInfo

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

try:
    import psutil
except ImportError:
    psutil = None

from win11_apps import (
    AppInstallerWindow,
    SettingsControlWindow,
    TaskManagerWindow,
    TaskViewOverlay,
    sync_internet_time_async,
)
from win11_theme import apply_accent_theme, get_theme, get_theme_name, get_themed_icon_path, theme_css

BRAND_AUTHOR = "Muheeb Bin Nadeem"
BRAND_EDITION = "Windows 11 Pro • Dark Green Edition"
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR", f"/tmp/win11-{os.getuid()}")
os.makedirs(RUNTIME_DIR, exist_ok=True)
STATE_FILE = os.path.join(RUNTIME_DIR, "win11_muheeb_shell.json")
SOCK_PATH = os.path.join(RUNTIME_DIR, "win11_shell.sock")
NIGHTLIGHT_STATE = os.path.join(RUNTIME_DIR, "win11_nightlight.on")
SETTINGS_PATH = os.path.expanduser("~/.config/win11-muheeb/settings.json")
CLIPBOARD_PATH = os.path.expanduser("~/.config/win11-muheeb/clipboard.json")

_CACHED_APPS = None
_DAEMON_MODE = False

SHELL_CSS = b"""
* {
    font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif;
    font-size: 10.5pt;
    outline: none;
}
window.win11-flyout {
    background-color: transparent;
}
.mica-card {
    background-color: rgba(15, 24, 20, 0.97);
    border: 1px solid rgba(52, 211, 153, 0.25);
    border-radius: 12px;
    color: #ECFDF5;
}
.mica-footer {
    background-color: rgba(10, 16, 13, 0.97);
    border-top: 1px solid rgba(52, 211, 153, 0.16);
    border-bottom-left-radius: 12px;
    border-bottom-right-radius: 12px;
}
.search-pill {
    background-color: rgba(25, 40, 33, 0.96);
    border: 1px solid rgba(52, 211, 153, 0.30);
    border-bottom: 2px solid #10B981;
    border-radius: 20px;
    padding: 7px 16px;
    color: #ECFDF5;
    font-size: 10.8pt;
    caret-color: #34D399;
}
.search-pill:focus {
    background-color: rgba(13, 22, 18, 0.98);
    border-bottom: 2px solid #34D399;
}
.inline-entry {
    background-color: rgba(20, 33, 27, 0.96);
    border: 1px solid rgba(52, 211, 153, 0.28);
    border-bottom: 2px solid #10B981;
    border-radius: 6px;
    padding: 6px 12px;
    color: #ECFDF5;
}
.section-title {
    font-size: 11pt;
    font-weight: 700;
    color: #ECFDF5;
}
.muted-label {
    font-size: 9.5pt;
    color: #9EB3A8;
}
.muheeb-badge {
    background-color: rgba(5, 150, 105, 0.25);
    border: 1px solid rgba(52, 211, 153, 0.44);
    border-radius: 99px;
    padding: 3px 11px;
    color: #34D399;
    font-size: 9.2pt;
    font-weight: 700;
}
.pill-btn {
    background-color: rgba(32, 49, 41, 0.88);
    border: 1px solid rgba(52, 211, 153, 0.20);
    border-radius: 6px;
    padding: 6px 12px;
    color: #D1FAE5;
    font-size: 9.8pt;
    font-weight: 600;
}
.pill-btn:hover {
    background-color: rgba(16, 185, 129, 0.25);
    border-color: rgba(52, 211, 153, 0.44);
}
.tab-active {
    background-color: #059669;
    border: 1px solid #34D399;
    border-radius: 16px;
    padding: 4px 14px;
    color: #FFFFFF;
    font-size: 9.8pt;
    font-weight: 700;
}
.tab-inactive {
    background-color: rgba(28, 44, 36, 0.85);
    border: 1px solid rgba(52, 211, 153, 0.16);
    border-radius: 16px;
    padding: 4px 14px;
    color: #CFE3D9;
    font-size: 9.8pt;
}
.tab-inactive:hover {
    background-color: rgba(52, 211, 153, 0.15);
}
.accent-btn {
    background-color: #059669;
    border: 1px solid #10B981;
    border-radius: 6px;
    padding: 6px 15px;
    color: #FFFFFF;
    font-size: 10pt;
    font-weight: 700;
}
.accent-btn:hover {
    background-color: #10B981;
}
.app-tile {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 9px 6px;
    color: #ECFDF5;
}
.app-tile:hover {
    background-color: rgba(52, 211, 153, 0.12);
    border-color: rgba(52, 211, 153, 0.22);
}
.rec-row {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 7px 10px;
    color: #ECFDF5;
}
.rec-row:hover {
    background-color: rgba(52, 211, 153, 0.12);
    border-color: rgba(52, 211, 153, 0.20);
}
.clip-card {
    background-color: rgba(24, 38, 31, 0.94);
    border: 1px solid rgba(52, 211, 153, 0.20);
    border-radius: 10px;
    padding: 6px 8px;
    color: #ECFDF5;
}
.clip-card:hover {
    background-color: rgba(31, 51, 41, 0.98);
    border-color: rgba(52, 211, 153, 0.45);
}
.clip-card-pinned {
    background-color: rgba(16, 48, 35, 0.96);
    border: 1px solid rgba(52, 211, 153, 0.48);
    border-left: 3px solid #10B981;
    border-radius: 10px;
    padding: 6px 8px;
    color: #ECFDF5;
}
.clip-card-pinned:hover {
    background-color: rgba(20, 62, 44, 0.98);
    border-color: #34D399;
}
.clip-icon-btn {
    background-color: rgba(34, 52, 43, 0.85);
    border: 1px solid rgba(52, 211, 153, 0.18);
    border-radius: 6px;
    padding: 4px 8px;
    color: #D1FAE5;
    font-size: 9.5pt;
}
.clip-icon-btn:hover {
    background-color: rgba(16, 185, 129, 0.28);
    border-color: #34D399;
}
.clip-pin-active {
    background-color: #059669;
    border: 1px solid #34D399;
    border-radius: 6px;
    padding: 4px 8px;
    color: #FFFFFF;
    font-size: 9.5pt;
}
.qs-tile {
    background-color: rgba(29, 45, 37, 0.92);
    border: 1px solid rgba(52, 211, 153, 0.18);
    border-radius: 8px;
    min-height: 50px;
    color: #ECFDF5;
    font-weight: 600;
}
.qs-tile:hover {
    background-color: rgba(41, 62, 52, 0.96);
    border-color: rgba(52, 211, 153, 0.36);
}
.qs-tile-active {
    background-color: #059669;
    border: 1px solid #34D399;
    border-radius: 8px;
    min-height: 50px;
    color: #FFFFFF;
    font-weight: 700;
}
.qs-tile-active:hover {
    background-color: #10B981;
}
.qs-split-left {
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
    border-right: none;
}
.qs-split-right {
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
    min-width: 36px;
    padding: 0 8px;
}
.qs-caption {
    font-size: 9.2pt;
    color: #CBDBD3;
}
.notif-item, .widget-subcard {
    background-color: rgba(24, 38, 31, 0.92);
    border: 1px solid rgba(52, 211, 153, 0.18);
    border-radius: 9px;
    padding: 12px 14px;
}
.cal-day {
    background: transparent;
    border: none;
    border-radius: 19px;
    min-width: 36px;
    min-height: 36px;
    padding: 0;
    color: #E2F1EA;
    font-size: 9.8pt;
}
.cal-day:hover {
    background-color: rgba(52, 211, 153, 0.16);
}
.cal-today {
    background-color: #059669;
    border: 1px solid #34D399;
    border-radius: 19px;
    min-width: 36px;
    min-height: 36px;
    padding: 0;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 9.8pt;
}
scale trough {
    background-color: rgba(45, 68, 57, 0.95);
    border-radius: 99px;
    min-height: 5px;
}
scale highlight {
    background-color: #10B981;
    border-radius: 99px;
    min-height: 5px;
}
scale slider {
    background-color: #34D399;
    border: 3px solid #12211A;
    border-radius: 99px;
    min-width: 19px;
    min-height: 19px;
    margin: -7px 0;
}
progressbar trough {
    background-color: rgba(40, 62, 51, 0.9);
    border-radius: 99px;
    min-height: 7px;
}
progressbar progress {
    background-color: #10B981;
    border-radius: 99px;
    min-height: 7px;
}
"""


def load_user_settings():
    defaults = {
        "search_style": "box",  # box | compact | icon | hidden
        "search_label": "Search",
        "search_gleam": True,
        "web_engine": "google",
        "enable_calc": True,
        "enable_files": True,
    }
    try:
        if os.path.isfile(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                defaults.update(json.load(f))
    except Exception:
        pass
    return defaults


def save_user_settings(cfg):
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    # Refresh taskbar search pill immediately!
    spawn_detached("xfce4-panel --plugin-event=genmon-202:refresh:bool:true")


def run_cmd(cmd, timeout=2.5):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=timeout
        ).stdout.strip()
    except Exception:
        return ""


def spawn_detached(cmd):
    try:
        subprocess.Popen(
            cmd,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except Exception:
        pass


def safe_eval_math(expr):
    """Safely evaluate simple arithmetic expressions inside Search."""
    allowed = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
        ast.USub: operator.neg,
    }

    def _eval(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in allowed:
            return allowed[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed:
            return allowed[type(node.op)](_eval(node.operand))
        raise ValueError("Unsupported")

    cleaned = expr.strip().replace("^", "**")
    if not any(op in cleaned for op in ("+", "-", "*", "/", "%")):
        return None
    tree = ast.parse(cleaned, mode="eval")
    val = _eval(tree.body)
    if isinstance(val, float) and val.is_integer():
        val = int(val)
    elif isinstance(val, float):
        val = round(val, 6)
    return val


def take_snip(kind="region"):
    """Capture Windows 11 screenshot to ~/Pictures/Screenshots AND copy to Clipboard."""
    shots_dir = os.path.expanduser("~/Pictures/Screenshots")
    os.makedirs(shots_dir, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_file = os.path.join(shots_dir, f"Screenshot_{ts}.png")

    if kind == "fullscreen":
        cmd = (
            f"import -window root '{out_file}' && "
            f"xclip -selection clipboard -t image/png -i '{out_file}' && "
            "notify-send 'Snipping Tool' 'Fullscreen saved to Screenshots & copied to clipboard'"
        )
    elif kind == "window":
        cmd = (
            f"xfce4-screenshooter -w -s '{out_file}' && "
            f"[ -f '{out_file}' ] && xclip -selection clipboard -t image/png -i '{out_file}' && "
            "notify-send 'Snipping Tool' 'Window snip saved & copied to clipboard'"
        )
    else:
        cmd = (
            f"xfce4-screenshooter -r -s '{out_file}' && "
            f"[ -f '{out_file}' ] && xclip -selection clipboard -t image/png -i '{out_file}' && "
            "notify-send 'Snipping Tool' 'Snip saved to Screenshots & copied to clipboard'"
        )
    spawn_detached(cmd)


def handle_single_instance(mode):
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            old_pid = int(data.get("pid", 0))
            old_mode = data.get("mode", "")
            if old_pid > 0:
                os.kill(old_pid, 0)
                os.kill(old_pid, signal.SIGTERM)
                if old_mode == mode:
                    try:
                        os.remove(STATE_FILE)
                    except OSError:
                        pass
                    sys.exit(0)
                time.sleep(0.05)
        except Exception:
            pass

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid(), "mode": mode}, f)


def cleanup_state():
    try:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("pid") == os.getpid():
                os.remove(STATE_FILE)
    except Exception:
        pass


def get_primary_geometry():
    display = Gdk.Display.get_default()
    mon = display.get_primary_monitor() or display.get_monitor(0)
    geom = mon.get_geometry()
    return geom.x, geom.y, geom.width, geom.height


def get_all_apps():
    global _CACHED_APPS
    if _CACHED_APPS is not None:
        return _CACHED_APPS
    apps = []
    seen = set()
    for app in Gio.AppInfo.get_all():
        if not app.should_show():
            continue
        name = app.get_display_name() or app.get_name()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        apps.append(app)
    apps.sort(key=lambda a: (a.get_display_name() or "").lower())
    _CACHED_APPS = apps
    return apps


def get_display_now():
    """Return current datetime adjusted with NTP offset & detected timezone if OS clock wasn't root-synced."""
    cfg = load_user_settings()
    offset = float(cfg.get("ntp_offset_sec", 0) or 0)
    tz_name = cfg.get("timezone", "")
    ts = time.time() + offset
    try:
        if tz_name:
            return datetime.datetime.fromtimestamp(ts, tz=ZoneInfo(tz_name))
    except Exception:
        pass
    return datetime.datetime.fromtimestamp(ts)


def find_icon_pixbuf(icon_names, size=28):
    theme = Gtk.IconTheme.get_default()
    if isinstance(icon_names, str):
        icon_names = [icon_names]
    for name in icon_names:
        if not name:
            continue
        name_path = get_themed_icon_path(name) if os.path.isfile(name) else name
        if os.path.isfile(name_path):
            try:
                from gi.repository import GdkPixbuf
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(name_path, size, size, True)
            except Exception:
                pass
        if theme.has_icon(name):
            try:
                return theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except Exception:
                pass
    try:
        return theme.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
    except Exception:
        return None


def make_win11_logo_drawing(size=24):
    area = Gtk.DrawingArea()
    area.set_size_request(size, size)

    def on_draw(widget, ctx):
        gap = max(2.0, size * 0.10)
        half = (size - gap) / 2.0
        colors = get_theme()["logo_quads"]
        coords = [(0, 0), (half + gap, 0), (0, half + gap), (half + gap, half + gap)]
        for (x, y), (r, g, b) in zip(coords, colors):
            ctx.new_sub_path()
            rad = 2.0
            ctx.arc(x + half - rad, y + rad, rad, -1.57, 0)
            ctx.arc(x + half - rad, y + half - rad, rad, 0, 1.57)
            ctx.arc(x + rad, y + half - rad, rad, 1.57, 3.14)
            ctx.arc(x + rad, y + rad, rad, 3.14, 4.71)
            ctx.close_path()
            ctx.set_source_rgb(r, g, b)
            ctx.fill()
        return False

    area.connect("draw", on_draw)
    return area


def make_qs_cairo_icon(kind, size=20):
    """Crisp monochrome white Windows 11 Segoe Fluent vector icons for Quick Settings."""
    area = Gtk.DrawingArea()
    area.set_size_request(size, size)
    area.set_halign(Gtk.Align.CENTER)
    area.set_valign(Gtk.Align.CENTER)

    def _draw(widget, ctx):
        cx, cy = size / 2.0, size / 2.0
        ctx.set_source_rgba(0.97, 1.0, 0.98, 0.98)
        ctx.set_line_width(1.7)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)

        if kind == "wifi":
            by = cy + 6.0
            for r in (3.8, 7.2, 10.6):
                ctx.new_sub_path()
                ctx.arc(cx, by, r, -3.14159 * 0.76, -3.14159 * 0.24)
                ctx.stroke()
            ctx.arc(cx, by + 0.2, 1.5, 0, 6.283)
            ctx.fill()

        elif kind == "bluetooth":
            ctx.move_to(cx - 4.0, cy - 4.2)
            ctx.line_to(cx + 4.2, cy + 4.0)
            ctx.line_to(cx, cy + 8.0)
            ctx.line_to(cx, cy - 8.0)
            ctx.line_to(cx + 4.2, cy - 4.0)
            ctx.line_to(cx - 4.0, cy + 4.2)
            ctx.stroke()

        elif kind == "airplane":
            ctx.move_to(cx, cy - 7.5)
            ctx.line_to(cx, cy + 7.5)
            ctx.move_to(cx - 7.5, cy + 1.0)
            ctx.line_to(cx, cy - 2.5)
            ctx.line_to(cx + 7.5, cy + 1.0)
            ctx.move_to(cx - 3.5, cy + 7.0)
            ctx.line_to(cx, cy + 5.0)
            ctx.line_to(cx + 3.5, cy + 7.0)
            ctx.stroke()

        elif kind == "battery":
            ctx.rectangle(cx - 7.5, cy - 4.5, 13.5, 9.0)
            ctx.stroke()
            ctx.move_to(cx + 7.8, cy - 2.2)
            ctx.line_to(cx + 7.8, cy + 2.2)
            ctx.stroke()
            ctx.rectangle(cx - 5.2, cy - 2.2, 6.5, 4.4)
            ctx.fill()

        elif kind == "night":
            ctx.arc(cx + 1.5, cy, 6.2, 0.65, 5.15)
            ctx.stroke()
            ctx.arc(cx - 2.5, cy - 2.5, 2.2, 0, 6.283)
            ctx.fill()

        elif kind == "dnd":
            ctx.arc(cx, cy - 1.2, 4.8, 3.14159, 6.283)
            ctx.line_to(cx + 4.8, cy + 3.2)
            ctx.line_to(cx - 4.8, cy + 3.2)
            ctx.close_path()
            ctx.stroke()
            ctx.move_to(cx - 6.5, cy - 6.5)
            ctx.line_to(cx + 6.5, cy + 6.5)
            ctx.stroke()
        return False

    area.connect("draw", _draw)
    return area


class BaseFlyout(Gtk.Window):
    def __init__(self, width, height, align="center", close_on_blur=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.get_style_context().add_class("win11-flyout")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_app_paintable(True)
        self.set_size_request(width, height)
        self.set_default_size(width, height)
        self._align = align
        self._last_alloc = (0, 0)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.target_pos = self._calc_clamped_pos(width, height)
        self.move(*self.target_pos)
        self._created_at = time.monotonic()

        self.connect("draw", self._on_transparent_draw)
        self.connect("size-allocate", self._on_size_allocate)
        self.connect("key-press-event", self._on_key)
        self.connect("destroy", self._on_destroy)
        if close_on_blur:
            self.connect("focus-out-event", self._on_focus_out)

    def _on_destroy(self, *_):
        cleanup_state()
        if not _DAEMON_MODE:
            Gtk.main_quit()

    def _calc_clamped_pos(self, w, h):
        mx, my, mw, mh = get_primary_geometry()
        panel_h = 66
        gap = 14
        if self._align == "center":
            x = mx + (mw - w) // 2
            y = my + mh - panel_h - h - gap
        elif self._align == "right":
            x = mx + mw - w - gap
            y = my + mh - panel_h - h - gap
        elif self._align == "left":
            x = mx + gap
            y = my + mh - panel_h - h - gap
        elif self._align == "top-center":
            x = mx + (mw - w) // 2
            y = my + 24
        else:
            x = mx + (mw - w) // 2
            y = my + (mh - h) // 2

        # Strict screen-boundary clamping so NO flyout can EVER go off-screen!
        x = max(mx + 10, min(x, mx + mw - w - 10))
        y = max(my + 10, min(y, my + mh - panel_h - h - 10))
        return x, y

    def _on_size_allocate(self, widget, alloc):
        if (alloc.width, alloc.height) != self._last_alloc and alloc.width > 50:
            self._last_alloc = (alloc.width, alloc.height)
            self.target_pos = self._calc_clamped_pos(alloc.width, alloc.height)
            self.move(*self.target_pos)

    def _on_transparent_draw(self, widget, ctx):
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        return False

    def _on_key(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close_flyout()
            return True
        return False

    def _on_focus_out(self, widget, event):
        if getattr(self, "_keep_open", False):
            return False
        if time.monotonic() - self._created_at < 0.35:
            return False
        GLib.timeout_add(90, self._check_focus_and_close)
        return False

    def _check_focus_and_close(self):
        if not self.is_active():
            self.close_flyout()
        return False

    def close_flyout(self):
        cleanup_state()
        self.destroy()

    def show_flyout(self):
        self.show_all()
        self.move(*self.target_pos)
        self.present_with_time(Gdk.CURRENT_TIME)
        gdk_win = self.get_window()
        if gdk_win:
            gdk_win.focus(Gdk.CURRENT_TIME)


# ==============================================================================
#  1. WINDOWS 11 START MENU (Win / Ctrl+Esc)
# ==============================================================================
class StartMenuFlyout(BaseFlyout):
    def __init__(self, repo_root):
        super().__init__(710, 700, align="center")
        self.repo_root = repo_root
        self.all_apps = get_all_apps()

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(20)
        body.set_margin_start(24)
        body.set_margin_end(24)
        body.set_margin_bottom(12)
        card.pack_start(body, True, True, 0)

        self.search_entry = Gtk.Entry()
        self.search_entry.set_placeholder_text("Search for apps, settings, and documents")
        self.search_entry.get_style_context().add_class("search-pill")
        self.search_entry.connect("changed", self.on_search_changed)
        self.search_entry.connect("activate", self.on_search_activate)
        body.pack_start(self.search_entry, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(150)
        body.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._build_home_page(), "home")
        self.stack.add_named(self._build_all_apps_page(), "all")
        self.stack.add_named(self._build_search_page(), "search")

        self.power_revealer = Gtk.Revealer()
        self.power_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_UP)
        pbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        pbox.set_margin_start(24)
        pbox.set_margin_end(24)
        pbox.set_margin_bottom(8)
        pbox.set_halign(Gtk.Align.END)
        for lbl, cmd in [
            ("Lock (Win+L)", "xflock4"),
            ("Sign out", "xfce4-session-logout --logout"),
            ("Restart", "xfce4-session-logout --reboot"),
            ("Shut down", "xfce4-session-logout --halt"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("pill-btn")
            b.connect("clicked", lambda _, c=cmd: (spawn_detached(c), self.close_flyout()))
            pbox.pack_start(b, False, False, 0)
        self.power_revealer.add(pbox)
        card.pack_start(self.power_revealer, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.get_style_context().add_class("mica-footer")
        footer.set_size_request(-1, 56)

        f_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        f_inner.set_margin_start(24)
        f_inner.set_margin_end(24)
        f_inner.set_valign(Gtk.Align.CENTER)
        footer.pack_start(f_inner, True, True, 0)

        f_inner.pack_start(make_win11_logo_drawing(22), False, False, 0)
        u_lbl = Gtk.Label(label=getpass.getuser().capitalize())
        u_lbl.get_style_context().add_class("section-title")
        f_inner.pack_start(u_lbl, False, False, 0)

        f_inner.pack_start(Gtk.Box(), True, True, 0)

        for tip, txt, cmd in [
            ("File Explorer (Win+E)", "Explorer", "thunar"),
            ("Win11 Settings (Win+I)", "Settings", f"python3 '{os.path.abspath(__file__)}' settings"),
            ("Snipping Tool (Win+Shift+S)", "Snip", f"python3 '{os.path.abspath(__file__)}' snip"),
        ]:
            ib = Gtk.Button(label=txt)
            ib.set_tooltip_text(tip)
            ib.get_style_context().add_class("pill-btn")
            ib.connect("clicked", lambda _, c=cmd: (spawn_detached(c), self.close_flyout()))
            f_inner.pack_start(ib, False, False, 0)

        pwr_btn = Gtk.Button(label="⏻")
        pwr_btn.set_tooltip_text("Power options")
        pwr_btn.get_style_context().add_class("accent-btn")
        pwr_btn.connect(
            "clicked",
            lambda *_: self.power_revealer.set_reveal_child(
                not self.power_revealer.get_reveal_child()
            ),
        )
        f_inner.pack_start(pwr_btn, False, False, 0)
        card.pack_end(footer, False, False, 0)

        GLib.idle_add(pwr_btn.grab_focus)

    def _build_home_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label="Pinned")
        lbl.get_style_context().add_class("section-title")
        hdr.pack_start(lbl, False, False, 4)

        all_btn = Gtk.Button(label="All apps  ›")
        all_btn.get_style_context().add_class("pill-btn")
        all_btn.connect("clicked", lambda *_: self.stack.set_visible_child_name("all"))
        hdr.pack_end(all_btn, False, False, 0)
        box.pack_start(hdr, False, False, 0)

        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_row_spacing(4)
        grid.set_column_spacing(4)

        icons_dir = os.path.join(self.repo_root, "assets", "icons")
        me = os.path.abspath(__file__)
        voice_py = os.path.join(os.path.dirname(me), "win11_voice.py")
        pinned_specs = [
            ("File Explorer", [os.path.join(icons_dir, "win11-explorer.svg"), "system-file-manager"], "thunar", ["thunar", "org.xfce.thunar", "nautilus"], "explorer"),
            ("Terminal", [os.path.join(icons_dir, "win11-terminal.svg"), "utilities-terminal"], "qterminal || xfce4-terminal", ["qterminal", "xfce4-terminal"], "terminal"),
            ("Browser", ["brave-browser", "firefox-esr", "web-browser"], "brave-browser || firefox", ["brave-browser", "brave", "firefox"], "browser"),
            ("VS Code", ["code", "accessories-text-editor"], "code || mousepad", ["code", "code-oss"], "vscode"),
            ("App Installer", [os.path.join(icons_dir, "win11-store.svg"), "system-software-install"], f"python3 '{me}' installapp", ["win11-installer", "app installer"], "store"),
            ("Voice Assistant", [os.path.join(icons_dir, "win11-voice.svg"), "audio-input-microphone"], f"python3 '{voice_py}' toggle", ["win11-voice"], "voice"),
            ("Settings", [os.path.join(icons_dir, "win11-settings.svg")], f"python3 '{me}' settings", ["win11-settings"], "settings"),
            ("Wi-Fi & BT", ["preferences-system-network"], f"python3 '{me}' control", ["win11-control"], "wifi-bt"),
            ("Snipping Tool", ["applets-screenshooter"], f"python3 '{me}' snip", ["xfce4-screenshooter"], "snip"),
            ("Search Setup", [os.path.join(icons_dir, "win11-search.svg")], f"python3 '{me}' search", ["win11-search"], "search-setup"),
            ("Widgets", [os.path.join(icons_dir, "win11-widgets.svg")], f"python3 '{me}' widgets", ["win11-widgets"], "widgets"),
            ("Task Manager", ["utilities-system-monitor"], f"python3 '{me}' taskmgr", ["win11-taskmgr"], "taskmgr"),
            ("Control Panel", ["preferences-desktop", "preferences-system"], f"python3 '{me}' controlpanel", ["win11-controlpanel"], "controlpanel"),
            ("Task View", [os.path.join(icons_dir, "win11-taskview.svg")], f"python3 '{me}' taskview", ["win11-taskview"], "taskview"),
            ("About & Info", [os.path.join(icons_dir, "win11-info.svg"), os.path.join(icons_dir, "win11-start.svg")], f"python3 '{me}' winver", ["win11-winver", "about & info"], "winver"),
            ("Downloads", ["folder-download"], f"thunar '{os.path.expanduser('~/Downloads')}'", ["downloads"], "downloads"),
            ("Documents", ["folder-documents"], f"thunar '{os.path.expanduser('~/Documents')}'", ["documents"], "documents"),
            ("Text Editor", ["org.xfce.mousepad", "accessories-text-editor"], "mousepad", ["mousepad"], "mousepad"),
        ]

        for idx, (title, ic_list, cmd, match_keys, app_id) in enumerate(pinned_specs):
            btn = Gtk.Button()
            btn.get_style_context().add_class("app-tile")
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            vb.set_halign(Gtk.Align.CENTER)
            pb = find_icon_pixbuf(ic_list, 34)
            if pb:
                vb.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            tl = Gtk.Label(label=title)
            tl.set_max_width_chars(13)
            tl.set_ellipsize(Pango.EllipsizeMode.END)
            tl.set_markup(f"<span size='9800'>{GLib.markup_escape_text(title)}</span>")
            vb.pack_start(tl, False, False, 0)
            btn.add(vb)
            btn.connect("clicked", lambda _, c=cmd: (spawn_detached(c), self.close_flyout()))
            btn.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            btn.connect(
                "button-press-event",
                lambda w, ev, aid=app_id, t=title, mk=match_keys, ic=ic_list, c=cmd: self._on_pin_context(w, ev, aid, t, mk, ic, c),
            )
            grid.attach(btn, idx % 6, idx // 6, 1, 1)

        box.pack_start(grid, False, False, 0)

        rhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        rhdr.set_margin_top(4)
        rlbl = Gtk.Label(label="Recommended")
        rlbl.get_style_context().add_class("section-title")
        rhdr.pack_start(rlbl, False, False, 4)
        sub_tag = Gtk.Label(label="Windows 11 Pro")
        sub_tag.get_style_context().add_class("muted-label")
        rhdr.pack_end(sub_tag, False, False, 4)
        box.pack_start(rhdr, False, False, 0)

        rgrid = Gtk.Grid()
        rgrid.set_column_homogeneous(True)
        rgrid.set_column_spacing(10)
        rgrid.set_row_spacing(4)
        rec_items = [
            ("Settings & Control Panel", "Win+I • Display, Time & Theme", os.path.join(icons_dir, "win11-settings.svg"), f"python3 '{me}' settings"),
            ("Wi-Fi & Bluetooth Quick Bar", "Win+A • Manage networks", "network-wireless", f"python3 '{me}' control"),
            ("Task Manager & Performance", "Ctrl+Shift+Esc • Live graphs", "utilities-system-monitor", f"python3 '{me}' taskmgr"),
            ("Snipping Tool (Screenshot)", "Win+Shift+S or Print", "applets-screenshooter", f"python3 '{me}' snip"),
        ]
        for i, (rtitle, rsub, ricon, rcmd) in enumerate(rec_items):
            rbtn = Gtk.Button()
            rbtn.get_style_context().add_class("rec-row")
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            pb = find_icon_pixbuf([ricon, "folder"], 24)
            if pb:
                hb.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            tvb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            t1 = Gtk.Label(xalign=0)
            t1.set_markup(f"<span size='9200' weight='600'>{GLib.markup_escape_text(rtitle)}</span>")
            t2 = Gtk.Label(label=rsub, xalign=0)
            t2.get_style_context().add_class("muted-label")
            tvb.pack_start(t1, False, False, 0)
            tvb.pack_start(t2, False, False, 0)
            hb.pack_start(tvb, True, True, 0)
            rbtn.add(hb)
            rbtn.connect("clicked", lambda _, c=rcmd: (spawn_detached(c), self.close_flyout()))
            rgrid.attach(rbtn, i % 2, i // 2, 1, 1)
        box.pack_start(rgrid, False, False, 0)
        return box

    def _build_all_apps_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label="All apps")
        lbl.get_style_context().add_class("section-title")
        hdr.pack_start(lbl, False, False, 4)
        back_btn = Gtk.Button(label="‹  Back")
        back_btn.get_style_context().add_class("pill-btn")
        back_btn.connect("clicked", lambda *_: self.stack.set_visible_child_name("home"))
        hdr.pack_end(back_btn, False, False, 0)
        box.pack_start(hdr, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for app in self.all_apps:
            vbox.pack_start(self._make_app_row(app), False, False, 0)
        sc.add(vbox)
        box.pack_start(sc, True, True, 0)
        return box

    def _build_search_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.search_results_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sc.add(self.search_results_box)
        box.pack_start(sc, True, True, 0)
        return box

    def _pinned_json_path(self):
        return os.path.expanduser("~/.config/win11-muheeb/pinned_apps.json")

    def _load_taskbar_pins(self):
        p = self._pinned_json_path()
        try:
            if os.path.isfile(p):
                data = json.load(open(p, "r", encoding="utf-8"))
                if isinstance(data, list):
                    return data
        except Exception:
            pass
        return []

    def _is_pinned(self, app_id, cmd):
        pins = self._load_taskbar_pins()
        return any(item.get("id") == app_id or item.get("cmd") == cmd for item in pins)

    def _toggle_taskbar_pin(self, app_id, title, match_keys, icons, cmd):
        p = self._pinned_json_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        pins = self._load_taskbar_pins()
        if self._is_pinned(app_id, cmd):
            pins = [item for item in pins if item.get("id") != app_id and item.get("cmd") != cmd]
        else:
            pins.append({
                "id": app_id,
                "title": title,
                "match": match_keys,
                "icons": icons,
                "cmd": cmd,
            })
        with open(p, "w", encoding="utf-8") as f:
            json.dump(pins, f, indent=2)

    def _on_pin_context(self, widget, ev, app_id, title, match_keys, icons, cmd):
        if ev.button != 3:
            return False
        menu = Gtk.Menu()
        pinned = self._is_pinned(app_id, cmd)
        mi = Gtk.MenuItem(label="Unpin from taskbar" if pinned else "Pin to taskbar")
        mi.connect("activate", lambda *_: self._toggle_taskbar_pin(app_id, title, match_keys, icons, cmd))
        menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(ev)
        return True

    def _make_app_row(self, app):
        btn = Gtk.Button()
        btn.get_style_context().add_class("rec-row")
        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        gicon = app.get_icon()
        img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.LARGE_TOOLBAR) if gicon else Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.LARGE_TOOLBAR)
        img.set_pixel_size(24)
        hb.pack_start(img, False, False, 0)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        title = app.get_display_name() or "Application"
        vb.pack_start(Gtk.Label(label=title, xalign=0), False, False, 0)
        hb.pack_start(vb, True, True, 0)
        btn.add(hb)
        btn.connect("clicked", lambda _, a=app: (a.launch([], None), self.close_flyout()))
        exe = os.path.basename((app.get_executable() or "").split()[0])
        raw_cmd = app.get_commandline() or exe or title.lower()
        clean_cmd = re.sub(r"\s+%[a-zA-Z]", "", raw_cmd).strip()
        icon_str = gicon.to_string() if gicon else "application-x-executable"
        app_id = (app.get_id() or title.lower().replace(" ", "-")).replace(".desktop", "")
        match_keys = [k for k in {exe.lower(), title.lower()} if k]
        btn.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        btn.connect(
            "button-press-event",
            lambda w, ev, aid=app_id, t=title, mk=match_keys, ic=[icon_str, "application-x-executable"], c=clean_cmd: self._on_pin_context(w, ev, aid, t, mk, ic, c),
        )
        return btn

    def on_search_changed(self, entry):
        q = entry.get_text().strip().lower()
        if not q:
            self.stack.set_visible_child_name("home")
            return
        for ch in self.search_results_box.get_children():
            self.search_results_box.remove(ch)
        for app in [
            a for a in self.all_apps
            if q in (a.get_display_name() or "").lower() or q in (a.get_executable() or "").lower()
        ][:22]:
            self.search_results_box.pack_start(self._make_app_row(app), False, False, 0)
        self.search_results_box.show_all()
        self.stack.set_visible_child_name("search")

    def on_search_activate(self, entry):
        ch = self.search_results_box.get_children()
        if ch:
            ch[0].clicked()


# ==============================================================================
#  2. CUSTOMIZABLE WINDOWS 11 SEARCH FLYOUT (Win+S)
# ==============================================================================
class CustomizableSearchFlyout(BaseFlyout):
    def __init__(self):
        super().__init__(740, 660, align="center")
        self.cfg = load_user_settings()
        self.all_apps = get_all_apps()
        self.active_tab = "all"

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(18)
        body.set_margin_bottom(16)
        body.set_margin_start(22)
        body.set_margin_end(22)
        card.pack_start(body, True, True, 0)

        # Top Search Bar + Customize Button
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text(f"{self.cfg.get('search_label', 'Search')} apps, files, math (e.g. 24*15), or web...")
        self.entry.get_style_context().add_class("search-pill")
        self.entry.connect("changed", self._refresh_results)
        self.entry.connect("activate", self._activate_first)
        top_row.pack_start(self.entry, True, True, 0)

        cust_btn = Gtk.Button(label="⚙️ Customize Search")
        cust_btn.get_style_context().add_class("pill-btn")
        cust_btn.connect("clicked", lambda *_: self._switch_tab("customize"))
        top_row.pack_end(cust_btn, False, False, 0)
        body.pack_start(top_row, False, False, 0)

        # Category Filter Tabs
        tab_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.tab_buttons = {}
        for tid, tlabel in [("all", "All"), ("apps", "Apps"), ("files", "Files"), ("web", "Web"), ("customize", "Search Settings")]:
            tb = Gtk.Button(label=tlabel)
            tb.get_style_context().add_class("tab-active" if tid == "all" else "tab-inactive")
            tb.connect("clicked", lambda _, t=tid: self._switch_tab(t))
            self.tab_buttons[tid] = tb
            tab_row.pack_start(tb, False, False, 0)

        body.pack_start(tab_row, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        body.pack_start(self.stack, True, True, 0)

        # Results Page (Left list + Right preview card)
        res_pane = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.results_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        sc.add(self.results_list)
        res_pane.pack_start(sc, True, True, 0)

        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.preview_box.get_style_context().add_class("widget-subcard")
        self.preview_box.set_size_request(220, -1)
        res_pane.pack_end(self.preview_box, False, False, 0)
        self.stack.add_named(res_pane, "results")

        # Customize Search Page
        self.stack.add_named(self._build_customize_page(), "customize")

        self._refresh_results()
        GLib.idle_add(self.entry.grab_focus)

    def _switch_tab(self, tid):
        self.active_tab = tid
        for k, b in self.tab_buttons.items():
            ctx = b.get_style_context()
            ctx.remove_class("tab-active")
            ctx.remove_class("tab-inactive")
            ctx.add_class("tab-active" if k == tid else "tab-inactive")
        if tid == "customize":
            self.stack.set_visible_child_name("customize")
        else:
            self.stack.set_visible_child_name("results")
            self._refresh_results()

    def _build_customize_page(self):
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        # 1. Taskbar Search Style
        c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        c1.get_style_context().add_class("widget-subcard")
        t1 = Gtk.Label(label="Taskbar Search Bar Appearance (Live Update)", xalign=0)
        t1.get_style_context().add_class("section-title")
        c1.pack_start(t1, False, False, 0)

        srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for sid, slbl in [
            ("box", "Full Search Box"),
            ("compact", "Compact Pill"),
            ("icon", "Icon Only"),
            ("hidden", "Hidden"),
        ]:
            b = Gtk.Button(label=slbl)
            b.get_style_context().add_class(
                "accent-btn" if self.cfg.get("search_style") == sid else "pill-btn"
            )
            b.connect("clicked", self._set_search_style, sid, srow)
            b._sid = sid
            srow.pack_start(b, True, True, 0)
        c1.pack_start(srow, False, False, 0)

        # Custom Search Box Label
        lrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lrow.pack_start(Gtk.Label(label="Custom Search Text:", xalign=0), False, False, 0)
        lbl_entry = Gtk.Entry()
        lbl_entry.set_text(self.cfg.get("search_label", "Search"))
        lbl_entry.get_style_context().add_class("inline-entry")
        apply_lbl = Gtk.Button(label="Apply Text")
        apply_lbl.get_style_context().add_class("accent-btn")
        apply_lbl.connect("clicked", lambda *_: self._update_label(lbl_entry.get_text()))
        lrow.pack_start(lbl_entry, True, True, 0)
        lrow.pack_start(apply_lbl, False, False, 0)
        c1.pack_start(lrow, False, False, 0)
        box.pack_start(c1, False, False, 0)

        # 2. Web Search Engine
        c2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        c2.get_style_context().add_class("widget-subcard")
        t2 = Gtk.Label(label="Default Web Search Engine", xalign=0)
        t2.get_style_context().add_class("section-title")
        c2.pack_start(t2, False, False, 0)

        erow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for eid, elbl in [("google", "Google"), ("duckduckgo", "DuckDuckGo"), ("brave", "Brave Search"), ("bing", "Bing")]:
            eb = Gtk.Button(label=elbl)
            eb.get_style_context().add_class(
                "accent-btn" if self.cfg.get("web_engine") == eid else "pill-btn"
            )
            eb._eid = eid
            eb.connect("clicked", self._set_engine, eid, erow)
            erow.pack_start(eb, True, True, 0)
        c2.pack_start(erow, False, False, 0)
        box.pack_start(c2, False, False, 0)

        # 3. Feature Toggles
        c3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        c3.get_style_context().add_class("widget-subcard")
        t3 = Gtk.Label(label="Search Capabilities", xalign=0)
        t3.get_style_context().add_class("section-title")
        c3.pack_start(t3, False, False, 0)

        for key, desc in [
            ("search_gleam", "Show Dark-Green Search Highlight Emblem inside Taskbar Search Box"),
            ("enable_calc", "Enable Instant Math Calculator in Search"),
            ("enable_files", "Search Personal Files & Folders in Home Directory"),
        ]:
            chk = Gtk.CheckButton(label=desc)
            chk.set_active(bool(self.cfg.get(key, True)))
            chk.connect("toggled", self._toggle_opt, key)
            c3.pack_start(chk, False, False, 0)
        box.pack_start(c3, False, False, 0)

        sc.add(box)
        return sc

    def _set_search_style(self, btn, sid, container):
        self.cfg["search_style"] = sid
        save_user_settings(self.cfg)
        for ch in container.get_children():
            ctx = ch.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if getattr(ch, "_sid", "") == sid else "pill-btn")

    def _update_label(self, txt):
        self.cfg["search_label"] = txt.strip() or "Search"
        save_user_settings(self.cfg)
        self.entry.set_placeholder_text(f"{self.cfg['search_label']} apps, files, math, or web...")

    def _set_engine(self, btn, eid, container):
        self.cfg["web_engine"] = eid
        save_user_settings(self.cfg)
        for ch in container.get_children():
            ctx = ch.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if getattr(ch, "_eid", "") == eid else "pill-btn")

    def _toggle_opt(self, chk, key):
        self.cfg[key] = chk.get_active()
        save_user_settings(self.cfg)

    def _set_preview(self, title, subtitle, action_lbl, action_cb, icon_widget=None):
        for ch in self.preview_box.get_children():
            self.preview_box.remove(ch)
        if icon_widget:
            icon_widget.set_margin_top(12)
            self.preview_box.pack_start(icon_widget, False, False, 0)
        tl = Gtk.Label(label=title)
        tl.set_line_wrap(True)
        tl.set_justify(Gtk.Justification.CENTER)
        tl.get_style_context().add_class("section-title")
        self.preview_box.pack_start(tl, False, False, 0)

        sl = Gtk.Label(label=subtitle)
        sl.set_line_wrap(True)
        sl.set_justify(Gtk.Justification.CENTER)
        sl.get_style_context().add_class("muted-label")
        self.preview_box.pack_start(sl, False, False, 0)

        ab = Gtk.Button(label=action_lbl)
        ab.get_style_context().add_class("accent-btn")
        ab.connect("clicked", lambda *_: action_cb())
        self.preview_box.pack_start(ab, False, False, 8)
        self.preview_box.show_all()

    def _refresh_results(self, *_):
        if self.active_tab == "customize":
            return
        for ch in self.results_list.get_children():
            self.results_list.remove(ch)

        q = self.entry.get_text().strip()
        ql = q.lower()

        # 1. Instant Math Calculator
        if q and self.cfg.get("enable_calc", True) and self.active_tab in ("all",):
            try:
                ans = safe_eval_math(q)
                if ans is not None:
                    cbtn = Gtk.Button(label=f"🧮  {q} = {ans}   (Click to copy)")
                    cbtn.get_style_context().add_class("accent-btn")
                    cbtn.connect(
                        "clicked",
                        lambda *_, a=str(ans): (
                            spawn_detached(f"printf %s {shlex.quote(a)} | xclip -selection clipboard"),
                            self.close_flyout(),
                        ),
                    )
                    self.results_list.pack_start(cbtn, False, False, 2)
            except Exception:
                pass

        # 2. Apps
        if self.active_tab in ("all", "apps"):
            apps = (
                [
                    a for a in self.all_apps
                    if ql in (a.get_display_name() or "").lower()
                    or ql in (a.get_description() or "").lower()
                    or ql in (a.get_executable() or "").lower()
                ][:14]
                if q
                else self.all_apps[:12]
            )
            first_shown = False
            for app in apps:
                btn = Gtk.Button()
                btn.get_style_context().add_class("rec-row")
                hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                gicon = app.get_icon()
                img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.LARGE_TOOLBAR) if gicon else Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.LARGE_TOOLBAR)
                img.set_pixel_size(24)
                hb.pack_start(img, False, False, 0)
                hb.pack_start(Gtk.Label(label=app.get_display_name(), xalign=0), True, True, 0)
                btn.add(hb)
                btn.connect("clicked", lambda _, a=app: (a.launch([], None), self.close_flyout()))
                btn.connect(
                    "enter-notify-event",
                    lambda _, __, a=app: self._preview_app(a),
                )
                self.results_list.pack_start(btn, False, False, 0)
                if not first_shown:
                    self._preview_app(app)
                    first_shown = True

        # 3. Files in Home
        if q and self.cfg.get("enable_files", True) and self.active_tab in ("all", "files"):
            home = os.path.expanduser("~")
            found = []
            for root_d, dirs, files in os.walk(home):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
                for nm in dirs + files:
                    if not nm.startswith(".") and ql in nm.lower():
                        found.append(os.path.join(root_d, nm))
                        if len(found) >= 8:
                            break
                if len(found) >= 8:
                    break
            for fpath in found:
                fbtn = Gtk.Button(label=f"📄  {os.path.basename(fpath)}   ({fpath.replace(home, '~')})")
                fbtn.get_style_context().add_class("rec-row")
                fbtn.connect("clicked", lambda _, p=fpath: (spawn_detached(f"xdg-open {shlex.quote(p)}"), self.close_flyout()))
                self.results_list.pack_start(fbtn, False, False, 0)

        # 4. Web Search
        if q and self.active_tab in ("all", "web"):
            engines = {
                "google": "https://www.google.com/search?q=",
                "duckduckgo": "https://duckduckgo.com/?q=",
                "brave": "https://search.brave.com/search?q=",
                "bing": "https://www.bing.com/search?q=",
            }
            eng = self.cfg.get("web_engine", "google")
            url = engines.get(eng, engines["google"]) + urllib.parse.quote_plus(q)
            wbtn = Gtk.Button(label=f"🌐  Search {eng.capitalize()} for \"{q}\"")
            wbtn.get_style_context().add_class("pill-btn")
            wbtn.connect("clicked", lambda *_, u=url: (spawn_detached(f"xdg-open {shlex.quote(u)}"), self.close_flyout()))
            self.results_list.pack_start(wbtn, False, False, 4)

        self.results_list.show_all()

    def _preview_app(self, app):
        gicon = app.get_icon()
        img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG) if gicon else Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
        img.set_pixel_size(48)
        self._set_preview(
            app.get_display_name() or "Application",
            app.get_description() or "Installed Kali Application",
            "Open",
            lambda: (app.launch([], None), self.close_flyout()),
            img,
        )

    def _activate_first(self, *_):
        ch = self.results_list.get_children()
        if ch:
            ch[0].clicked()


# ==============================================================================
#  3. QUICK SETTINGS / CONTROL BAR WITH IN-PANEL WI-FI & BLUETOOTH MANAGERS (Win+A)
# ==============================================================================
class ControlCenterFlyout(BaseFlyout):
    def __init__(self):
        super().__init__(416, 530, align="right")

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(160)
        card.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._build_main_qs(), "main")
        self.wifi_page = self._build_wifi_manager_page()
        self.bt_page = self._build_bt_manager_page()
        self.audio_page = self._build_audio_page()
        self.stack.add_named(self.wifi_page, "wifi")
        self.stack.add_named(self.bt_page, "bluetooth")
        self.stack.add_named(self.audio_page, "audio")

        # Footer Bar
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.get_style_context().add_class("mica-footer")
        footer.set_size_request(-1, 48)
        fin = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fin.set_margin_start(16)
        fin.set_margin_end(16)
        fin.set_valign(Gtk.Align.CENTER)
        footer.pack_start(fin, True, True, 0)

        bat_lbl = Gtk.Label(label=self._get_battery_text())
        bat_lbl.get_style_context().add_class("muted-label")
        fin.pack_start(bat_lbl, False, False, 0)

        fin.pack_start(Gtk.Box(), True, True, 0)

        set_btn = Gtk.Button(label="⚙️ Settings")
        set_btn.get_style_context().add_class("pill-btn")
        set_btn.connect(
            "clicked",
            lambda *_: (
                spawn_detached(f"python3 '{os.path.abspath(__file__)}' settings"),
                self.close_flyout(),
            ),
        )
        fin.pack_start(set_btn, False, False, 0)
        card.pack_end(footer, False, False, 0)

    def _build_main_qs(self):
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        body.set_margin_top(18)
        body.set_margin_start(18)
        body.set_margin_end(18)
        body.set_margin_bottom(12)

        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_column_spacing(10)
        grid.set_row_spacing(12)

        wifi_on = "enabled" in run_cmd("nmcli radio wifi").lower()
        ssid = run_cmd("nmcli -t -f active,ssid dev wifi list --rescan no | grep '^yes:' | cut -d: -f2") or ("Available" if wifi_on else "Off")
        bt_blocked = "yes" in run_cmd("rfkill list bluetooth | grep -i 'Soft blocked'").lower()
        bt_on = not bt_blocked
        dnd_on = run_cmd("xfconf-query -c xfce4-notifyd -p /do-not-disturb").lower() == "true"
        saver_on = run_cmd("powerprofilesctl get") == "power-saver"
        nl_on = os.path.exists(NIGHTLIGHT_STATE)

        # Tile 0: Split Wi-Fi Button (Crisp Icon + '>' Manage Networks)
        grid.attach(
            self._make_split_tile("wifi", ssid[:14], wifi_on, self._toggle_wifi, lambda *_: self._open_wifi_page()),
            0, 0, 1, 1,
        )
        # Tile 1: Split Bluetooth Button (Crisp Icon + '>' Manage Devices)
        grid.attach(
            self._make_split_tile("bluetooth", "Bluetooth" if bt_on else "Off", bt_on, self._toggle_bt, lambda *_: self._open_bt_page()),
            1, 0, 1, 1,
        )
        # Tiles 2..5 with Crisp Monochrome Windows 11 Vector Icons!
        simple_tiles = [
            ("airplane", "Airplane mode", not wifi_on, self._toggle_airplane),
            ("battery", "Battery saver", saver_on, self._toggle_saver),
            ("night", "Night light", nl_on, self._toggle_nightlight),
            ("dnd", "Focus assist", dnd_on, self._toggle_dnd),
        ]
        for idx, (icon_kind, cap_txt, active, handler) in enumerate(simple_tiles, start=2):
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            btn = Gtk.Button()
            btn.add(make_qs_cairo_icon(icon_kind, 20))
            btn.get_style_context().add_class("qs-tile-active" if active else "qs-tile")
            cap = Gtk.Label(label=cap_txt)
            cap.get_style_context().add_class("qs-caption")
            btn._active_state = active
            btn.connect("clicked", handler)
            cell.pack_start(btn, False, False, 0)
            cell.pack_start(cap, False, False, 0)
            grid.attach(cell, idx % 3, idx // 3, 1, 1)

        body.pack_start(grid, False, False, 0)

        # Brightness Slider
        b_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b_row.pack_start(Gtk.Label(label="☀️"), False, False, 0)
        b_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 25, 100, 1)
        b_scale.set_draw_value(False)
        b_scale.set_value(self._get_brightness())
        b_val = Gtk.Label(label=f"{int(b_scale.get_value())}%")
        b_val.get_style_context().add_class("muted-label")
        b_scale.connect("value-changed", self._on_brightness_changed, b_val)
        b_row.pack_start(b_scale, True, True, 0)
        b_row.pack_start(b_val, False, False, 0)
        body.pack_start(b_row, False, False, 4)

        # Volume Slider + '>' Output Device Switcher
        v_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cur_vol = self._get_volume()
        v_btn = Gtk.Button(label="🔊")
        v_btn.get_style_context().add_class("pill-btn")
        v_btn.set_tooltip_text("Mute / Unmute")
        v_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        v_scale.set_draw_value(False)
        v_scale.set_value(cur_vol)
        v_val = Gtk.Label(label=f"{cur_vol}%")
        v_val.get_style_context().add_class("muted-label")
        v_out_btn = Gtk.Button(label="›")
        v_out_btn.set_tooltip_text("Select sound output device")
        v_out_btn.get_style_context().add_class("pill-btn")
        v_out_btn.connect("clicked", lambda *_: self._open_audio_page())
        v_btn.connect("clicked", lambda *_: (run_cmd("pactl set-sink-mute @DEFAULT_SINK@ toggle"), self._refresh_panel_control()))
        v_scale.connect("value-changed", self._on_volume_changed, v_val)
        v_row.pack_start(v_btn, False, False, 0)
        v_row.pack_start(v_scale, True, True, 0)
        v_row.pack_start(v_val, False, False, 0)
        v_row.pack_start(v_out_btn, False, False, 0)
        body.pack_start(v_row, False, False, 0)

        # Quick Wi-Fi & Bluetooth Direct Shortcut Bar
        hint_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        w_manage = Gtk.Button(label="📶 Manage Wi-Fi Networks ›")
        w_manage.get_style_context().add_class("pill-btn")
        w_manage.connect("clicked", lambda *_: self._open_wifi_page())
        b_manage = Gtk.Button(label="ᛒ Bluetooth ›")
        b_manage.get_style_context().add_class("pill-btn")
        b_manage.connect("clicked", lambda *_: self._open_bt_page())
        hint_row.pack_start(w_manage, True, True, 0)
        hint_row.pack_start(b_manage, False, False, 0)
        body.pack_end(hint_row, False, False, 0)
        return body

    def _make_split_tile(self, icon_kind, sub, active, toggle_cb, arrow_cb):
        cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        left_b = Gtk.Button()
        left_b.add(make_qs_cairo_icon(icon_kind, 20))
        right_b = Gtk.Button(label="›")
        cls = "qs-tile-active" if active else "qs-tile"
        left_b.get_style_context().add_class(cls)
        left_b.get_style_context().add_class("qs-split-left")
        right_b.get_style_context().add_class(cls)
        right_b.get_style_context().add_class("qs-split-right")

        cap = Gtk.Label(label=sub)
        cap.get_style_context().add_class("qs-caption")
        left_b._active_state = active
        left_b._partner = right_b
        left_b._caption = cap
        left_b.connect("clicked", toggle_cb)
        right_b.connect("clicked", arrow_cb)

        hb.pack_start(left_b, True, True, 0)
        hb.pack_start(right_b, False, False, 0)
        cell.pack_start(hb, False, False, 0)
        cell.pack_start(cap, False, False, 0)
        return cell

    # --- IN-PANEL WI-FI MANAGER ---
    def _build_wifi_manager_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_top(16)
        page.set_margin_start(16)
        page.set_margin_end(16)
        page.set_margin_bottom(10)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back = Gtk.Button(label="‹  Back")
        back.get_style_context().add_class("pill-btn")
        back.connect("clicked", lambda *_: self.stack.set_visible_child_name("main"))
        hdr.pack_start(back, False, False, 0)

        tl = Gtk.Label(label="Wi-Fi Networks")
        tl.get_style_context().add_class("section-title")
        hdr.pack_start(tl, True, True, 0)

        scan_b = Gtk.Button(label="⟳ Scan")
        scan_b.get_style_context().add_class("pill-btn")
        scan_b.connect("clicked", lambda *_: self._populate_wifi_list(rescan=True))
        hdr.pack_end(scan_b, False, False, 0)
        page.pack_start(hdr, False, False, 0)

        self.wifi_status_lbl = Gtk.Label(label="Select a network to connect or disconnect", xalign=0)
        self.wifi_status_lbl.get_style_context().add_class("muted-label")
        page.pack_start(self.wifi_status_lbl, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.wifi_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sc.add(self.wifi_list_box)
        page.pack_start(sc, True, True, 0)
        return page

    def _open_wifi_page(self):
        self.stack.set_visible_child_name("wifi")
        GLib.idle_add(self._populate_wifi_list, False)

    def _populate_wifi_list(self, rescan=False):
        for ch in self.wifi_list_box.get_children():
            self.wifi_list_box.remove(ch)

        flag = "yes" if rescan else "no"
        out = run_cmd(f"nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY dev wifi list --rescan {flag}", timeout=5.0)
        seen = set()
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) < 4:
                continue
            in_use = parts[0].strip() == "*"
            ssid = parts[1].strip()
            sig = parts[2].strip()
            sec = parts[3].strip() or "Open"
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("notif-item")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            nl = Gtk.Label(xalign=0)
            status_tag = "  •  Connected" if in_use else ""
            nl.set_markup(
                f"<span weight='700'>{GLib.markup_escape_text(ssid)}</span>\n"
                f"<span size='8500' color='#9EB3A8'>Signal {sig}%  •  {GLib.markup_escape_text(sec)}{status_tag}</span>"
            )
            top.pack_start(nl, True, True, 0)

            if in_use:
                dbtn = Gtk.Button(label="Disconnect")
                dbtn.get_style_context().add_class("pill-btn")
                dbtn.connect("clicked", self._disconnect_wifi, ssid)
                top.pack_end(dbtn, False, False, 0)
                card.pack_start(top, False, False, 0)
            else:
                rev = Gtk.Revealer()
                rev_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                pw_entry = Gtk.Entry()
                pw_entry.set_visibility(False)
                pw_entry.set_placeholder_text("Password (leave empty if saved)")
                pw_entry.get_style_context().add_class("inline-entry")
                go_btn = Gtk.Button(label="Connect")
                go_btn.get_style_context().add_class("accent-btn")
                go_btn.connect("clicked", self._connect_wifi, ssid, pw_entry)
                rev_box.pack_start(pw_entry, True, True, 0)
                rev_box.pack_start(go_btn, False, False, 0)
                rev.add(rev_box)

                cbtn = Gtk.Button(label="Connect")
                cbtn.get_style_context().add_class("accent-btn")
                cbtn.connect(
                    "clicked",
                    lambda _, r=rev, pe=pw_entry: (
                        r.set_reveal_child(not r.get_reveal_child()),
                        pe.grab_focus(),
                    ),
                )
                top.pack_end(cbtn, False, False, 0)
                card.pack_start(top, False, False, 0)
                card.pack_start(rev, False, False, 0)

            self.wifi_list_box.pack_start(card, False, False, 0)

        if not seen:
            self.wifi_list_box.pack_start(
                Gtk.Label(label="Wi-Fi is turned off or no networks found."), True, True, 20
            )
        self.wifi_list_box.show_all()
        return False

    def _connect_wifi(self, _, ssid, pw_entry):
        pw = pw_entry.get_text().strip()
        self.wifi_status_lbl.set_text(f"Connecting to {ssid}...")
        while Gtk.events_pending():
            Gtk.main_iteration()
        if pw:
            cmd = f"nmcli dev wifi connect {shlex.quote(ssid)} password {shlex.quote(pw)}"
        else:
            cmd = f"nmcli con up {shlex.quote(ssid)} || nmcli dev wifi connect {shlex.quote(ssid)}"
        out = run_cmd(cmd, timeout=10.0)
        if "successfully" in out.lower():
            self.wifi_status_lbl.set_text(f"Connected to {ssid}!")
        else:
            self.wifi_status_lbl.set_text(out[:58] or f"Connection attempt sent for {ssid}")
        self._refresh_panel_control()
        self._populate_wifi_list(False)

    def _disconnect_wifi(self, _, ssid):
        run_cmd(f"nmcli con down {shlex.quote(ssid)}", timeout=4.0)
        self.wifi_status_lbl.set_text(f"Disconnected from {ssid}")
        self._refresh_panel_control()
        self._populate_wifi_list(False)

    # --- IN-PANEL BLUETOOTH MANAGER ---
    def _build_bt_manager_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_top(16)
        page.set_margin_start(16)
        page.set_margin_end(16)
        page.set_margin_bottom(10)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back = Gtk.Button(label="‹  Back")
        back.get_style_context().add_class("pill-btn")
        back.connect("clicked", lambda *_: self.stack.set_visible_child_name("main"))
        hdr.pack_start(back, False, False, 0)

        tl = Gtk.Label(label="Bluetooth Devices")
        tl.get_style_context().add_class("section-title")
        hdr.pack_start(tl, True, True, 0)

        scan_b = Gtk.Button(label="⟳ Pair / Scan")
        scan_b.get_style_context().add_class("pill-btn")
        scan_b.connect("clicked", self._scan_bt)
        hdr.pack_end(scan_b, False, False, 0)
        page.pack_start(hdr, False, False, 0)

        self.bt_status_lbl = Gtk.Label(label="Manage paired & nearby Bluetooth devices", xalign=0)
        self.bt_status_lbl.get_style_context().add_class("muted-label")
        page.pack_start(self.bt_status_lbl, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.bt_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sc.add(self.bt_list_box)
        page.pack_start(sc, True, True, 0)
        return page

    def _open_bt_page(self):
        self.stack.set_visible_child_name("bluetooth")
        GLib.idle_add(self._populate_bt_list)

    def _scan_bt(self, *_):
        self.bt_status_lbl.set_text("Scanning nearby Bluetooth devices (4s)...")
        spawn_detached("bluetoothctl --timeout 4 scan on")
        GLib.timeout_add(2500, self._populate_bt_list)

    def _populate_bt_list(self):
        for ch in self.bt_list_box.get_children():
            self.bt_list_box.remove(ch)
        out = run_cmd("bluetoothctl devices")
        count = 0
        for line in out.splitlines():
            if not line.startswith("Device "):
                continue
            parts = line.split(" ", 2)
            if len(parts) < 3:
                continue
            mac, name = parts[1], parts[2]
            info = run_cmd(f"bluetoothctl info {shlex.quote(mac)}")
            connected = "connected: yes" in info.lower()
            count += 1

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.get_style_context().add_class("notif-item")
            lbl = Gtk.Label(xalign=0)
            lbl.set_markup(
                f"<span weight='700'>{GLib.markup_escape_text(name)}</span>\n"
                f"<span size='8500' color='#9EB3A8'>{mac}  •  {'Connected' if connected else 'Paired / Available'}</span>"
            )
            row.pack_start(lbl, True, True, 0)

            act = Gtk.Button(label="Disconnect" if connected else "Connect")
            act.get_style_context().add_class("pill-btn" if connected else "accent-btn")
            act.connect("clicked", self._toggle_bt_device, mac, connected)
            row.pack_end(act, False, False, 0)
            self.bt_list_box.pack_start(row, False, False, 0)

        if count == 0:
            self.bt_list_box.pack_start(
                Gtk.Label(label="No Bluetooth devices listed yet.\nClick '⟳ Pair / Scan' to discover nearby devices."),
                True, True, 20,
            )
        self.bt_list_box.show_all()
        return False

    def _toggle_bt_device(self, _, mac, was_connected):
        verb = "disconnect" if was_connected else "connect"
        self.bt_status_lbl.set_text(f"Running bluetoothctl {verb} {mac}...")
        run_cmd(f"bluetoothctl {verb} {shlex.quote(mac)}", timeout=5.0)
        self._populate_bt_list()

    # --- IN-PANEL AUDIO OUTPUT PAGE ---
    def _build_audio_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_top(16)
        page.set_margin_start(16)
        page.set_margin_end(16)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back = Gtk.Button(label="‹  Back")
        back.get_style_context().add_class("pill-btn")
        back.connect("clicked", lambda *_: self.stack.set_visible_child_name("main"))
        hdr.pack_start(back, False, False, 0)
        tl = Gtk.Label(label="Sound Output")
        tl.get_style_context().add_class("section-title")
        hdr.pack_start(tl, True, True, 0)
        page.pack_start(hdr, False, False, 0)

        self.audio_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        page.pack_start(self.audio_list, True, True, 0)
        return page

    def _open_audio_page(self):
        for ch in self.audio_list.get_children():
            self.audio_list.remove(ch)
        cur_sink = run_cmd("pactl get-default-sink")
        for ln in run_cmd("pactl list short sinks").splitlines():
            cols = ln.split("\t")
            if len(cols) >= 2:
                sname = cols[1]
                b = Gtk.Button(label=f"{'✓  ' if sname == cur_sink else ''}{sname}")
                b.get_style_context().add_class("accent-btn" if sname == cur_sink else "pill-btn")
                b.connect("clicked", lambda _, s=sname: (run_cmd(f"pactl set-default-sink {shlex.quote(s)}"), self._open_audio_page()))
                self.audio_list.pack_start(b, False, False, 0)
        self.audio_list.show_all()
        self.stack.set_visible_child_name("audio")

    # --- TOGGLE HELPERS ---
    def _refresh_panel_control(self):
        spawn_detached("xfce4-panel --plugin-event=genmon-212:refresh:bool:true")

    def _flip_btn(self, btn, new_state):
        btn._active_state = new_state
        targets = [btn] + ([btn._partner] if hasattr(btn, "_partner") else [])
        for t in targets:
            ctx = t.get_style_context()
            ctx.remove_class("qs-tile")
            ctx.remove_class("qs-tile-active")
            ctx.add_class("qs-tile-active" if new_state else "qs-tile")

    def _toggle_wifi(self, btn):
        nxt = not btn._active_state
        run_cmd(f"nmcli radio wifi {'on' if nxt else 'off'}")
        btn._caption.set_text("On" if nxt else "Off")
        self._flip_btn(btn, nxt)
        self._refresh_panel_control()

    def _toggle_bt(self, btn):
        nxt = not btn._active_state
        run_cmd(f"rfkill {'unblock' if nxt else 'block'} bluetooth")
        run_cmd(f"bluetoothctl power {'on' if nxt else 'off'}")
        btn._caption.set_text("On" if nxt else "Off")
        self._flip_btn(btn, nxt)

    def _toggle_airplane(self, btn):
        nxt = not btn._active_state
        run_cmd(f"nmcli radio all {'off' if nxt else 'on'}")
        self._flip_btn(btn, nxt)
        self._refresh_panel_control()

    def _toggle_saver(self, btn):
        nxt = not btn._active_state
        run_cmd(f"powerprofilesctl set {'power-saver' if nxt else 'balanced'}")
        self._flip_btn(btn, nxt)

    def _toggle_nightlight(self, btn):
        nxt = not btn._active_state
        out = run_cmd("xrandr --current | awk '/ connected/{print $1; exit}'") or "eDP-1"
        if nxt:
            run_cmd(f"xrandr --output {out} --gamma 1.0:0.86:0.72")
            open(NIGHTLIGHT_STATE, "w").close()
        else:
            run_cmd(f"xrandr --output {out} --gamma 1.0:1.0:1.0")
            if os.path.exists(NIGHTLIGHT_STATE):
                os.remove(NIGHTLIGHT_STATE)
        self._flip_btn(btn, nxt)

    def _toggle_dnd(self, btn):
        nxt = not btn._active_state
        run_cmd(f"xfconf-query -c xfce4-notifyd -p /do-not-disturb -n -t bool -s {'true' if nxt else 'false'}")
        self._flip_btn(btn, nxt)
        spawn_detached("xfce4-panel --plugin-event=genmon-213:refresh:bool:true")

    def _get_volume(self):
        out = run_cmd("pactl get-sink-volume @DEFAULT_SINK@")
        for tok in out.split():
            if tok.endswith("%"):
                try:
                    return max(0, min(100, int(tok[:-1])))
                except ValueError:
                    pass
        return 70

    def _on_volume_changed(self, scale, label):
        val = int(scale.get_value())
        label.set_text(f"{val}%")
        spawn_detached(f"pactl set-sink-volume @DEFAULT_SINK@ {val}%")

    def _get_brightness(self):
        try:
            bl_root = "/sys/class/backlight"
            if os.path.isdir(bl_root):
                devs = os.listdir(bl_root)
                if devs:
                    d = os.path.join(bl_root, devs[0])
                    cur = int(open(os.path.join(d, "brightness")).read().strip())
                    mx = int(open(os.path.join(d, "max_brightness")).read().strip())
                    if mx > 0:
                        return max(25, min(100, round(cur * 100 / mx)))
        except Exception:
            pass
        return 100

    def _on_brightness_changed(self, scale, label):
        val = int(scale.get_value())
        label.set_text(f"{val}%")
        out = run_cmd("xrandr --current | awk '/ connected/{print $1; exit}'") or "eDP-1"
        spawn_detached(f"xrandr --output {out} --brightness {val / 100.0:.2f}")

    def _get_battery_text(self):
        if psutil and hasattr(psutil, "sensors_battery"):
            b = psutil.sensors_battery()
            if b:
                return f"{'⚡' if b.power_plugged else '🔋'} {int(b.percent)}%"
        return "AC Power"


# ==============================================================================
#  4. TWO-CARD NOTIFICATION CENTER & CALENDAR (Win+N)
# ==============================================================================
class NotificationCalendarFlyout(BaseFlyout):
    def __init__(self):
        super().__init__(408, 690, align="right")
        today = get_display_now().date()
        self.shown_year = today.year
        self.shown_month = today.month
        self.focus_mins = 30

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(outer)

        ncard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        ncard.get_style_context().add_class("mica-card")
        ncard.set_size_request(-1, 260)
        n_in = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        n_in.set_margin_top(14)
        n_in.set_margin_bottom(12)
        n_in.set_margin_start(16)
        n_in.set_margin_end(16)
        ncard.pack_start(n_in, True, True, 0)

        nhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ntitle = Gtk.Label(label="Notifications")
        ntitle.get_style_context().add_class("section-title")
        nhdr.pack_start(ntitle, False, False, 0)
        clr_btn = Gtk.Button(label="Clear all")
        clr_btn.get_style_context().add_class("pill-btn")
        clr_btn.connect("clicked", self._clear_notifications)
        nhdr.pack_end(clr_btn, False, False, 0)
        n_in.pack_start(nhdr, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.notif_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._populate_notifications()
        sc.add(self.notif_list)
        n_in.pack_start(sc, True, True, 0)
        outer.pack_start(ncard, True, True, 0)

        ccard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        ccard.get_style_context().add_class("mica-card")
        ccard.set_size_request(-1, 418)
        c_in = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        c_in.set_margin_top(14)
        c_in.set_margin_start(16)
        c_in.set_margin_end(16)
        c_in.set_margin_bottom(10)
        ccard.pack_start(c_in, True, True, 0)

        dhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        dlbl = Gtk.Label(label=today.strftime("%A, %B %d"), xalign=0)
        dlbl.get_style_context().add_class("section-title")
        dhdr.pack_start(dlbl, False, False, 0)
        c_in.pack_start(dhdr, False, False, 0)

        mhdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.month_lbl = Gtk.Label(xalign=0)
        mhdr.pack_start(self.month_lbl, True, True, 0)
        for sym, dlt in [("▲", -1), ("▼", 1)]:
            b = Gtk.Button(label=sym)
            b.get_style_context().add_class("pill-btn")
            b.connect("clicked", lambda _, d=dlt: self._shift_month(d))
            mhdr.pack_start(b, False, False, 0)
        c_in.pack_start(mhdr, False, False, 0)

        self.cal_grid = Gtk.Grid()
        self.cal_grid.set_column_homogeneous(True)
        self.cal_grid.set_row_spacing(2)
        self.cal_grid.set_column_spacing(2)
        c_in.pack_start(self.cal_grid, True, True, 0)
        self._render_calendar()

        ffoot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ffoot.get_style_context().add_class("mica-footer")
        ffoot.set_size_request(-1, 46)
        fin = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fin.set_margin_start(16)
        fin.set_margin_end(16)
        fin.set_valign(Gtk.Align.CENTER)
        ffoot.pack_start(fin, True, True, 0)

        minus_b = Gtk.Button(label="−")
        minus_b.get_style_context().add_class("pill-btn")
        self.focus_lbl = Gtk.Label(label="30 mins")
        self.focus_lbl.get_style_context().add_class("section-title")
        plus_b = Gtk.Button(label="+")
        plus_b.get_style_context().add_class("pill-btn")
        minus_b.connect("clicked", lambda *_: self._adj_focus(-15))
        plus_b.connect("clicked", lambda *_: self._adj_focus(15))
        fin.pack_start(minus_b, False, False, 0)
        fin.pack_start(self.focus_lbl, False, False, 4)
        fin.pack_start(plus_b, False, False, 0)
        fin.pack_start(Gtk.Box(), True, True, 0)

        fbtn = Gtk.Button(label="▶ Focus")
        fbtn.get_style_context().add_class("accent-btn")
        fbtn.connect("clicked", self._start_focus)
        fin.pack_start(fbtn, False, False, 0)
        ccard.pack_end(ffoot, False, False, 0)
        outer.pack_start(ccard, False, False, 0)

    def _populate_notifications(self):
        items = [
            (
                "Windows Security & System",
                "Dark Green Edition Ready",
                "Press Win+A for Quick Settings, Win+Tab for Task View, Ctrl+Shift+Esc for Task Manager.",
            )
        ]
        db_path = os.path.expanduser("~/.cache/xfce4/notifyd/log.sqlite")
        if os.path.isfile(db_path):
            try:
                con = sqlite3.connect(db_path)
                cur = con.cursor()
                tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
                if tables:
                    t = tables[0]
                    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})")]
                    app_col = "app_name" if "app_name" in cols else cols[0]
                    sum_col = "summary" if "summary" in cols else cols[min(1, len(cols) - 1)]
                    body_col = "body" if "body" in cols else sum_col
                    for a, s, b in cur.execute(f"SELECT {app_col}, {sum_col}, {body_col} FROM {t} ORDER BY rowid DESC LIMIT 6"):
                        if s:
                            items.append((a or "System", s, b or ""))
                con.close()
            except Exception:
                pass
        for app_name, summary, body in items:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("notif-item")
            al = Gtk.Label(label=str(app_name), xalign=0)
            al.get_style_context().add_class("muted-label")
            sl = Gtk.Label(xalign=0)
            sl.set_line_wrap(True)
            sl.set_max_width_chars(38)
            sl.set_markup(f"<span weight='700'>{GLib.markup_escape_text(str(summary))}</span>")
            card.pack_start(al, False, False, 0)
            card.pack_start(sl, False, False, 0)
            if body:
                bl = Gtk.Label(label=str(body), xalign=0)
                bl.set_line_wrap(True)
                bl.set_max_width_chars(40)
                bl.get_style_context().add_class("muted-label")
                card.pack_start(bl, False, False, 0)
            self.notif_list.pack_start(card, False, False, 0)

    def _clear_notifications(self, *_):
        for ch in self.notif_list.get_children():
            self.notif_list.remove(ch)
        empty = Gtk.Label(label="No new notifications")
        empty.set_justify(Gtk.Justification.CENTER)
        empty.get_style_context().add_class("muted-label")
        empty.set_margin_top(45)
        self.notif_list.pack_start(empty, True, True, 0)
        self.notif_list.show_all()

    def _shift_month(self, delta):
        m = self.shown_month + delta
        y = self.shown_year
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self.shown_month, self.shown_year = m, y
        self._render_calendar()

    def _render_calendar(self):
        for ch in self.cal_grid.get_children():
            self.cal_grid.remove(ch)
        self.month_lbl.set_markup(
            f"<span weight='700' color='#ECFDF5'>{calendar.month_name[self.shown_month]} {self.shown_year}</span>"
        )
        cal = calendar.Calendar(firstweekday=6)
        for col, dname in enumerate(["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]):
            dl = Gtk.Label(label=dname)
            dl.get_style_context().add_class("muted-label")
            self.cal_grid.attach(dl, col, 0, 1, 1)

        today = datetime.date.today()
        for r_idx, week in enumerate(cal.monthdayscalendar(self.shown_year, self.shown_month), start=1):
            for c_idx, day in enumerate(week):
                if day == 0:
                    self.cal_grid.attach(Gtk.Label(label=""), c_idx, r_idx, 1, 1)
                else:
                    b = Gtk.Button(label=str(day))
                    is_today = (day == today.day and self.shown_month == today.month and self.shown_year == today.year)
                    b.get_style_context().add_class("cal-today" if is_today else "cal-day")
                    self.cal_grid.attach(b, c_idx, r_idx, 1, 1)
        self.cal_grid.show_all()

    def _adj_focus(self, delta):
        self.focus_mins = max(15, min(180, self.focus_mins + delta))
        self.focus_lbl.set_text(f"{self.focus_mins} mins")

    def _start_focus(self, *_):
        run_cmd("xfconf-query -c xfce4-notifyd -p /do-not-disturb -n -t bool -s true")
        spawn_detached(f"notify-send 'Focus ({self.focus_mins}m)' 'Do Not Disturb enabled'")
        self.close_flyout()


# ==============================================================================
#  5. WINDOWS 11 SNIPPING TOOL BAR (Win+Shift+S / Print)
# ==============================================================================
class SnippingToolOverlay(BaseFlyout):
    def __init__(self):
        super().__init__(440, 56, align="top-center")
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        inner.set_margin_start(10)
        inner.set_margin_end(10)
        inner.set_valign(Gtk.Align.CENTER)
        card.pack_start(inner, True, True, 0)

        for lbl, mode in [
            ("⬚ Region Snip", "region"),
            ("❐ Window", "window"),
            ("🖥️ Fullscreen", "fullscreen"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("accent-btn" if mode == "region" else "pill-btn")
            b.connect("clicked", self._trigger_snip, mode)
            inner.pack_start(b, False, False, 0)

        fbtn = Gtk.Button(label="📂")
        fbtn.set_tooltip_text("Open Screenshots folder")
        fbtn.get_style_context().add_class("pill-btn")
        fbtn.connect(
            "clicked",
            lambda *_: (
                os.makedirs(os.path.expanduser("~/Pictures/Screenshots"), exist_ok=True),
                spawn_detached(f"thunar '{os.path.expanduser('~/Pictures/Screenshots')}'"),
                self.close_flyout(),
            ),
        )
        inner.pack_start(fbtn, False, False, 0)

        xbtn = Gtk.Button(label="✕")
        xbtn.get_style_context().add_class("pill-btn")
        xbtn.connect("clicked", lambda *_: self.close_flyout())
        inner.pack_end(xbtn, False, False, 0)

    def _trigger_snip(self, _, mode):
        self.hide()
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.15)
        take_snip(mode)
        self.close_flyout()


# ==============================================================================
#  6. WINDOWS 11 RUN DIALOG (Win+R) & POWER USER MENU (Win+X)
# ==============================================================================
class RunDialog(BaseFlyout):
    def __init__(self):
        super().__init__(410, 200, align="left")
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(16)
        body.set_margin_bottom(14)
        body.set_margin_start(18)
        body.set_margin_end(18)
        card.pack_start(body, True, True, 0)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr.pack_start(make_win11_logo_drawing(22), False, False, 0)
        tl = Gtk.Label(label="Run", xalign=0)
        tl.get_style_context().add_class("section-title")
        hdr.pack_start(tl, True, True, 0)
        body.pack_start(hdr, False, False, 0)

        sub = Gtk.Label(label="Type the name of a program, folder, or Windows alias (cmd, wt, explorer, calc, winver):", xalign=0)
        sub.set_line_wrap(True)
        sub.get_style_context().add_class("muted-label")
        body.pack_start(sub, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.get_style_context().add_class("inline-entry")
        self.entry.connect("activate", self._exec)
        body.pack_start(self.entry, False, False, 0)

        brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        brow.set_halign(Gtk.Align.END)
        ok = Gtk.Button(label="OK")
        ok.get_style_context().add_class("accent-btn")
        ok.connect("clicked", self._exec)
        cn = Gtk.Button(label="Cancel")
        cn.get_style_context().add_class("pill-btn")
        cn.connect("clicked", lambda *_: self.close_flyout())
        brow.pack_start(ok, False, False, 0)
        brow.pack_start(cn, False, False, 0)
        body.pack_end(brow, False, False, 0)
        GLib.idle_add(self.entry.grab_focus)

    def _exec(self, *_):
        raw = self.entry.get_text().strip()
        if not raw:
            return
        me = os.path.abspath(__file__)
        aliases = {
            "explorer": "thunar",
            "cmd": "qterminal || xfce4-terminal",
            "wt": "qterminal || xfce4-terminal",
            "powershell": "qterminal || xfce4-terminal",
            "notepad": "mousepad",
            "taskmgr": f"python3 '{me}' taskmgr",
            "winver": f"python3 '{me}' winver",
            "control": f"python3 '{me}' controlpanel",
            "ms-settings:": f"python3 '{me}' settings",
            "ncpa.cpl": f"python3 '{me}' control",
        }
        spawn_detached(aliases.get(raw.lower(), raw))
        self.close_flyout()


class WinXMenu(BaseFlyout):
    """Authentic Windows 11 Win+X Power Menu — supports Win+X -> U -> U (Shut down), U -> R (Restart), U -> S (Sleep), U -> I (Sign out)!"""

    def __init__(self):
        super().__init__(290, 490, align="left")
        self.u_submenu_open = False

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        inner.set_margin_top(10)
        inner.set_margin_bottom(10)
        inner.set_margin_start(10)
        inner.set_margin_end(10)
        card.pack_start(inner, True, True, 0)

        me = os.path.abspath(__file__)
        self.key_actions = {
            "a": f"python3 '{me}' control",
            "n": f"python3 '{me}' settings",
            "e": "thunar",
            "s": f"python3 '{me}' search",
            "r": f"python3 '{me}' run",
            "t": "qterminal || xfce4-terminal",
            "m": f"python3 '{me}' taskmgr",
        }
        items = [
            ("App Store (Install Apps)", f"python3 '{me}' installapp"),
            ("Clipboard History  (Win+V)", f"python3 '{me}' clipboard"),
            ("Wi-Fi & Bluetooth  (A)", f"python3 '{me}' control"),
            ("Control Panel", f"python3 '{me}' controlpanel"),
            ("About & Support Info", f"python3 '{me}' winver"),
            ("Terminal  (T)", "qterminal || xfce4-terminal"),
            ("Task Manager  (M)", f"python3 '{me}' taskmgr"),
            ("Settings  (N)", f"python3 '{me}' settings"),
            ("File Explorer  (E)", "thunar"),
            ("Search  (S)", f"python3 '{me}' search"),
            ("Run  (R)", f"python3 '{me}' run"),
            ("Refresh Desktop", "xfdesktop --reload"),
        ]
        for lbl, cmd in items:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("rec-row")
            b.get_child().set_xalign(0)
            b.connect("clicked", lambda _, c=cmd: (spawn_detached(c), self.close_flyout()))
            inner.pack_start(b, False, False, 0)

        inner.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)

        # Shut down or sign out (U) > Submenu (Win + X -> U -> U / R / S / I)
        self.u_btn = Gtk.Button(label="Shut down or sign out  (U)   ▸")
        self.u_btn.get_style_context().add_class("rec-row")
        self.u_btn.get_child().set_xalign(0)
        self.u_btn.connect("clicked", lambda *_: self._open_u_submenu())
        inner.pack_start(self.u_btn, False, False, 0)

        self.u_revealer = Gtk.Revealer()
        self.u_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        ubox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        ubox.get_style_context().add_class("widget-subcard")
        for ulbl, ucmd in [
            ("🚪  Sign out  (I)", "xfce4-session-logout --logout --fast || xfce4-session-logout --logout"),
            ("🌙  Sleep  (S)", "systemctl suspend"),
            ("⏻  Shut down  (U)", "systemctl poweroff || poweroff"),
            ("🔄  Restart  (R)", "systemctl reboot || reboot"),
        ]:
            ub = Gtk.Button(label=ulbl)
            ub.get_style_context().add_class("pill-btn")
            ub.get_child().set_xalign(0)
            ub.connect("clicked", lambda _, c=ucmd: (spawn_detached(c), self.close_flyout()))
            ubox.pack_start(ub, False, False, 0)
        self.u_revealer.add(ubox)
        inner.pack_start(self.u_revealer, False, False, 0)

        d_btn = Gtk.Button(label="Desktop  (D)")
        d_btn.get_style_context().add_class("rec-row")
        d_btn.get_child().set_xalign(0)
        d_btn.connect("clicked", lambda *_: (spawn_detached("wmctrl -k on || xdotool key super+d"), self.close_flyout()))
        inner.pack_start(d_btn, False, False, 0)

        self.connect("key-press-event", self._on_winx_key)

    def _open_u_submenu(self):
        self.u_submenu_open = True
        self.u_btn.get_style_context().add_class("accent-btn")
        self.u_revealer.set_reveal_child(True)

    def _on_winx_key(self, widget, event):
        ch = chr(Gdk.keyval_to_lower(event.keyval)) if 32 <= event.keyval <= 126 else ""
        if not ch:
            return False

        if not self.u_submenu_open:
            if ch == "u":
                self._open_u_submenu()
                return True
            if ch in self.key_actions:
                spawn_detached(self.key_actions[ch])
                self.close_flyout()
                return True
        else:
            # Second key after pressing 'U': U = Shut down, R = Restart, S = Sleep, I = Sign out!
            power_map = {
                "u": "systemctl poweroff || poweroff",
                "r": "systemctl reboot || reboot",
                "s": "systemctl suspend",
                "i": "xfce4-session-logout --logout --fast || xfce4-session-logout --logout",
            }
            if ch in power_map:
                spawn_detached(power_map[ch])
                self.close_flyout()
                return True
        return False


# ==============================================================================
#  7. WIDGETS BOARD (Win+W), SETTINGS (Win+I) & WINVER
# ==============================================================================
class WidgetsFlyout(BaseFlyout):
    def __init__(self):
        super().__init__(480, 620, align="left")
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(18)
        body.set_margin_bottom(18)
        body.set_margin_start(20)
        body.set_margin_end(20)
        card.pack_start(body, True, True, 0)

        now = get_display_now()
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        tl = Gtk.Label(xalign=0)
        tl.set_markup(f"<span size='15000' weight='700'>{now.strftime('%I:%M %p')}</span>")
        hdr.pack_start(tl, False, False, 0)
        dt_lbl = Gtk.Label(label=now.strftime("%A, %b %d"))
        dt_lbl.get_style_context().add_class("muted-label")
        hdr.pack_end(dt_lbl, False, False, 0)
        body.pack_start(hdr, False, False, 0)

        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hero.get_style_context().add_class("widget-subcard")
        hero.pack_start(make_win11_logo_drawing(36), False, False, 4)
        hvb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        h1 = Gtk.Label(xalign=0)
        h1.set_markup(f"<span size='11500' weight='700' color='#34D399'>{BRAND_EDITION}</span>")
        h2 = Gtk.Label(label="24°C • Mostly Clear  |  System Widgets", xalign=0)
        h2.get_style_context().add_class("muted-label")
        hvb.pack_start(h1, False, False, 0)
        hvb.pack_start(h2, False, False, 0)
        hero.pack_start(hvb, True, True, 0)
        body.pack_start(hero, False, False, 0)

        scard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scard.get_style_context().add_class("widget-subcard")
        st = Gtk.Label(label="System Performance", xalign=0)
        st.get_style_context().add_class("section-title")
        scard.pack_start(st, False, False, 0)

        cpu_p = psutil.cpu_percent(interval=0.02) if psutil else 16.0
        mem_p = psutil.virtual_memory().percent if psutil else 42.0
        dsk_p = psutil.disk_usage("/").percent if psutil else 35.0
        for name, pct in [("CPU Load", cpu_p), ("Memory (RAM)", mem_p), ("Disk (/)", dsk_p)]:
            r = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            rh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            rh.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            pl = Gtk.Label(label=f"{pct:.0f}%")
            pl.get_style_context().add_class("muted-label")
            rh.pack_end(pl, False, False, 0)
            pb = Gtk.ProgressBar()
            pb.set_fraction(min(1.0, max(0.0, pct / 100.0)))
            r.pack_start(rh, False, False, 0)
            r.pack_start(pb, False, False, 0)
            scard.pack_start(r, False, False, 0)

        tm_btn = Gtk.Button(label="📊  Open Task Manager & Live Graphs")
        tm_btn.get_style_context().add_class("accent-btn")
        tm_btn.connect("clicked", lambda *_: (spawn_detached(f"python3 '{os.path.abspath(__file__)}' taskmgr"), self.close_flyout()))
        scard.pack_start(tm_btn, False, False, 4)
        body.pack_start(scard, False, False, 0)

        ncard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        ncard.get_style_context().add_class("widget-subcard")
        nt = Gtk.Label(label="Quick Shortcuts", xalign=0)
        nt.get_style_context().add_class("section-title")
        ncard.pack_start(nt, False, False, 0)
        for k, v in [
            ("Win / Ctrl+Esc", "Start Menu"),
            ("Win + V  /  Win + .", "Clipboard History  /  Emoji"),
            ("Win + C  /  Hey Laptop", "Voice Assistant (EN + Urdu)"),
            ("Win + Tab  /  Ctrl+Shift+Esc", "Task View  /  Task Manager"),
            ("Win + A  /  Win + I", "Quick Settings  /  Settings"),
            ("Win + Shift + S", "Snipping Tool Screenshot"),
        ]:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            kl = Gtk.Label(label=k, xalign=0)
            kl.get_style_context().add_class("muted-label")
            row.pack_start(kl, True, True, 0)
            row.pack_end(Gtk.Label(label=v, xalign=1), False, False, 0)
            ncard.pack_start(row, False, False, 0)
        body.pack_start(ncard, False, False, 0)


class SettingsDialog(BaseFlyout):
    """Windows 11 Settings (Win+I): Scale (125%), Wallpaper, Search Style, Wi-Fi/BT."""

    def __init__(self, repo_root):
        super().__init__(640, 530, align="dialog", close_on_blur=False)
        self.repo_root = repo_root
        self.cfg = load_user_settings()

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(20)
        body.set_margin_bottom(18)
        body.set_margin_start(24)
        body.set_margin_end(24)
        card.pack_start(body, True, True, 0)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr.pack_start(make_win11_logo_drawing(30), False, False, 0)
        tl = Gtk.Label(label="Windows 11 Settings & Display Scale", xalign=0)
        tl.get_style_context().add_class("section-title")
        hdr.pack_start(tl, True, True, 0)
        mb = Gtk.Label(label=BRAND_AUTHOR)
        mb.get_style_context().add_class("muheeb-badge")
        hdr.pack_end(mb, False, False, 0)
        body.pack_start(hdr, False, False, 0)

        # Display Scale Selector (100% | 125% Recommended | 150%)
        dcard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        dcard.get_style_context().add_class("widget-subcard")
        dt = Gtk.Label(label="Display Scale & Layout", xalign=0)
        dt.get_style_context().add_class("section-title")
        dcard.pack_start(dt, False, False, 0)
        drow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cur_scale = int(self.cfg.get("scale_pct", 125))
        for pct, slbl in [(100, "100%"), (125, "125% (Recommended)"), (150, "150%")]:
            db = Gtk.Button(label=slbl)
            db._pct = pct
            db.get_style_context().add_class("accent-btn" if cur_scale == pct else "pill-btn")
            db.connect("clicked", self._set_scale, pct, drow)
            drow.pack_start(db, True, True, 0)
        dcard.pack_start(drow, False, False, 0)
        body.pack_start(dcard, False, False, 0)

        # Wallpaper Switcher
        wcard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        wcard.get_style_context().add_class("widget-subcard")
        wt = Gtk.Label(label="Desktop Wallpaper (Made by Muheeb)", xalign=0)
        wt.get_style_context().add_class("section-title")
        wcard.pack_start(wt, False, False, 0)
        wrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for lbl, fname in [("🌲 Dark Green Bloom (Default)", "win11-muheeb-dark.png"), ("🌿 Light Emerald Bloom", "win11-muheeb-light.png")]:
            wb = Gtk.Button(label=lbl)
            wb.get_style_context().add_class("pill-btn")
            wb.connect("clicked", self._set_wallpaper, fname)
            wrow.pack_start(wb, True, True, 0)
        wcard.pack_start(wrow, False, False, 0)
        body.pack_start(wcard, False, False, 0)

        # Taskbar Search Bar Customization
        scard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scard.get_style_context().add_class("widget-subcard")
        st = Gtk.Label(label="Taskbar Search Bar Style", xalign=0)
        st.get_style_context().add_class("section-title")
        scard.pack_start(st, False, False, 0)
        srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for sid, slbl in [("box", "Search Box"), ("compact", "Compact Pill"), ("icon", "Icon Only"), ("hidden", "Hidden")]:
            sb = Gtk.Button(label=slbl)
            sb.get_style_context().add_class("accent-btn" if self.cfg.get("search_style") == sid else "pill-btn")
            sb.connect("clicked", lambda _, s=sid: self._apply_search_style(s))
            srow.pack_start(sb, True, True, 0)
        scard.pack_start(srow, False, False, 0)
        body.pack_start(scard, False, False, 0)

        # Quick System Controls
        qrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        me = os.path.abspath(__file__)
        for lbl, cmd in [
            ("📶 Wi-Fi & Bluetooth", f"python3 '{me}' control"),
            ("🌐 Muheebbinnadeem.cv", "xdg-open 'https://muheebbinnadeem.cv'"),
            ("🖥️ XFCE Settings", "xfce4-settings-manager"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("pill-btn")
            b.connect("clicked", lambda _, c=cmd: (spawn_detached(c), self.close_flyout()))
            qrow.pack_start(b, True, True, 0)
        body.pack_start(qrow, False, False, 0)

        close_b = Gtk.Button(label="Close")
        close_b.set_halign(Gtk.Align.END)
        close_b.get_style_context().add_class("accent-btn")
        close_b.connect("clicked", lambda *_: self.close_flyout())
        body.pack_end(close_b, False, False, 0)

    def _set_scale(self, _, pct, container):
        self.cfg["scale_pct"] = pct
        save_user_settings(self.cfg)
        dpi = max(96, min(168, int(round(96 * pct / 100.0))))
        run_cmd(f"xfconf-query -c xsettings -p /Xft/DPI -n -t int -s {dpi}")
        for ch in container.get_children():
            ctx = ch.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if getattr(ch, "_pct", 0) == pct else "pill-btn")

    def _set_wallpaper(self, _, fname):
        wpath = os.path.join(self.repo_root, "wallpapers", fname)
        for prop in run_cmd("xfconf-query -c xfce4-desktop -l").splitlines():
            if prop.endswith("/last-image") or prop.endswith("/image-path"):
                run_cmd(f"xfconf-query -c xfce4-desktop -p '{prop}' -n -t string -s '{wpath}'")

    def _apply_search_style(self, sid):
        self.cfg["search_style"] = sid
        save_user_settings(self.cfg)


class WinverDialog(BaseFlyout):
    def __init__(self, repo_root):
        super().__init__(580, 480, align="dialog", close_on_blur=False)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(20)
        body.set_margin_bottom(18)
        body.set_margin_start(24)
        body.set_margin_end(24)
        card.pack_start(body, True, True, 0)

        lh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lh.set_halign(Gtk.Align.CENTER)
        lh.pack_start(make_win11_logo_drawing(40), False, False, 0)
        lt = Gtk.Label()
        lt.set_markup("<span size='20500' weight='700' color='#ECFDF5'>About &amp; Support Info</span>")
        lh.pack_start(lt, False, False, 0)
        body.pack_start(lh, False, False, 2)

        body.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Support & Account Card highlighted prominently
        acct_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        acct_card.get_style_context().add_class("widget-subcard")
        acct_lbl = Gtk.Label(xalign=0)
        acct_lbl.set_line_wrap(True)
        t_col = get_theme()["bright"]
        acct_lbl.set_markup(
            f"<span weight='700' size='11500' color='{t_col}'>{BRAND_EDITION}</span>\n"
            f"<span size='10200' color='#ECFDF5'>Author &amp; Developer: <b>{BRAND_AUTHOR}</b> (<i>Made by Muheeb</i>)</span>\n\n"
            "🏦 <b>Askari Bank Limited</b>\n"
            f"Account No: <span size='12500' weight='700' color='{t_col}'><tt>02110200000209</tt></span>\n"
            "💬 WhatsApp: <b><tt>0307 4171882</tt></b>   •   🌐 <b>Muheebbinnadeem.cv</b>"
        )
        acct_card.pack_start(acct_lbl, False, False, 0)

        cp_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cp_btn = Gtk.Button(label="📋 Copy Account No")
        cp_btn.get_style_context().add_class("accent-btn")
        cp_status = Gtk.Label(label="")
        cp_status.get_style_context().add_class("muted-label")
        cp_btn.connect(
            "clicked",
            lambda *_: (
                copy_text_to_system_clipboard("02110200000209"),
                cp_status.set_text("Copied!"),
            ),
        )
        cp_row.pack_start(cp_btn, False, False, 0)
        cp_row.pack_start(cp_status, False, False, 4)
        acct_card.pack_start(cp_row, False, False, 2)
        body.pack_start(acct_card, False, False, 0)

        # Live System Specs Card
        sys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sys_card.get_style_context().add_class("widget-subcard")
        host = socket.gethostname()
        ram_gb = f"{psutil.virtual_memory().total / (1024**3):.1f} GB RAM" if psutil else "Kali Linux"
        cores = f"{os.cpu_count() or 4} CPU Threads"
        sys_lbl = Gtk.Label(xalign=0)
        sys_lbl.set_markup(
            f"<span size='9800' color='#CFE3D9'><b>Device:</b> {GLib.markup_escape_text(host)}  •  {cores}  •  {ram_gb}\n"
            "<b>Edition:</b> Version 24H2 • 125% Scale (Kali GNU/Linux XFCE)</span>"
        )
        sys_card.pack_start(sys_lbl, False, False, 0)
        body.pack_start(sys_card, False, False, 0)

        brow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        web_b = Gtk.Button(label="🌐 Muheebbinnadeem.cv")
        web_b.get_style_context().add_class("pill-btn")
        web_b.connect("clicked", lambda *_: spawn_detached("xdg-open 'https://muheebbinnadeem.cv'"))
        brow.pack_start(web_b, False, False, 0)

        wa_b = Gtk.Button(label="💬 WhatsApp")
        wa_b.get_style_context().add_class("pill-btn")
        wa_b.connect("clicked", lambda *_: spawn_detached("xdg-open 'https://wa.me/923074171882'"))
        brow.pack_start(wa_b, False, False, 0)

        brow.pack_start(Gtk.Box(), True, True, 0)

        ok_b = Gtk.Button(label="OK")
        ok_b.set_size_request(96, 36)
        ok_b.get_style_context().add_class("accent-btn")
        ok_b.connect("clicked", lambda *_: self.close_flyout())
        brow.pack_end(ok_b, False, False, 0)
        body.pack_end(brow, False, False, 0)


def load_clipboard_data():
    default_data = {"pinned": [], "history": []}
    try:
        if os.path.isfile(CLIPBOARD_PATH):
            raw = json.load(open(CLIPBOARD_PATH, "r", encoding="utf-8"))
            if isinstance(raw, dict):
                return {
                    "pinned": raw.get("pinned", []) if isinstance(raw.get("pinned"), list) else [],
                    "history": raw.get("history", []) if isinstance(raw.get("history"), list) else [],
                }
    except Exception:
        pass
    return default_data


def save_clipboard_data(data):
    os.makedirs(os.path.dirname(CLIPBOARD_PATH), exist_ok=True)
    tmp_path = CLIPBOARD_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp_path, CLIPBOARD_PATH)


def record_clipboard_text(text):
    if not text or not text.strip():
        return False
    # Cap stored item size to 100 KB so huge copies never slow down JSON
    text = text[:102400]
    data = load_clipboard_data()
    now_ts = int(time.time())
    digest = hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()[:16]

    for item in data["pinned"]:
        if item.get("text") == text:
            item["ts"] = now_ts
            save_clipboard_data(data)
            return True

    data["history"] = [h for h in data["history"] if h.get("text") != text]
    data["history"].insert(0, {"id": f"{digest}-{now_ts}", "text": text, "ts": now_ts})
    data["history"] = data["history"][:30]
    save_clipboard_data(data)
    return True


def toggle_clipboard_pin(item_id):
    data = load_clipboard_data()
    for idx, item in enumerate(data["history"]):
        if item.get("id") == item_id:
            data["history"].pop(idx)
            data["pinned"].insert(0, item)
            save_clipboard_data(data)
            return True
    for idx, item in enumerate(data["pinned"]):
        if item.get("id") == item_id:
            data["pinned"].pop(idx)
            data["history"].insert(0, item)
            data["history"] = data["history"][:30]
            save_clipboard_data(data)
            return False
    return False


def delete_clipboard_item(item_id):
    data = load_clipboard_data()
    data["pinned"] = [p for p in data["pinned"] if p.get("id") != item_id]
    data["history"] = [h for h in data["history"] if h.get("id") != item_id]
    save_clipboard_data(data)


def clear_unpinned_clipboard():
    data = load_clipboard_data()
    data["history"] = []
    save_clipboard_data(data)


def copy_text_to_system_clipboard(text):
    try:
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(text, -1)
        cb.store()
    except Exception:
        pass
    try:
        subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=text.encode("utf-8", errors="ignore"),
            timeout=0.6,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def paste_into_previous_window():
    try:
        wid = run_cmd("xdotool getactivewindow").strip()
        wcls = run_cmd(f"xprop -id {wid} WM_CLASS 2>/dev/null").lower() if wid else ""
        is_term = any(t in wcls for t in ("terminal", "kitty", "alacritty", "urxvt", "xterm", "konsole"))
        combo = "ctrl+shift+v" if is_term else "ctrl+v"
        subprocess.run(
            ["xdotool", "key", "--clearmodifiers", combo],
            timeout=0.6,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


class ClipboardFlyout(BaseFlyout):
    """Windows 11 Clipboard History (Win + V) & Emoji Picker (Win + .) with Pin/Unpin, Search & Click-to-Paste."""

    EMOJI_CATS = [
        ("Smileys", ["😀", "😂", "🥰", "😎", "🤩", "🤔", "😅", "😭", "🙏", "👍", "🔥", "❤️", "💯", "✨", "🎉", "👏"]),
        ("Work & Tech", ["💻", "🖥️", "📱", "⌨️", "🖱️", "🔒", "🔑", "🛡️", "📦", "🚀", "⚡", "⚙️", "📁", "📋", "🔍", "📊"]),
        ("Status & Arrows", ["✅", "❌", "⚠️", "ℹ️", "📌", "🔔", "🔄", "⬇️", "⬆️", "➡️", "⬅️", "⭐", "💎", "🌙", "☀️", "💚"]),
    ]

    def __init__(self, initial_tab="clipboard"):
        super().__init__(432, 540, align="center")
        self.active_tab = initial_tab
        # Sync latest clipboard text before rendering so immediate Win+V never misses latest Ctrl+C / Ctrl+X
        try:
            cur_text = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
            if cur_text:
                record_clipboard_text(cur_text)
        except Exception:
            pass

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("mica-card")
        self.add(card)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(14)
        body.set_margin_bottom(10)
        body.set_margin_start(16)
        body.set_margin_end(16)
        card.pack_start(body, True, True, 0)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_lbl = Gtk.Label(xalign=0)
        title_lbl.set_markup("<span size='12800' weight='700' color='#ECFDF5'>Clipboard</span>")
        hdr.pack_start(title_lbl, False, False, 0)

        self.tab_clip = Gtk.Button(label="📋 Clipboard")
        self.tab_clip.get_style_context().add_class("tab-active" if initial_tab == "clipboard" else "tab-inactive")
        self.tab_clip.connect("clicked", lambda *_: self._switch_tab("clipboard"))
        hdr.pack_start(self.tab_clip, False, False, 2)

        self.tab_emoji = Gtk.Button(label="😊 Emoji")
        self.tab_emoji.get_style_context().add_class("tab-active" if initial_tab == "emoji" else "tab-inactive")
        self.tab_emoji.connect("clicked", lambda *_: self._switch_tab("emoji"))
        hdr.pack_start(self.tab_emoji, False, False, 0)

        self.clr_btn = Gtk.Button(label="Clear all")
        self.clr_btn.set_tooltip_text("Clear unpinned items (keeps pinned items)")
        self.clr_btn.get_style_context().add_class("pill-btn")
        self.clr_btn.connect("clicked", lambda *_: (clear_unpinned_clipboard(), self._rebuild_items()))
        hdr.pack_end(self.clr_btn, False, False, 0)
        body.pack_start(hdr, False, False, 0)

        # Quick filter search bar
        self.filter_entry = Gtk.Entry()
        self.filter_entry.set_placeholder_text("Filter copied text...")
        self.filter_entry.get_style_context().add_class("inline-entry")
        self.filter_entry.connect("changed", lambda *_: self._rebuild_items())
        body.pack_start(self.filter_entry, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sc.add(self.list_box)
        self.stack.add_named(sc, "clipboard")

        esc = Gtk.ScrolledWindow()
        esc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        ebox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for cat, ems in self.EMOJI_CATS:
            cl = Gtk.Label(label=cat, xalign=0)
            cl.get_style_context().add_class("section-title")
            ebox.pack_start(cl, False, False, 0)
            grid = Gtk.Grid()
            grid.set_column_spacing(4)
            grid.set_row_spacing(4)
            for idx, em in enumerate(ems):
                eb = Gtk.Button(label=em)
                eb.get_style_context().add_class("app-tile")
                eb.connect("clicked", lambda _, ch=em: self._select_and_paste(ch, record=False))
                grid.attach(eb, idx % 8, idx // 8, 1, 1)
            ebox.pack_start(grid, False, False, 0)
        esc.add(ebox)
        self.stack.add_named(esc, "emoji")
        body.pack_start(self.stack, True, True, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.get_style_context().add_class("mica-footer")
        f_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        f_inner.set_margin_top(9)
        f_inner.set_margin_bottom(9)
        f_inner.set_margin_start(16)
        f_inner.set_margin_end(16)
        footer.pack_start(f_inner, True, True, 0)
        hint = Gtk.Label(xalign=0)
        hint.set_markup("<span size='9200' color='#9EB3A8'>Click item to paste • Pin keeps text saved across clears</span>")
        f_inner.pack_start(hint, True, True, 0)
        card.pack_end(footer, False, False, 0)

        self._rebuild_items()
        GLib.idle_add(lambda: (self._switch_tab(initial_tab), False)[1])

    def _switch_tab(self, name):
        self.active_tab = name
        for btn, k in ((self.tab_clip, "clipboard"), (self.tab_emoji, "emoji")):
            ctx = btn.get_style_context()
            ctx.remove_class("tab-active")
            ctx.remove_class("tab-inactive")
            ctx.add_class("tab-active" if name == k else "tab-inactive")
        self.stack.set_visible_child_name(name)
        self.clr_btn.set_visible(name == "clipboard")
        self.filter_entry.set_visible(name == "clipboard")

    @staticmethod
    def _format_age(ts):
        diff = max(0, int(time.time()) - int(ts or 0))
        if diff < 60:
            return "Just now"
        if diff < 3600:
            return f"{diff // 60}m ago"
        if diff < 86400:
            return f"{diff // 3600}h ago"
        return datetime.datetime.fromtimestamp(ts).strftime("%b %d")

    def _make_entry_card(self, item, is_pinned):
        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        outer.get_style_context().add_class("clip-card-pinned" if is_pinned else "clip-card")

        text = item.get("text", "")
        iid = item.get("id", "")
        clean_preview = " ".join(text.strip().splitlines())
        if len(clean_preview) > 135:
            clean_preview = clean_preview[:132] + "..."

        copy_btn = Gtk.Button()
        copy_btn.set_relief(Gtk.ReliefStyle.NONE)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        txt_lbl = Gtk.Label(xalign=0)
        txt_lbl.set_line_wrap(True)
        txt_lbl.set_lines(3)
        txt_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        txt_lbl.set_max_width_chars(38)
        txt_lbl.set_markup(f"<span size='10000' color='#ECFDF5'>{GLib.markup_escape_text(clean_preview)}</span>")
        vb.pack_start(txt_lbl, False, False, 0)

        meta = f"📌 Pinned • {len(text)} chars" if is_pinned else f"{self._format_age(item.get('ts'))} • {len(text)} chars"
        meta_lbl = Gtk.Label(xalign=0)
        meta_lbl.set_markup(f"<span size='8600' color='#6EE7B7'>{GLib.markup_escape_text(meta)}</span>" if is_pinned else f"<span size='8600' color='#9EB3A8'>{GLib.markup_escape_text(meta)}</span>")
        vb.pack_start(meta_lbl, False, False, 0)

        copy_btn.add(vb)
        copy_btn.connect("clicked", lambda _, t=text: self._select_and_paste(t))
        outer.pack_start(copy_btn, True, True, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        btns.set_valign(Gtk.Align.CENTER)

        pin_btn = Gtk.Button(label="📌" if not is_pinned else "Unpin")
        pin_btn.set_tooltip_text("Unpin from clipboard" if is_pinned else "Pin to clipboard")
        pin_btn.get_style_context().add_class("clip-pin-active" if is_pinned else "clip-icon-btn")
        pin_btn.connect("clicked", lambda _, i=iid: (toggle_clipboard_pin(i), self._rebuild_items()))
        btns.pack_start(pin_btn, False, False, 0)

        del_btn = Gtk.Button(label="✕")
        del_btn.set_tooltip_text("Delete item")
        del_btn.get_style_context().add_class("clip-icon-btn")
        del_btn.connect("clicked", lambda _, i=iid: (delete_clipboard_item(i), self._rebuild_items()))
        btns.pack_start(del_btn, False, False, 0)

        outer.pack_end(btns, False, False, 0)
        return outer

    def _rebuild_items(self):
        for ch in self.list_box.get_children():
            self.list_box.remove(ch)

        data = load_clipboard_data()
        q = self.filter_entry.get_text().strip().lower() if hasattr(self, "filter_entry") else ""
        pinned = [x for x in data.get("pinned", []) if not q or q in x.get("text", "").lower()]
        history = [x for x in data.get("history", []) if not q or q in x.get("text", "").lower()]

        if pinned:
            plbl = Gtk.Label(xalign=0)
            plbl.set_markup(f"<span size='9400' weight='700' color='{get_theme()['bright']}'>PINNED ITEMS</span>")
            self.list_box.pack_start(plbl, False, False, 0)
            for item in pinned:
                self.list_box.pack_start(self._make_entry_card(item, True), False, False, 0)

        if history:
            hlbl = Gtk.Label(xalign=0)
            hlbl.set_markup("<span size='9400' weight='700' color='#9EB3A8'>RECENT COPIES &amp; CUTS</span>")
            hlbl.set_margin_top(4 if pinned else 0)
            self.list_box.pack_start(hlbl, False, False, 0)
            for item in history:
                self.list_box.pack_start(self._make_entry_card(item, False), False, False, 0)

        if not pinned and not history:
            empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            empty.set_margin_top(70)
            e1 = Gtk.Label()
            e1.set_markup("<span size='12500' weight='700' color='#ECFDF5'>Nothing in clipboard yet</span>")
            e2 = Gtk.Label()
            e2.set_line_wrap(True)
            e2.set_markup("<span size='9800' color='#9EB3A8'>Copy (Ctrl+C) or Cut (Ctrl+X) any text anywhere.\nPress Win+V anytime to reuse or pin it.</span>")
            empty.pack_start(e1, False, False, 0)
            empty.pack_start(e2, False, False, 0)
            self.list_box.pack_start(empty, False, False, 0)

        self.list_box.show_all()

    def _select_and_paste(self, text, record=True):
        copy_text_to_system_clipboard(text)
        if record:
            record_clipboard_text(text)
        self.close_flyout()
        GLib.timeout_add(130, lambda: (paste_into_previous_window(), False)[1])


class PowerSignOutOverlay(Gtk.Window):
    """Authentic Windows 11 Full-Screen Sign-Out, Lock, Restart & Shut Down Overlay with spinner."""

    def __init__(self, on_close=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.set_title("Windows 11 Power")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)
        self._busy = False
        self._angle = 0.0
        self._spin_id = None

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        mx, my, mw, mh = get_primary_geometry()
        self.set_default_size(mw, mh)
        self.set_size_request(mw, mh)
        self.move(mx, my)

        self.connect("draw", self._draw_backdrop)
        self.connect("key-press-event", self._on_key)
        self.connect("delete-event", lambda *_: (self._finish(), True)[1])

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.add(self.stack)

        # Page 1: Windows 11 Lock / Sign-Out / Power Selection
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        main_box.set_halign(Gtk.Align.CENTER)
        main_box.set_valign(Gtk.Align.CENTER)

        now = get_display_now()
        clk = Gtk.Label()
        clk.set_markup(
            f"<span size='44000' weight='700' color='#FFFFFF'>{now.strftime('%I:%M').lstrip('0')}</span>\n"
            f"<span size='14000' color='#D1FAE5'>{now.strftime('%A, %B %d')}</span>"
        )
        clk.set_justify(Gtk.Justification.CENTER)
        main_box.pack_start(clk, False, False, 6)

        user_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        user_card.get_style_context().add_class("mica-card")
        user_card.set_size_request(560, -1)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        inner.set_margin_top(26)
        inner.set_margin_bottom(24)
        inner.set_margin_start(28)
        inner.set_margin_end(28)
        user_card.pack_start(inner, True, True, 0)

        uname = getpass.getuser()
        avatar = Gtk.DrawingArea()
        avatar.set_size_request(82, 82)
        avatar.set_halign(Gtk.Align.CENTER)
        def _draw_av(_, ctx):
            t = get_theme()
            r, g, b = t["accent_f"]
            ctx.arc(41, 41, 38, 0, 6.283)
            ctx.set_source_rgba(r, g, b, 0.25)
            ctx.fill_preserve()
            ctx.set_line_width(2.2)
            ctx.set_source_rgba(r, g, b, 0.90)
            ctx.stroke()
            ctx.set_source_rgba(0.96, 0.99, 0.98, 0.96)
            ctx.arc(41, 31, 12, 0, 6.283)
            ctx.fill()
            ctx.arc(41, 66, 20, 3.65, 5.77)
            ctx.fill()
            return False
        avatar.connect("draw", _draw_av)
        inner.pack_start(avatar, False, False, 0)

        ulbl = Gtk.Label()
        ulbl.set_markup(
            f"<span size='16500' weight='700' color='#FFFFFF'>{GLib.markup_escape_text(uname)}</span>\n"
            f"<span size='9800' color='#9EB3A8'>Windows 11 Pro  •  {GLib.markup_escape_text(get_theme()['name'])} Edition</span>"
        )
        ulbl.set_justify(Gtk.Justification.CENTER)
        inner.pack_start(ulbl, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        actions = [
            ("🔒\nLock", "Locking screen...", "xflock4 || dm-tool lock", False),
            ("🚪\nSign out", "Signing out...", "xfce4-session-logout --logout --fast || xfce4-session-logout --logout", True),
            ("🌙\nSleep", "Going to sleep...", "systemctl suspend || loginctl suspend || pm-suspend", True),
            ("🔄\nRestart", "Restarting...", "systemctl reboot || loginctl reboot || reboot", True),
            ("⏻\nShut down", "Shutting down...", "systemctl poweroff || loginctl poweroff || poweroff", True),
        ]
        for lbl, msg, cmd, show_spin in actions:
            b = Gtk.Button(label=lbl)
            b.set_size_request(94, 72)
            b.get_style_context().add_class("qs-tile")
            b.connect("clicked", lambda _, m=msg, c=cmd, sp=show_spin: self._trigger(m, c, sp))
            row.pack_start(b, True, True, 0)
        inner.pack_start(row, False, False, 4)

        cancel_b = Gtk.Button(label="Cancel  (Esc)")
        cancel_b.set_halign(Gtk.Align.CENTER)
        cancel_b.set_size_request(140, 36)
        cancel_b.get_style_context().add_class("pill-btn")
        cancel_b.connect("clicked", lambda *_: self._finish())
        inner.pack_start(cancel_b, False, False, 2)

        main_box.pack_start(user_card, False, False, 0)
        self.stack.add_named(main_box, "menu")

        # Page 2: Windows 11 Animated Spinner ("Signing out..." / "Shutting down...")
        spin_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        spin_box.set_halign(Gtk.Align.CENTER)
        spin_box.set_valign(Gtk.Align.CENTER)
        self.spinner_area = Gtk.DrawingArea()
        self.spinner_area.set_size_request(64, 64)
        self.spinner_area.connect("draw", self._draw_spinner)
        spin_box.pack_start(self.spinner_area, False, False, 0)
        self.spin_lbl = Gtk.Label()
        self.spin_lbl.set_markup("<span size='16000' weight='600' color='#FFFFFF'>Signing out...</span>")
        spin_box.pack_start(self.spin_lbl, False, False, 0)
        self.stack.add_named(spin_box, "spinner")

    def _draw_backdrop(self, _, ctx):
        t = get_theme()
        r, g, b, _ = t["bar_bg"]
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(r * 0.85, g * 0.85, b * 0.85, 0.90)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        return False

    def _draw_spinner(self, _, ctx):
        cx, cy = 32.0, 32.0
        r, g, b = get_theme()["accent_f"]
        for i in range(6):
            ang = self._angle - i * 0.48
            x = cx + 22.0 * math.cos(ang)
            y = cy + 22.0 * math.sin(ang)
            alpha = max(0.15, 1.0 - i * 0.15)
            ctx.set_source_rgba(r, g, b, alpha)
            ctx.arc(x, y, 3.6 - i * 0.25, 0, 6.283)
            ctx.fill()
        return False

    def _tick_spin(self):
        self._angle += 0.22
        self.spinner_area.queue_draw()
        return self._busy

    def _trigger(self, msg, cmd, show_spin):
        if self._busy:
            return
        if not show_spin:
            self._finish()
            spawn_detached(cmd)
            return
        self._busy = True
        self.spin_lbl.set_markup(f"<span size='17000' weight='600' color='#FFFFFF'>{GLib.markup_escape_text(msg)}</span>")
        self.stack.set_visible_child_name("spinner")
        self._spin_id = GLib.timeout_add(32, self._tick_spin)
        GLib.timeout_add(850, lambda: (spawn_detached(cmd), self._finish(), False)[2])

    def _on_key(self, _, ev):
        if ev.keyval == Gdk.KEY_Escape and not self._busy:
            self._finish()
            return True
        return False

    def _finish(self):
        self._busy = False
        if self._spin_id:
            GLib.source_remove(self._spin_id)
            self._spin_id = None
        self.hide()
        if self.on_close:
            self.on_close()

    def present_win(self):
        self._busy = False
        self.show_all()
        self.stack.set_visible_child_name("menu")
        self.present_with_time(Gdk.CURRENT_TIME)


class ShellDaemon:
    """Persistent resident Windows 11 shell server for <15ms instant flyout & app opening."""

    def __init__(self, repo_root):
        self.repo_root = repo_root
        self.active_flyout = None
        self.active_mode = None
        self.taskview_win = None
        self.taskmgr_win = None
        self.settings_win = None
        self.installer_win = None
        self.power_win = None
        self._last_clip_hash = ""
        self._clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self._clipboard.connect("owner-change", lambda *_: self._poll_clipboard())
        GLib.timeout_add(900, self._poll_clipboard_timer)
        # Pre-warm app list in background immediately at daemon boot
        threading.Thread(target=get_all_apps, daemon=True).start()
        if load_user_settings().get("auto_time", True):
            sync_internet_time_async(interactive_auth=False)

    def _poll_clipboard_timer(self):
        self._poll_clipboard()
        return True

    def _poll_clipboard(self):
        try:
            self._clipboard.request_text(self._on_clip_text)
        except Exception:
            pass

    def _on_clip_text(self, _cb, text):
        if not text or not text.strip():
            return
        h = hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()
        if h != self._last_clip_hash:
            self._last_clip_hash = h
            record_clipboard_text(text)

    def _clear_flyout(self):
        if self.active_flyout is not None:
            try:
                self.active_flyout.destroy()
            except Exception:
                pass
            self.active_flyout = None
        self.active_mode = None

    def dispatch(self, mode):
        # Toggle full-window apps cleanly
        if mode == "taskview":
            self._clear_flyout()
            if self.taskview_win and self.taskview_win.get_visible():
                self.taskview_win.hide()
                return
            if not self.taskview_win:
                self.taskview_win = TaskViewOverlay(lambda: None)
            self.taskview_win.refresh()
            self.taskview_win.present_with_time(Gdk.CURRENT_TIME)
            return

        if mode == "taskmgr":
            self._clear_flyout()
            if not self.taskmgr_win:
                self.taskmgr_win = TaskManagerWindow(lambda: None)
            self.taskmgr_win.present_win()
            return

        if mode in ("settings", "controlpanel", "time"):
            self._clear_flyout()
            tab_map = {"settings": "system", "controlpanel": "controlpanel", "time": "time"}
            if not self.settings_win:
                self.settings_win = SettingsControlWindow(self.repo_root, lambda: None, tab_map[mode])
                self.settings_win.present_win(tab_map[mode])
            else:
                self.settings_win.present_win(tab_map[mode])
            return

        if mode == "installapp":
            self._clear_flyout()
            if not self.installer_win:
                self.installer_win = AppInstallerWindow(lambda: None)
            self.installer_win.present_win()
            return

        if mode == "power":
            self._clear_flyout()
            if not self.power_win:
                self.power_win = PowerSignOutOverlay(lambda: None)
            self.power_win.present_win()
            return

        if mode == "voice":
            self._clear_flyout()
            voice_py = os.path.join(self.repo_root, "shell", "win11_voice.py")
            spawn_detached(f"python3 '{voice_py}' toggle")
            return

        # Toggle off if same flyout is currently open
        if self.active_flyout is not None and self.active_flyout.get_visible() and self.active_mode == mode:
            self._clear_flyout()
            return

        self._clear_flyout()
        win = build_flyout_for_mode(mode, self.repo_root)
        self.active_flyout = win
        self.active_mode = mode
        win.connect("destroy", lambda *_: self._on_flyout_closed(win))
        win.show_flyout()

    def _on_flyout_closed(self, win):
        if self.active_flyout is win:
            self.active_flyout = None
            self.active_mode = None


def build_flyout_for_mode(mode, repo_root):
    if mode == "start":
        return StartMenuFlyout(repo_root)
    if mode == "search":
        return CustomizableSearchFlyout()
    if mode == "control":
        return ControlCenterFlyout()
    if mode == "notifications":
        return NotificationCalendarFlyout()
    if mode == "widgets":
        return WidgetsFlyout()
    if mode == "snip":
        return SnippingToolOverlay()
    if mode == "run":
        return RunDialog()
    if mode == "winx":
        return WinXMenu()
    if mode == "clipboard":
        return ClipboardFlyout("clipboard")
    if mode == "emoji":
        return ClipboardFlyout("emoji")
    if mode == "winver":
        return WinverDialog(repo_root)
    return StartMenuFlyout(repo_root)


def try_send_to_daemon(mode):
    if not os.path.exists(SOCK_PATH):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.8)
            s.connect(SOCK_PATH)
            s.sendall(mode.encode("utf-8"))
        return True
    except Exception:
        return False


def run_daemon(repo_root):
    global _DAEMON_MODE
    _DAEMON_MODE = True
    try:
        if os.path.exists(SOCK_PATH):
            os.remove(SOCK_PATH)
    except OSError:
        pass

    daemon = ShellDaemon(repo_root)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK_PATH)
    srv.listen(16)

    def _accept_loop():
        while True:
            try:
                conn, _ = srv.accept()
                data = conn.recv(128).decode("utf-8", errors="ignore").strip()
                conn.close()
                if data:
                    GLib.idle_add(daemon.dispatch, data)
            except Exception:
                break

    threading.Thread(target=_accept_loop, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())
    Gtk.main()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    keep_open = "--keep-open" in sys.argv
    if mode == "snip-full":
        take_snip("fullscreen")
        return
    if mode == "voice":
        voice_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "win11_voice.py")
        subprocess.Popen(["python3", voice_py, "toggle"], start_new_session=True)
        return

    provider = Gtk.CssProvider()
    provider.load_from_data(theme_css(SHELL_CSS))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if mode in ("--daemon", "daemon"):
        run_daemon(repo_root)
        return

    # Fast path (<1ms!): route through resident Shell Daemon unless --keep-open test flag is passed
    if not keep_open and try_send_to_daemon(mode):
        return

    handle_single_instance(mode)
    if mode == "taskview":
        win = TaskViewOverlay(lambda: Gtk.main_quit())
        win.show_all()
        win.present_with_time(Gdk.CURRENT_TIME)
    elif mode == "taskmgr":
        win = TaskManagerWindow(lambda: Gtk.main_quit())
        win.present_win()
    elif mode == "installapp":
        win = AppInstallerWindow(lambda: Gtk.main_quit())
        win.present_win()
    elif mode == "power":
        win = PowerSignOutOverlay(lambda: Gtk.main_quit())
        win.present_win()
    elif mode in ("settings", "controlpanel", "time"):
        tab_map = {"settings": "system", "controlpanel": "controlpanel", "time": "time"}
        win = SettingsControlWindow(repo_root, lambda: Gtk.main_quit(), tab_map[mode])
        win.present_win(tab_map[mode])
    elif mode == "voice":
        voice_py = os.path.join(repo_root, "shell", "win11_voice.py")
        spawn_detached(f"python3 '{voice_py}' toggle")
        return
    else:
        win = build_flyout_for_mode(mode, repo_root)
        if keep_open:
            win._keep_open = True
        win.show_flyout()

    signal.signal(signal.SIGTERM, lambda *_: (cleanup_state(), Gtk.main_quit()))
    Gtk.main()


if __name__ == "__main__":
    main()
