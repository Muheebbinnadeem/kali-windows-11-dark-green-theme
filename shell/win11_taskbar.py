#!/usr/bin/env python3
"""
Native Windows 11 Pro Taskbar Engine — Enhanced Edition
Features:
  - Spacious +1 Taskbar Size (66px Height, 34px Icons, 56x54 Slots)
  - Dynamic Pin / Unpin Apps to Taskbar (~/.config/win11-muheeb/pinned_apps.json)
  - Windows 11 Hover Window Thumbnail Previews (shows 1, 2, or more open tabs/windows!)
  - Voice Assistant Orb Trigger Button (English + Urdu Siri-like "Hey Laptop")
  - Direct Unix-socket IPC to resident win11_shell.py --daemon (<1ms response)
  - Non-blocking background status polling & NTP-adjusted clock
"""
import datetime
import json
import math
import os
import signal
import socket
import subprocess
import sys
import threading
from zoneinfo import ZoneInfo

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango, Wnck

try:
    import psutil
except ImportError:
    psutil = None

from win11_theme import apply_accent_theme, get_theme, get_theme_name, get_themed_icon_path, theme_css

# +1 Notch Larger Windows 11 Taskbar Metrics
BAR_HEIGHT = 66
SLOT_W = 56
SLOT_H = 54
ICON_PX = 34

RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR", f"/tmp/win11-{os.getuid()}")
SHELL_SOCK = os.path.join(RUNTIME_DIR, "win11_shell.sock")
VOICE_SOCK = os.path.join(RUNTIME_DIR, "win11_voice.sock")
CONFIG_DIR = os.path.expanduser("~/.config/win11-muheeb")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.json")
PINNED_PATH = os.path.join(CONFIG_DIR, "pinned_apps.json")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL_PY = os.path.join(REPO_ROOT, "shell", "win11_shell.py")
VOICE_PY = os.path.join(REPO_ROOT, "shell", "win11_voice.py")
ICONS_DIR = os.path.join(REPO_ROOT, "assets", "icons")

TASKBAR_CSS = b"""
* {
    font-family: "Inter", "Segoe UI", sans-serif;
    outline: none;
}
window.win11-dock, window.win11-preview-popup {
    background-color: transparent;
}
.preview-card-bg {
    background-color: rgba(13, 23, 18, 0.97);
    border: 1px solid rgba(52, 211, 153, 0.32);
    border-radius: 12px;
    color: #ECFDF5;
}
.preview-tile {
    background-color: rgba(24, 39, 32, 0.92);
    border: 1px solid rgba(52, 211, 153, 0.18);
    border-radius: 8px;
    padding: 8px;
    color: #ECFDF5;
}
.preview-tile:hover {
    background-color: rgba(16, 185, 129, 0.22);
    border-color: #34D399;
}
.preview-close {
    background-color: rgba(40, 60, 50, 0.85);
    border: none;
    border-radius: 5px;
    padding: 2px 7px;
    color: #ECFDF5;
    font-size: 9pt;
}
.preview-close:hover {
    background-color: #DC2626;
    color: #FFFFFF;
}
menu {
    background-color: #14221C;
    border: 1px solid rgba(52, 211, 153, 0.32);
    border-radius: 8px;
    padding: 6px;
    color: #ECFDF5;
    font-size: 11pt;
}
menuitem {
    border-radius: 5px;
    padding: 8px 14px;
}
menuitem:hover {
    background-color: rgba(16, 185, 129, 0.28);
    color: #FFFFFF;
}
"""

DEFAULT_PINNED = [
    {
        "id": "explorer",
        "title": "File Explorer",
        "match": ["thunar", "org.xfce.thunar", "nautilus"],
        "icons": [os.path.join(ICONS_DIR, "win11-explorer.svg"), "system-file-manager"],
        "cmd": "thunar",
    },
    {
        "id": "terminal",
        "title": "Terminal",
        "match": ["qterminal", "xfce4-terminal", "kitty", "alacritty", "gnome-terminal"],
        "icons": [os.path.join(ICONS_DIR, "win11-terminal.svg"), "utilities-terminal"],
        "cmd": "qterminal || xfce4-terminal || x-terminal-emulator",
    },
    {
        "id": "browser",
        "title": "Brave Browser",
        "match": ["brave-browser", "brave", "firefox", "firefox-esr", "chromium"],
        "icons": ["brave-browser", "firefox-esr", "web-browser"],
        "cmd": "brave-browser || firefox || x-www-browser",
    },
    {
        "id": "vscode",
        "title": "Visual Studio Code",
        "match": ["com.microsoft.vscode", "code", "vscodium", "antigravity"],
        "icons": [os.path.join(ICONS_DIR, "win11-vscode.svg"), "com.visualstudio.code"],
        "cmd": "code",
    },
    {
        "id": "store",
        "title": "App Installer",
        "match": ["app installer"],
        "icons": [os.path.join(ICONS_DIR, "win11-store.svg"), "system-software-install"],
        "cmd": None,
        "shell_mode": "installapp",
    },
    {
        "id": "settings",
        "title": "Settings",
        "match": ["settings & control panel"],
        "icons": [os.path.join(ICONS_DIR, "win11-settings.svg"), "preferences-system"],
        "cmd": None,
        "shell_mode": "settings",
    },
]


def spawn(cmd):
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


def trigger_shell(mode):
    if os.path.exists(SHELL_SOCK):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.4)
                s.connect(SHELL_SOCK)
                s.sendall(mode.encode("utf-8"))
            return
        except Exception:
            pass
    spawn(f"python3 '{SHELL_PY}' {mode}")


def trigger_voice():
    if os.path.exists(VOICE_SOCK):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(0.4)
                s.connect(VOICE_SOCK)
                s.sendall(b"toggle")
            return
        except Exception:
            pass
    spawn(f"python3 '{VOICE_PY}' listen")


def run_short(cmd):
    try:
        return subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=1.0
        ).stdout.strip()
    except Exception:
        return ""


def load_settings():
    defaults = {
        "search_style": "box",
        "search_label": "Search",
        "search_gleam": True,
        "timezone": "",
        "ntp_offset_sec": 0,
    }
    try:
        if os.path.isfile(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                defaults.update(json.load(f))
    except Exception:
        pass
    return defaults


def load_pinned_apps():
    try:
        if os.path.isfile(PINNED_PATH):
            data = json.load(open(PINNED_PATH, "r", encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    save_pinned_apps(DEFAULT_PINNED)
    return list(DEFAULT_PINNED)


def save_pinned_apps(pinned_list):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(PINNED_PATH, "w", encoding="utf-8") as f:
        json.dump(pinned_list, f, indent=2)


def get_display_now():
    cfg = load_settings()
    offset = float(cfg.get("ntp_offset_sec", 0) or 0)
    tz_name = cfg.get("timezone", "")
    ts = datetime.datetime.now().timestamp() + offset
    try:
        if tz_name:
            return datetime.datetime.fromtimestamp(ts, tz=ZoneInfo(tz_name))
    except Exception:
        pass
    return datetime.datetime.fromtimestamp(ts)


def rounded_rect(ctx, x, y, w, h, r):
    if w <= 0 or h <= 0:
        return
    r = min(r, w / 2.0, h / 2.0)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def load_scaled_pixbuf(candidates, size=ICON_PX):
    theme = Gtk.IconTheme.get_default()
    for c in candidates:
        if not c:
            continue
        c_path = get_themed_icon_path(c) if os.path.isfile(c) else c
        if os.path.isfile(c_path):
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(c_path, size, size, True)
            except Exception:
                pass
        if theme.has_icon(c):
            try:
                return theme.load_icon(c, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except Exception:
                pass
    try:
        return theme.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
    except Exception:
        return None


# ==============================================================================
#  WINDOWS 11 TASKBAR HOVER WINDOW THUMBNAIL PREVIEW POPUP
# ==============================================================================
class TaskbarPreviewPopup(Gtk.Window):
    """Floating Windows 11 thumbnail strip shown on mouse hover over any open app."""

    def __init__(self, wnck_screen):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.wnck_screen = wnck_screen
        self.get_style_context().add_class("win11-preview-popup")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_keep_above(True)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.thumb_cache = {}
        self.pointer_inside = False
        self._hide_timer = None
        self.current_slot = None

        self.connect("draw", self._transparent_bg)
        self.connect("enter-notify-event", self._on_enter)
        self.connect("leave-notify-event", self._on_leave)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)

        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.preview_box.get_style_context().add_class("preview-card-bg")
        self.preview_box.set_margin_top(0)
        self.add(self.preview_box)

    def _transparent_bg(self, _, ctx):
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        return False

    def _on_enter(self, *_):
        self.pointer_inside = True
        if self._hide_timer:
            GLib.source_remove(self._hide_timer)
            self._hide_timer = None
        return False

    def _on_leave(self, _, event):
        # Ignore internal crossing into child widgets inside the popup
        if event.detail == Gdk.NotifyType.INFERIOR:
            return False
        self.pointer_inside = False
        self.schedule_hide()
        return False

    def schedule_hide(self):
        if self._hide_timer:
            GLib.source_remove(self._hide_timer)
        self._hide_timer = GLib.timeout_add(240, self._maybe_hide)

    def _maybe_hide(self):
        self._hide_timer = None
        if not self.pointer_inside and (not self.current_slot or not self.current_slot.hovered):
            self.hide()
            self.current_slot = None
        return False

    def _capture_thumb(self, wnck_win, tw=224, th=132):
        xid = wnck_win.get_xid()
        if not wnck_win.is_minimized():
            try:
                disp = Gdk.Display.get_default()
                gwin = GdkX11.X11Window.foreign_new_for_display(disp, xid)
                if gwin:
                    ww = gwin.get_width()
                    wh = gwin.get_height()
                    if ww > 20 and wh > 20:
                        pb = Gdk.pixbuf_get_from_window(gwin, 0, 0, ww, wh)
                        if pb:
                            scaled = pb.scale_simple(tw, th, GdkPixbuf.InterpType.BILINEAR)
                            self.thumb_cache[xid] = scaled
                            return scaled
            except Exception:
                pass
        return self.thumb_cache.get(xid)

    def show_for_slot(self, slot, windows):
        if self._hide_timer:
            GLib.source_remove(self._hide_timer)
            self._hide_timer = None
        if not windows:
            self.hide()
            return

        self.current_slot = slot
        for ch in self.preview_box.get_children():
            self.preview_box.remove(ch)

        inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        inner.set_margin_top(10)
        inner.set_margin_bottom(10)
        inner.set_margin_start(10)
        inner.set_margin_end(10)
        self.preview_box.pack_start(inner, True, True, 0)

        for w in windows[:5]:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.get_style_context().add_class("preview-tile")
            card.set_size_request(240, 174)

            # Top row: App Icon + Title + Close X
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            ic_pb = w.get_mini_icon() or w.get_icon()
            if ic_pb:
                top.pack_start(
                    Gtk.Image.new_from_pixbuf(ic_pb.scale_simple(18, 18, GdkPixbuf.InterpType.BILINEAR)),
                    False, False, 0,
                )
            t_lbl = Gtk.Label(label=w.get_name() or "Window", xalign=0)
            t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            t_lbl.set_max_width_chars(21)
            top.pack_start(t_lbl, True, True, 0)

            xbtn = Gtk.Button(label="✕")
            xbtn.get_style_context().add_class("preview-close")
            xbtn.connect("clicked", lambda _, win=w: (win.close(Gdk.CURRENT_TIME), self.hide()))
            top.pack_end(xbtn, False, False, 0)
            card.pack_start(top, False, False, 0)

            # Live Window Thumbnail (clickable to activate!)
            thumb_pb = self._capture_thumb(w)
            tbtn = Gtk.Button()
            tbtn.set_relief(Gtk.ReliefStyle.NONE)
            if thumb_pb:
                tbtn.add(Gtk.Image.new_from_pixbuf(thumb_pb))
            else:
                big_ic = w.get_icon()
                vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                vb.set_valign(Gtk.Align.CENTER)
                vb.set_size_request(224, 132)
                if big_ic:
                    vb.pack_start(
                        Gtk.Image.new_from_pixbuf(big_ic.scale_simple(52, 52, GdkPixbuf.InterpType.BILINEAR)),
                        False, False, 0,
                    )
                vb.pack_start(Gtk.Label(label="Minimized — Click to restore"), False, False, 0)
                tbtn.add(vb)
            tbtn.connect("clicked", lambda _, win=w: self._focus_win(win))
            card.pack_start(tbtn, True, True, 0)
            inner.pack_start(card, False, False, 0)

        self.show_all()
        # Center popup directly above the hovered taskbar slot, clamped inside screen
        slot_win = slot.get_window()
        if slot_win:
            _, sx, sy = slot_win.get_origin()
            alloc = slot.get_allocation()
            disp = Gdk.Display.get_default()
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            mg = mon.get_geometry()

            pw, ph = self.get_size()
            px = sx + alloc.x + (alloc.width - pw) // 2
            px = max(mg.x + 8, min(px, mg.x + mg.width - pw - 8))
            py = mg.y + mg.height - BAR_HEIGHT - ph - 10
            self.move(px, py)

    def _focus_win(self, win):
        ts = Gdk.CURRENT_TIME
        ws = win.get_workspace()
        if ws and ws != self.wnck_screen.get_active_workspace():
            ws.activate(ts)
        if win.is_minimized():
            win.unminimize(ts)
        win.activate(ts)
        self.hide()


class HoverCanvas(Gtk.DrawingArea):
    def __init__(self, width, height, tooltip="", on_click=None, on_right_click=None, on_scroll=None):
        super().__init__()
        self.set_can_focus(False)
        self.set_size_request(width, height)
        self.hovered = False
        self.pressed = False
        self._on_click = on_click
        self._on_right_click = on_right_click
        if tooltip:
            self.set_tooltip_text(tooltip)

        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._draw_wrapper)
        self.connect("enter-notify-event", self._on_enter)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("button-press-event", self._on_btn_press)
        self.connect("button-release-event", self._on_btn_release)
        if on_scroll:
            self.connect("scroll-event", on_scroll)

    def _on_enter(self, *_):
        self.hovered = True
        self.queue_draw()
        return False

    def _on_leave(self, *_):
        self.hovered = False
        self.pressed = False
        self.queue_draw()
        return False

    def _on_btn_press(self, _, event):
        if event.button == 1:
            self.pressed = True
            self.queue_draw()
            return True
        if event.button == 3 and self._on_right_click:
            self._on_right_click(event)
            return True
        return False

    def _on_btn_release(self, widget, event):
        if event.button == 1 and self.pressed:
            self.pressed = False
            self.queue_draw()
            alloc = widget.get_allocation()
            if 0 <= event.x <= alloc.width and 0 <= event.y <= alloc.height:
                if self._on_click:
                    self._on_click(event)
            return True
        return False

    def draw_hover_bg(self, ctx, w, h, radius=6.0, active_bg=False):
        if self.pressed:
            rounded_rect(ctx, 1, 1, w - 2, h - 2, radius)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.05)
            ctx.fill()
        elif self.hovered:
            rounded_rect(ctx, 1, 1, w - 2, h - 2, radius)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.095)
            ctx.fill_preserve()
            ctx.set_line_width(1.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.09)
            ctx.stroke()
        elif active_bg:
            rounded_rect(ctx, 1, 1, w - 2, h - 2, radius)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.075)
            ctx.fill_preserve()
            ctx.set_line_width(1.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.06)
            ctx.stroke()

    def _draw_wrapper(self, widget, ctx):
        alloc = widget.get_allocation()
        self.on_draw(ctx, alloc.width, alloc.height)
        return False

    def on_draw(self, ctx, w, h):
        pass


class AppDockSlot(HoverCanvas):
    def __init__(self, taskbar, title, pixbuf, app_id="", is_pinned=False, launch_cmd=None, shell_mode=None, windows=None):
        super().__init__(
            SLOT_W,
            SLOT_H,
            tooltip=title,
            on_click=self._handle_left,
            on_right_click=self._handle_right,
        )
        self.taskbar = taskbar
        self.wnck_screen = taskbar.wnck
        self.title = title
        self.pixbuf = pixbuf
        self.app_id = app_id
        self.is_pinned = is_pinned
        self.launch_cmd = launch_cmd
        self.shell_mode = shell_mode
        self.windows = windows or []
        self.is_focused = False
        self._hover_timer = None

    def _on_enter(self, *_):
        super()._on_enter()
        if self.windows:
            if self._hover_timer:
                GLib.source_remove(self._hover_timer)
            self._hover_timer = GLib.timeout_add(160, self._trigger_preview)
        return False

    def _on_leave(self, *_):
        super()._on_leave()
        if self._hover_timer:
            GLib.source_remove(self._hover_timer)
            self._hover_timer = None
        if self.taskbar.preview_popup.current_slot is self:
            self.taskbar.preview_popup.schedule_hide()
        return False

    def _trigger_preview(self):
        self._hover_timer = None
        if self.hovered and self.windows:
            self.taskbar.preview_popup.show_for_slot(self, self.windows)
        return False

    def update_state(self, windows, active_win, fallback_pixbuf=None):
        self.windows = windows
        self.is_focused = any(w == active_win for w in windows) if active_win else False
        if not self.pixbuf and fallback_pixbuf:
            self.pixbuf = fallback_pixbuf
        # Suppress static tooltip when live thumbnail preview handles hover
        if windows:
            self.set_tooltip_text(None)
        else:
            self.set_tooltip_text(self.title)
        self.queue_draw()

    def _activate_win(self, w, ts):
        ws = w.get_workspace()
        if ws and ws != self.wnck_screen.get_active_workspace():
            ws.activate(ts)
        if w.is_minimized():
            w.unminimize(ts)
        w.activate(ts)

    def _handle_left(self, event):
        self.taskbar.preview_popup.hide()
        ts = event.time or Gdk.CURRENT_TIME
        if not self.windows:
            if self.shell_mode:
                trigger_shell(self.shell_mode)
            elif self.launch_cmd:
                spawn(self.launch_cmd)
            return

        active_now = self.wnck_screen.get_active_window()
        if len(self.windows) == 1:
            w = self.windows[0]
            if w == active_now and not w.is_minimized():
                w.minimize()
            else:
                self._activate_win(w, ts)
        else:
            # Show multi-window preview strip on click too if cycling isn't enough, or cycle smoothly
            idx = -1
            for i, w in enumerate(self.windows):
                if w == active_now and not w.is_minimized():
                    idx = i
                    break
            if idx == -1:
                self._activate_win(self.windows[0], ts)
            else:
                nxt = self.windows[(idx + 1) % len(self.windows)]
                self._activate_win(nxt, ts)

    def _handle_right(self, event):
        self.taskbar.preview_popup.hide()
        menu = Gtk.Menu()
        for w in self.windows:
            title = (w.get_name() or self.title)[:44]
            mi = Gtk.MenuItem(label=f"❐  {title}")
            mi.connect("activate", lambda _, win=w: self._activate_win(win, Gdk.CURRENT_TIME))
            menu.append(mi)

        if self.windows:
            menu.append(Gtk.SeparatorMenuItem())

        if self.shell_mode:
            ni = Gtk.MenuItem(label=f"Open {self.title}")
            ni.connect("activate", lambda *_: trigger_shell(self.shell_mode))
            menu.append(ni)
        elif self.launch_cmd:
            ni = Gtk.MenuItem(label=f"New {self.title} window")
            ni.connect("activate", lambda *_: spawn(self.launch_cmd))
            menu.append(ni)
        elif self.windows:
            # Find executable from running window PID so user can launch another instance or pin!
            exec_cmd = self._infer_exec(self.windows[0])
            if exec_cmd:
                ni = Gtk.MenuItem(label=f"Open {self.title}")
                ni.connect("activate", lambda _, c=exec_cmd: spawn(c))
                menu.append(ni)

        # Pin / Unpin to Taskbar!
        if self.is_pinned:
            pi = Gtk.MenuItem(label="📌  Unpin from taskbar")
            pi.connect("activate", lambda *_: self.taskbar.unpin_app(self.app_id))
            menu.append(pi)
        elif self.windows:
            pi = Gtk.MenuItem(label="📌  Pin to taskbar")
            pi.connect("activate", lambda *_: self.taskbar.pin_window_app(self.windows[0], self.title))
            menu.append(pi)

        if self.windows:
            ci = Gtk.MenuItem(label="✕  Close window" if len(self.windows) == 1 else f"✕  Close all ({len(self.windows)})")
            ci.connect("activate", lambda *_: [win.close(Gdk.CURRENT_TIME) for win in list(self.windows)])
            menu.append(ci)

        menu.show_all()
        menu.popup_at_pointer(event)

    def _infer_exec(self, win):
        try:
            pid = win.get_pid()
            if pid > 0:
                cmd = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\x00")[0].decode("utf-8", errors="ignore")
                if cmd:
                    return cmd
        except Exception:
            pass
        cg = (win.get_class_group_name() or "").lower()
        return cg if cg else None

    def on_draw(self, ctx, w, h):
        if len(self.windows) > 1 and (self.is_focused or self.hovered):
            rounded_rect(ctx, 5, 3, w - 6, h - 6, 6.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.05)
            ctx.fill()

        self.draw_hover_bg(ctx, w - (2 if len(self.windows) > 1 else 0), h, radius=6.0, active_bg=self.is_focused)

        if self.pixbuf:
            bounce_y = 1.5 if self.pressed else 0.0
            ix = (w - self.pixbuf.get_width()) / 2.0
            iy = (h - self.pixbuf.get_height()) / 2.0 - (1.5 if self.windows else 0.0) + bounce_y
            Gdk.cairo_set_source_pixbuf(ctx, self.pixbuf, ix, iy)
            ctx.paint()

        if self.is_focused:
            pw, ph = 22.0, 4.0
            rounded_rect(ctx, (w - pw) / 2.0, h - ph - 1.5, pw, ph, 2.0)
            ar, ag, ab = get_theme()["accent_f"]
            ctx.set_source_rgba(ar, ag, ab, 1.0)
            ctx.fill()
        elif self.windows:
            pw, ph = 9.0, 4.0
            rounded_rect(ctx, (w - pw) / 2.0, h - ph - 1.5, pw, ph, 2.0)
            ctx.set_source_rgba(0.74, 0.84, 0.79, 0.85)
            ctx.fill()


class WidgetsButton(HoverCanvas):
    def __init__(self):
        super().__init__(
            168,
            SLOT_H,
            tooltip="Widgets (Win+W)",
            on_click=lambda *_: trigger_shell("widgets"),
        )

    def on_draw(self, ctx, w, h):
        self.draw_hover_bg(ctx, w, h, radius=6.0)
        cy = h / 2.0

        ctx.arc(21, cy - 4.0, 7.6, 0, 2 * math.pi)
        ctx.set_source_rgba(0.99, 0.80, 0.20, 0.98)
        ctx.fill()

        rounded_rect(ctx, 16.0, cy - 1.2, 23.0, 11.8, 5.9)
        ctx.set_source_rgba(0.93, 0.98, 0.95, 0.98)
        ctx.fill()
        ctx.arc(24.0, cy - 1.2, 6.4, 0, 2 * math.pi)
        ctx.fill()

        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(14.8)
        ctx.set_source_rgba(0.95, 0.99, 0.97, 0.97)
        ctx.move_to(48, cy - 2.2)
        ctx.show_text("24°C")

        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(13.0)
        ctx.set_source_rgba(0.78, 0.90, 0.84, 0.92)
        ctx.move_to(48, cy + 15.0)
        ctx.show_text("Mostly clear")


class SearchPillWidget(HoverCanvas):
    def __init__(self):
        self.cfg = load_settings()
        self._last_mtime = 0
        w = self._calc_width()
        super().__init__(
            w,
            SLOT_H,
            tooltip="Search (Win+S)",
            on_click=lambda *_: trigger_shell("search"),
        )
        self._sync_visibility()

    def _calc_width(self):
        st = self.cfg.get("search_style", "box")
        if st == "box":
            return 248
        if st == "compact":
            return 134
        if st == "icon":
            return SLOT_W
        return 0

    def _sync_visibility(self):
        w = self._calc_width()
        if w == 0:
            self.hide()
        else:
            self.set_size_request(w, SLOT_H)
            self.show()

    def poll_config(self):
        try:
            st = os.stat(SETTINGS_PATH).st_mtime if os.path.isfile(SETTINGS_PATH) else 0
            if st != self._last_mtime:
                self._last_mtime = st
                self.cfg = load_settings()
                self._sync_visibility()
                self.queue_draw()
        except Exception:
            pass
        return True

    def on_draw(self, ctx, w, h):
        style = self.cfg.get("search_style", "box")
        label = self.cfg.get("search_label", "Search") or "Search"
        cy = h / 2.0

        if style == "icon":
            self.draw_hover_bg(ctx, w, h, radius=6.0)
            ctx.set_source_rgba(0.94, 0.99, 0.96, 0.95)
            ctx.set_line_width(2.1)
            ctx.arc(w / 2.0 - 2.0, cy - 2.0, 8.2, 0, 2 * math.pi)
            ctx.stroke()
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(w / 2.0 + 4.0, cy + 4.0)
            ctx.line_to(w / 2.0 + 10.0, cy + 10.0)
            ctx.stroke()
            return

        bh = 42.0
        by = (h - bh) / 2.0
        t = get_theme()
        br, bg, bb, _ = t["bar_bg"]
        ar, ag, ab = t["accent_f"]
        rounded_rect(ctx, 2.0, by, w - 4.0, bh, bh / 2.0)
        if self.hovered:
            ctx.set_source_rgba(min(1.0, br + 0.11), min(1.0, bg + 0.12), min(1.0, bb + 0.11), 0.98)
        else:
            ctx.set_source_rgba(min(1.0, br + 0.08), min(1.0, bg + 0.09), min(1.0, bb + 0.08), 0.96)
        ctx.fill_preserve()

        ctx.set_line_width(1.2)
        if self.hovered:
            ctx.set_source_rgba(ar, ag, ab, 0.65)
        else:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.15)
        ctx.stroke()

        ctx.set_source_rgba(0.92, 0.96, 0.98, 0.94)
        ctx.set_line_width(2.0)
        ctx.arc(23.0, cy - 1.2, 6.6, 0, 2 * math.pi)
        ctx.stroke()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(27.8, cy + 3.6)
        ctx.line_to(32.8, cy + 8.6)
        ctx.stroke()

        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(15.5)
        ascent, descent, _, _, _ = ctx.font_extents()
        ctx.set_source_rgba(0.84, 0.88, 0.90, 0.94)
        ctx.move_to(44.0, (h - ascent - descent) / 2.0 + ascent)
        ctx.show_text(label[:15])

        if style == "box" and self.cfg.get("search_gleam", True):
            gx = w - 24.0
            ctx.arc(gx, cy, 10.0, 0, 2 * math.pi)
            ctx.set_source_rgba(ar, ag, ab, 0.24)
            ctx.fill()
            ctx.arc(gx - 2.0, cy - 1.4, 3.5, 0, 2 * math.pi)
            ctx.set_source_rgba(ar, ag, ab, 0.96)
            ctx.fill()
            ctx.arc(gx + 3.0, cy + 2.2, 2.3, 0, 2 * math.pi)
            ctx.set_source_rgba(min(1.0, ar + 0.35), min(1.0, ag + 0.35), min(1.0, ab + 0.35), 0.94)
            ctx.fill()


class ChevronTrayButton(HoverCanvas):
    def __init__(self):
        super().__init__(
            36,
            SLOT_H,
            tooltip="Show hidden icons",
            on_click=self._open_menu,
        )

    def _open_menu(self, event):
        menu = Gtk.Menu()
        for lbl, mode in [
            ("🎙️  Voice Assistant ('Hey Laptop' / Win+C)", "__voice__"),
            ("⬇  Install Apps (sudo store)", "installapp"),
            ("📶  Wi-Fi & Bluetooth (Win+A)", "control"),
            ("🎛️  Control Panel", "controlpanel"),
            ("📊  Task Manager (Ctrl+Shift+Esc)", "taskmgr"),
            ("🪟  Task View (Win+Tab)", "taskview"),
            ("✂️  Snipping Tool (Win+Shift+S)", "snip"),
            ("🕒  Time & Internet Sync", "time"),
            ("⚙️  Settings (Win+I)", "settings"),
            ("ℹ️  About Windows (winver)", "winver"),
        ]:
            mi = Gtk.MenuItem(label=lbl)
            if mode == "__voice__":
                mi.connect("activate", lambda *_: trigger_voice())
            else:
                mi.connect("activate", lambda _, m=mode: trigger_shell(m))
            menu.append(mi)
        menu.show_all()
        menu.popup_at_pointer(event)

    def on_draw(self, ctx, w, h):
        self.draw_hover_bg(ctx, w, h, radius=6.0)
        cx, cy = w / 2.0, h / 2.0
        ctx.set_source_rgba(0.93, 0.98, 0.95, 0.92)
        ctx.set_line_width(2.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(cx - 6.0, cy + 2.8)
        ctx.line_to(cx, cy - 3.2)
        ctx.line_to(cx + 6.0, cy + 2.8)
        ctx.stroke()


class LangTrayButton(HoverCanvas):
    def __init__(self):
        super().__init__(
            52,
            SLOT_H,
            tooltip="English / Urdu • Time & Language",
            on_click=lambda *_: trigger_shell("time"),
        )

    def on_draw(self, ctx, w, h):
        self.draw_hover_bg(ctx, w, h, radius=6.0)
        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(14.0)
        ctx.set_source_rgba(0.94, 0.98, 0.96, 0.95)
        for txt, dy in (("ENG", -2.8), ("US", 14.5)):
            ext = ctx.text_extents(txt)
            ctx.move_to((w - ext.width) / 2.0, h / 2.0 + dy)
            ctx.show_text(txt)


class QuickSettingsPill(HoverCanvas):
    def __init__(self):
        super().__init__(
            126,
            SLOT_H,
            tooltip="Quick Settings (Win+A)",
            on_click=lambda *_: trigger_shell("control"),
            on_scroll=self._on_wheel,
        )
        self.wifi_on = True
        self.wifi_connected = False
        self.eth_connected = False
        self.muted = False
        self.vol = 70
        self.pct = 85
        self.plugged = False
        self.bat_status = "Unknown"
        self.ssid = "Not connected"
        self.refresh_status_async()

    def _on_wheel(self, _, event):
        if event.direction == Gdk.ScrollDirection.UP:
            spawn("pactl set-sink-volume @DEFAULT_SINK@ +4%")
            self.vol = min(100, self.vol + 4)
            self.queue_draw()
        elif event.direction == Gdk.ScrollDirection.DOWN:
            spawn("pactl set-sink-volume @DEFAULT_SINK@ -4%")
            self.vol = max(0, self.vol - 4)
            self.queue_draw()
        return True

    def refresh_status_async(self):
        def _worker():
            wifi_on = "enabled" in run_short("nmcli radio wifi").lower()
            dev_out = run_short("nmcli -t -f TYPE,STATE,CONNECTION dev status")
            wifi_connected = False
            eth_connected = False
            ssid = "Not connected" if wifi_on else "Wi-Fi Off"
            for ln in dev_out.splitlines():
                parts = ln.split(":", 2)
                if len(parts) == 3:
                    dtype, state, conn = parts
                    if dtype == "wifi" and state == "connected":
                        wifi_connected = True
                        ssid = conn or "Wi-Fi Connected"
                    elif dtype == "ethernet" and state == "connected":
                        eth_connected = True
                        if not wifi_connected:
                            ssid = conn or "Ethernet Connected"

            muted = "yes" in run_short("pactl get-sink-mute @DEFAULT_SINK@").lower()
            vol_out = run_short("pactl get-sink-volume @DEFAULT_SINK@")
            vol = self.vol
            for t in vol_out.split():
                if t.endswith("%"):
                    try:
                        vol = int(t[:-1])
                        break
                    except ValueError:
                        pass

            pct, plugged, bat_status = self.pct, self.plugged, self.bat_status
            try:
                ps_root = "/sys/class/power_supply"
                if os.path.isdir(ps_root):
                    ac_online = False
                    for name in os.listdir(ps_root):
                        p = os.path.join(ps_root, name)
                        ptype = open(os.path.join(p, "type")).read().strip() if os.path.isfile(os.path.join(p, "type")) else ""
                        if ptype == "Mains":
                            if os.path.isfile(os.path.join(p, "online")) and open(os.path.join(p, "online")).read().strip() == "1":
                                ac_online = True
                        elif ptype == "Battery":
                            if os.path.isfile(os.path.join(p, "capacity")):
                                pct = int(open(os.path.join(p, "capacity")).read().strip())
                            if os.path.isfile(os.path.join(p, "status")):
                                bat_status = open(os.path.join(p, "status")).read().strip()
                    plugged = ac_online or bat_status.lower() in ("charging", "full")
            except Exception:
                if psutil and hasattr(psutil, "sensors_battery"):
                    b = psutil.sensors_battery()
                    if b:
                        pct, plugged = int(b.percent), bool(b.power_plugged)
                        bat_status = "Charging" if plugged else "Discharging"

            def _apply():
                self.wifi_on = wifi_on
                self.wifi_connected = wifi_connected
                self.eth_connected = eth_connected
                self.ssid = ssid
                self.muted = muted
                self.vol = vol
                self.pct = pct
                self.plugged = plugged
                self.bat_status = bat_status
                net_txt = f"Wi-Fi: {ssid} (Connected)" if wifi_connected else (f"Ethernet: {ssid}" if eth_connected else f"Wi-Fi: {ssid}")
                chg_txt = "⚡ Charging" if (plugged and bat_status.lower() != "full") else ("⚡ Plugged in (Full)" if plugged else "On Battery")
                self.set_tooltip_text(f"{net_txt}  •  Sound: {vol}%  •  Battery: {pct}% ({chg_txt})\nScroll to adjust volume • Quick Settings (Win+A)")
                self.queue_draw()
                return False

            GLib.idle_add(_apply)

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def on_draw(self, ctx, w, h):
        self.draw_hover_bg(ctx, w, h, radius=6.0)
        cy = h / 2.0
        ac_r, ac_g, ac_b = get_theme()["accent_f"]

        # 1. Wi-Fi / Network Connected Indicator
        ctx.save()
        if self.wifi_connected:
            ctx.set_source_rgba(0.96, 0.99, 0.98, 0.98)
        elif self.eth_connected:
            ctx.set_source_rgba(ac_r, ac_g, ac_b, 0.98)
        else:
            ctx.set_source_rgba(0.95, 0.98, 0.97, 0.40)
        ctx.set_line_width(2.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        by = cy + 6.8
        for r in (4.6, 8.6, 12.6):
            ctx.new_sub_path()
            ctx.arc(21.0, by, r, -math.pi * 0.76, -math.pi * 0.24)
            ctx.stroke()
        ctx.arc(21.0, by + 0.3, 1.9, 0, 2 * math.pi)
        ctx.fill()

        if self.wifi_connected:
            # Tiny glowing accent connected dot at top-right of Wi-Fi arcs
            ctx.set_source_rgba(ac_r, ac_g, ac_b, 0.98)
            ctx.arc(31.5, cy - 6.5, 2.6, 0, 2 * math.pi)
            ctx.fill()
        elif not self.eth_connected:
            # Clear red X badge when Wi-Fi is NOT connected / turned off
            ctx.set_source_rgba(0.95, 0.32, 0.32, 0.98)
            ctx.set_line_width(1.9)
            ctx.move_to(26.5, cy + 1.5)
            ctx.line_to(33.5, cy + 8.5)
            ctx.move_to(33.5, cy + 1.5)
            ctx.line_to(26.5, cy + 8.5)
            ctx.stroke()
        ctx.restore()

        # 2. Sound / Volume Icon
        ctx.save()
        ctx.set_source_rgba(0.95, 0.99, 0.97, 0.96)
        ctx.set_line_width(1.9)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        sx = 49.0
        ctx.move_to(sx, cy - 3.0)
        ctx.line_to(sx + 3.6, cy - 3.0)
        ctx.line_to(sx + 8.2, cy - 7.2)
        ctx.line_to(sx + 8.2, cy + 7.2)
        ctx.line_to(sx + 3.6, cy + 3.0)
        ctx.line_to(sx, cy + 3.0)
        ctx.close_path()
        ctx.stroke()
        if self.muted or self.vol == 0:
            ctx.move_to(sx + 10.8, cy - 3.2)
            ctx.line_to(sx + 15.8, cy + 3.2)
            ctx.move_to(sx + 15.8, cy - 3.2)
            ctx.line_to(sx + 10.8, cy + 3.2)
            ctx.stroke()
        else:
            ctx.new_sub_path()
            ctx.arc(sx + 8.5, cy, 4.4, -0.68, 0.68)
            ctx.stroke()
            if self.vol > 35:
                ctx.new_sub_path()
                ctx.arc(sx + 8.5, cy, 7.8, -0.72, 0.72)
                ctx.stroke()
        ctx.restore()

        # 3. Battery Icon with Clear Charging Lightning Bolt ⚡
        ctx.save()
        bw, bh = 25.0, 13.0
        bx = 82.0
        btop = cy - bh / 2.0
        ctx.set_source_rgba(0.95, 0.99, 0.97, 0.94)
        ctx.set_line_width(1.75)
        rounded_rect(ctx, bx, btop, bw, bh, 2.8)
        ctx.stroke()

        ctx.move_to(bx + bw + 2.2, cy - 2.8)
        ctx.line_to(bx + bw + 2.2, cy + 2.8)
        ctx.set_line_width(2.1)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()

        fw = max(2.5, (bw - 5.0) * max(0.06, min(1.0, self.pct / 100.0)))
        if self.plugged:
            ctx.set_source_rgba(ac_r, ac_g, ac_b, 0.98)
        elif self.pct <= 15:
            ctx.set_source_rgba(0.95, 0.28, 0.28, 0.98)
        else:
            ctx.set_source_rgba(0.95, 0.99, 0.97, 0.96)
        rounded_rect(ctx, bx + 2.5, btop + 2.5, fw, bh - 5.0, 1.3)
        ctx.fill()

        if self.plugged:
            # Crisp Windows 11 charging lightning bolt ⚡ over battery
            lx = bx + bw * 0.52
            ly = cy
            ctx.set_source_rgba(0.05, 0.08, 0.06, 0.85)
            ctx.set_line_width(2.6)
            ctx.move_to(lx + 1.5, ly - 8.2)
            ctx.line_to(lx - 4.0, ly + 0.6)
            ctx.line_to(lx + 0.3, ly + 0.6)
            ctx.line_to(lx - 1.8, ly + 8.2)
            ctx.line_to(lx + 4.2, ly - 0.8)
            ctx.line_to(lx - 0.1, ly - 0.8)
            ctx.close_path()
            ctx.stroke_preserve()
            ctx.set_source_rgba(1.0, 0.92, 0.32, 1.0)
            ctx.fill()
        ctx.restore()


class ClockBellPill(HoverCanvas):
    def __init__(self):
        super().__init__(
            142,
            SLOT_H,
            tooltip="Notifications & Calendar (Win+N)",
            on_click=lambda *_: trigger_shell("notifications"),
        )
        self.dnd = False

    def refresh_clock_async(self):
        def _worker():
            dnd = run_short("xfconf-query -c xfce4-notifyd -p /do-not-disturb").lower() == "true"

            def _apply():
                self.dnd = dnd
                now = get_display_now()
                self.set_tooltip_text(f"{now.strftime('%A, %B %d, %Y')}\nNotifications & Calendar (Win+N)")
                self.queue_draw()
                return False

            GLib.idle_add(_apply)

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def on_draw(self, ctx, w, h):
        self.draw_hover_bg(ctx, w, h, radius=6.0)
        now = get_display_now()
        t_str = now.strftime("%I:%M %p").lstrip("0")
        d_str = now.strftime("%m/%d/%Y")

        right_x = w - 32.0
        cy = h / 2.0

        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(14.8)
        ctx.set_source_rgba(0.95, 0.99, 0.97, 0.97)
        ext1 = ctx.text_extents(t_str)
        ctx.move_to(right_x - ext1.width, cy - 2.6)
        ctx.show_text(t_str)

        ctx.set_font_size(13.8)
        ctx.set_source_rgba(0.82, 0.90, 0.86, 0.92)
        ext2 = ctx.text_extents(d_str)
        ctx.move_to(right_x - ext2.width, cy + 15.0)
        ctx.show_text(d_str)

        bx = w - 15.0
        ctx.set_source_rgba(0.94, 0.98, 0.96, 0.94 if not self.dnd else 0.45)
        ctx.set_line_width(1.8)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.new_sub_path()
        ctx.arc(bx, cy - 1.7, 5.5, math.pi, 2 * math.pi)
        ctx.line_to(bx + 5.5, cy + 3.0)
        ctx.line_to(bx + 7.2, cy + 5.0)
        ctx.line_to(bx - 7.2, cy + 5.0)
        ctx.line_to(bx - 5.5, cy + 3.0)
        ctx.close_path()
        ctx.stroke()
        ctx.new_sub_path()
        ctx.arc(bx, cy + 5.8, 2.0, 0, math.pi)
        ctx.stroke()


class ShowDesktopSliver(HoverCanvas):
    def __init__(self, wnck_screen):
        self.wnck_screen = wnck_screen
        super().__init__(
            10,
            BAR_HEIGHT,
            tooltip="Show desktop (Win+D)",
            on_click=self._toggle_desktop,
        )

    def _toggle_desktop(self, *_):
        cur = self.wnck_screen.get_showing_desktop()
        self.wnck_screen.toggle_showing_desktop(not cur)

    def on_draw(self, ctx, w, h):
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.24 if self.hovered else 0.14)
        ctx.set_line_width(1.0)
        ctx.move_to(1.5, 13)
        ctx.line_to(1.5, h - 13)
        ctx.stroke()
        if self.hovered:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.10)
            ctx.rectangle(2, 0, w - 2, h)
            ctx.fill()


class Win11Taskbar(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.get_style_context().add_class("win11-dock")
        self.set_title("Win11-Taskbar")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.stick()
        self.set_keep_above(True)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        self.wnck = Wnck.Screen.get_default()
        self.wnck.force_update()
        self.preview_popup = TaskbarPreviewPopup(self.wnck)
        self._pinned_mtime = 0
        self._hidden_for_fullscreen = False
        self._watched_xids = set()

        self.connect("draw", self._on_draw_bg)
        self.connect("realize", self._on_realize)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._on_bar_button_press)
        screen.connect("size-changed", lambda *_: self._reposition_and_strut())

        root_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.add(root_box)

        # 1. LEFT: Weather / Widgets Pill
        left_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        left_box.set_margin_start(10)
        left_box.set_valign(Gtk.Align.CENTER)
        left_box.pack_start(WidgetsButton(), False, False, 0)
        root_box.pack_start(left_box, False, False, 0)

        # 2. DEAD-CENTER: Start + Search + Voice + Task View + Dynamic Pinned Apps + Running Apps
        self.center_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.center_box.set_valign(Gtk.Align.CENTER)
        root_box.set_center_widget(self.center_box)

        start_pb = load_scaled_pixbuf([os.path.join(ICONS_DIR, "win11-start.svg")], ICON_PX)
        self.start_btn = HoverCanvas(
            SLOT_W,
            SLOT_H,
            tooltip="Start (Win) • Right-click for Power Menu (Win+X)",
            on_click=lambda *_: trigger_shell("start"),
            on_right_click=lambda *_: trigger_shell("winx"),
        )
        self.start_btn.on_draw = lambda ctx, w, h: (
            self.start_btn.draw_hover_bg(ctx, w, h, radius=6.0),
            Gdk.cairo_set_source_pixbuf(
                ctx, start_pb,
                (w - ICON_PX) / 2.0,
                (h - ICON_PX) / 2.0 + (1.5 if self.start_btn.pressed else 0.0),
            ) if start_pb else None,
            ctx.paint() if start_pb else None,
        )
        self.center_box.pack_start(self.start_btn, False, False, 0)

        self.search_widget = SearchPillWidget()
        self.center_box.pack_start(self.search_widget, False, False, 0)

        # Voice Assistant Orb Button ("Hey Laptop" / Win+C)
        vo_pb = load_scaled_pixbuf([os.path.join(ICONS_DIR, "win11-voice.svg")], ICON_PX)
        self.voice_btn = HoverCanvas(
            SLOT_W,
            SLOT_H,
            tooltip='Voice Assistant (Say "Hey Laptop" or Win+C)\nSupports English & Urdu',
            on_click=lambda *_: trigger_voice(),
        )
        self.voice_btn.on_draw = lambda ctx, w, h: (
            self.voice_btn.draw_hover_bg(ctx, w, h, radius=6.0),
            Gdk.cairo_set_source_pixbuf(
                ctx, vo_pb,
                (w - ICON_PX) / 2.0,
                (h - ICON_PX) / 2.0 + (1.5 if self.voice_btn.pressed else 0.0),
            ) if vo_pb else None,
            ctx.paint() if vo_pb else None,
        )
        self.center_box.pack_start(self.voice_btn, False, False, 0)

        tv_pb = load_scaled_pixbuf([os.path.join(ICONS_DIR, "win11-taskview.svg")], ICON_PX)
        tv_btn = HoverCanvas(
            SLOT_W,
            SLOT_H,
            tooltip="Task View (Win+Tab)",
            on_click=lambda *_: trigger_shell("taskview"),
        )
        tv_btn.on_draw = lambda ctx, w, h: (
            tv_btn.draw_hover_bg(ctx, w, h, radius=6.0),
            Gdk.cairo_set_source_pixbuf(
                ctx, tv_pb,
                (w - ICON_PX) / 2.0,
                (h - ICON_PX) / 2.0 + (1.5 if tv_btn.pressed else 0.0),
            ) if tv_pb else None,
            ctx.paint() if tv_pb else None,
        )
        self.center_box.pack_start(tv_btn, False, False, 0)

        self.pinned_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.center_box.pack_start(self.pinned_box, False, False, 0)

        self.dynamic_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.center_box.pack_start(self.dynamic_box, False, False, 0)

        self.pinned_defs = []
        self.pinned_slots = {}
        self.dynamic_slots = {}
        self.rebuild_pinned_slots()

        # 3. FAR-RIGHT: '⌃' Chevron + ENG/US + Quick Settings + Clock/Bell + Show Desktop
        right_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        right_box.set_valign(Gtk.Align.CENTER)

        right_box.pack_start(ChevronTrayButton(), False, False, 0)
        right_box.pack_start(LangTrayButton(), False, False, 0)
        self.qs_pill = QuickSettingsPill()
        right_box.pack_start(self.qs_pill, False, False, 0)
        self.clock_pill = ClockBellPill()
        right_box.pack_start(self.clock_pill, False, False, 0)

        root_box.pack_end(ShowDesktopSliver(self.wnck), False, False, 0)
        root_box.pack_end(right_box, False, False, 0)

        self.wnck.connect("window-opened", self._on_wnck_window_opened)
        self.wnck.connect("window-closed", lambda *_: (self.sync_windows(), self._check_fullscreen_hide()))
        self.wnck.connect("active-window-changed", lambda *_: (self.sync_windows(), self._check_fullscreen_hide()))
        self.wnck.connect("active-workspace-changed", lambda *_: self._check_fullscreen_hide())
        for w in self.wnck.get_windows():
            self._watch_window_fs(w)

        GLib.timeout_add(400, self._check_fullscreen_hide)
        GLib.timeout_add(1000, self.poll_config_and_pins)
        GLib.timeout_add(4000, self.qs_pill.refresh_status_async)
        GLib.timeout_add(5000, self.clock_pill.refresh_clock_async)

        self._reposition_and_strut()
        self.sync_windows()
        self._check_fullscreen_hide()

    def rebuild_pinned_slots(self):
        self.pinned_defs = load_pinned_apps()
        try:
            self._pinned_mtime = os.stat(PINNED_PATH).st_mtime if os.path.isfile(PINNED_PATH) else 0
        except Exception:
            self._pinned_mtime = 0

        for ch in self.pinned_box.get_children():
            self.pinned_box.remove(ch)
        self.pinned_slots.clear()

        for pdef in self.pinned_defs:
            pb = load_scaled_pixbuf(pdef.get("icons", []), ICON_PX)
            slot = AppDockSlot(
                self,
                pdef["title"],
                pb,
                app_id=pdef["id"],
                is_pinned=True,
                launch_cmd=pdef.get("cmd"),
                shell_mode=pdef.get("shell_mode"),
            )
            self.pinned_slots[pdef["id"]] = slot
            self.pinned_box.pack_start(slot, False, False, 0)
        self.pinned_box.show_all()

    def pin_window_app(self, win, title):
        cg = (win.get_class_group_name() or "").lower()
        ci = (win.get_class_instance_name() or "").lower()
        pid = win.get_pid()
        exec_cmd = cg
        try:
            if pid > 0:
                raw = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\x00")[0].decode("utf-8", errors="ignore")
                if raw:
                    exec_cmd = raw
        except Exception:
            pass
        app_id = (cg or ci or title).lower().replace(" ", "-")
        pins = load_pinned_apps()
        if any(p["id"] == app_id for p in pins):
            return
        pins.append({
            "id": app_id,
            "title": win.get_class_group_name() or title,
            "match": [m for m in (cg, ci) if m],
            "icons": [cg, ci, "application-x-executable"],
            "cmd": exec_cmd,
        })
        save_pinned_apps(pins)
        self.rebuild_pinned_slots()
        self.sync_windows()

    def unpin_app(self, app_id):
        pins = [p for p in load_pinned_apps() if p["id"] != app_id]
        save_pinned_apps(pins)
        self.rebuild_pinned_slots()
        self.sync_windows()

    def poll_config_and_pins(self):
        self.search_widget.poll_config()
        try:
            st = os.stat(PINNED_PATH).st_mtime if os.path.isfile(PINNED_PATH) else 0
            if st != self._pinned_mtime:
                self.rebuild_pinned_slots()
                self.sync_windows()
        except Exception:
            pass
        return True

    def _on_wnck_window_opened(self, _, win):
        self._watch_window_fs(win)
        self.sync_windows()
        self._check_fullscreen_hide()

    def _watch_window_fs(self, win):
        if win is None:
            return
        try:
            xid = win.get_xid()
            if xid in self._watched_xids:
                return
            self._watched_xids.add(xid)
            win.connect("state-changed", lambda *_: self._check_fullscreen_hide())
            win.connect("geometry-changed", lambda *_: self._check_fullscreen_hide())
        except Exception:
            pass

    def _is_window_fullscreen_on_primary(self, w, active_ws, mx, my, mw, mh):
        if w is None or w.is_minimized():
            return False
        wtype = w.get_window_type()
        if wtype in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK, Wnck.WindowType.SPLASHSCREEN):
            return False
        if w.get_name() in ("Win11-Taskbar", "Win11-Taskbar-Muheeb", "Task View", "Voice Assistant", "Windows 11 Power"):
            return False
        ws = w.get_workspace()
        if ws is not None and active_ws is not None and ws != active_ws:
            return False
        if w.is_fullscreen():
            return True
        if wtype == Wnck.WindowType.NORMAL and not w.is_skip_tasklist():
            try:
                wx, wy, ww, wh = w.get_geometry()
                if wx <= mx + 2 and wy <= my + 2 and ww >= mw - 2 and wh >= mh - 2:
                    return True
            except Exception:
                pass
        return False

    def _check_fullscreen_hide(self):
        try:
            mx, my, mw, mh = self._get_geom()
            active_ws = self.wnck.get_active_workspace()
            active_win = self.wnck.get_active_window()
            is_fs = self._is_window_fullscreen_on_primary(active_win, active_ws, mx, my, mw, mh)

            if not is_fs and (active_win is None or active_win.get_name() in ("Win11-Taskbar", "Win11-Taskbar-Muheeb")):
                stacked = self.wnck.get_windows_stacked()
                if stacked:
                    for w in reversed(stacked):
                        if self._is_window_fullscreen_on_primary(w, active_ws, mx, my, mw, mh):
                            is_fs = True
                            break

            if is_fs and not self._hidden_for_fullscreen:
                self._hidden_for_fullscreen = True
                self.preview_popup.hide()
                self.set_keep_above(False)
                self.hide()
            elif not is_fs and self._hidden_for_fullscreen:
                self._hidden_for_fullscreen = False
                self.show()
                self.set_keep_above(True)
                self._reposition_and_strut()
        except Exception:
            pass
        return True

    def _get_geom(self):
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        g = mon.get_geometry()
        return g.x, g.y, g.width, g.height

    def _reposition_and_strut(self):
        mx, my, mw, mh = self._get_geom()
        self.set_size_request(mw, BAR_HEIGHT)
        self.resize(mw, BAR_HEIGHT)
        self.move(mx, my + mh - BAR_HEIGHT)
        if self.get_realized():
            self._apply_x11_strut(mx, mw, mh)

    def _on_realize(self, *_):
        mx, my, mw, mh = self._get_geom()
        self.move(mx, my + mh - BAR_HEIGHT)
        self._apply_x11_strut(mx, mw, mh)

    def _apply_x11_strut(self, mx, mw, mh):
        try:
            gdk_win = self.get_window()
            if isinstance(gdk_win, GdkX11.X11Window):
                xid = gdk_win.get_xid()
                end_x = mx + mw - 1
                subprocess.run(
                    [
                        "xprop", "-id", str(xid),
                        "-f", "_NET_WM_STRUT_PARTIAL", "32c",
                        "-set", "_NET_WM_STRUT_PARTIAL",
                        f"0, 0, 0, {BAR_HEIGHT}, 0, 0, 0, 0, 0, 0, {mx}, {end_x}",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                subprocess.run(
                    [
                        "xprop", "-id", str(xid),
                        "-f", "_NET_WM_STRUT", "32c",
                        "-set", "_NET_WM_STRUT",
                        f"0, 0, 0, {BAR_HEIGHT}",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except Exception:
            pass

    def _on_bar_button_press(self, _, event):
        if event.button != 3:
            return False
        menu = Gtk.Menu()
        entries = [
            ("🔄  Refresh Desktop & Taskbar", lambda: (spawn("xfdesktop --reload"), self.rebuild_pinned_slots(), self.sync_windows())),
            ("📋  Clipboard History (Win + V)", lambda: trigger_shell("clipboard")),
            ("😊  Emoji Picker (Win + .)", lambda: trigger_shell("emoji")),
            ("🛍️  Microsoft / App Store", lambda: trigger_shell("installapp")),
            ("📊  Task Manager (Ctrl+Shift+Esc)", lambda: trigger_shell("taskmgr")),
            ("⚙️  Taskbar Settings (Win + I)", lambda: trigger_shell("settings")),
            ("ℹ️  About & Support Info", lambda: trigger_shell("winver")),
            ("🚪  Sign Out & Power Screen", lambda: trigger_shell("power")),
        ]
        for lbl, fn in entries:
            mi = Gtk.MenuItem(label=lbl)
            mi.connect("activate", lambda _, cb=fn: cb())
            menu.append(mi)

        menu.append(Gtk.SeparatorMenuItem())
        theme_root = Gtk.MenuItem(label="🎨  Theme Color (Green / Blue / Red / Black)")
        theme_sub = Gtk.Menu()
        cur_t = get_theme_name()
        for tid, tlbl in [
            ("green", "🟢  Dark Green"),
            ("blue", "🔵  Dark Blue"),
            ("red", "🔴  Dark Red"),
            ("black", "⚫  Pitch Black"),
        ]:
            tmi = Gtk.MenuItem(label=f"{tlbl}  {'✓' if cur_t == tid else ''}")
            tmi.connect("activate", lambda _, t=tid: apply_accent_theme(t, REPO_ROOT, restart_shell=True))
            theme_sub.append(tmi)
        theme_root.set_submenu(theme_sub)
        menu.append(theme_root)

        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def _on_draw_bg(self, widget, ctx):
        alloc = widget.get_allocation()
        w, h = alloc.width, alloc.height
        t = get_theme()
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(*t["bar_bg"])
        ctx.rectangle(0, 0, w, h)
        ctx.fill()

        ctx.set_operator(cairo.OPERATOR_OVER)
        ctx.set_source_rgba(*t["bar_border"])
        ctx.set_line_width(1.0)
        ctx.move_to(0, 0.5)
        ctx.line_to(w, 0.5)
        ctx.stroke()
        return False

    def sync_windows(self):
        active_win = self.wnck.get_active_window()
        pinned_buckets = {p["id"]: [] for p in self.pinned_defs}
        unpinned_groups = {}

        for w in self.wnck.get_windows():
            if w.is_skip_tasklist() or w.is_skip_pager():
                continue
            wtype = w.get_window_type()
            if wtype in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK, Wnck.WindowType.SPLASHSCREEN):
                continue
            if w.get_name() in ("Win11-Taskbar", "Win11-Taskbar-Muheeb", "Task View", "Voice Assistant"):
                continue

            cg = (w.get_class_group_name() or "").lower()
            ci = (w.get_class_instance_name() or "").lower()
            wn = (w.get_name() or "").lower()
            matched_id = None
            for pdef in self.pinned_defs:
                if any(m in cg or m in ci or m in wn for m in pdef.get("match", [])):
                    matched_id = pdef["id"]
                    break

            if matched_id:
                pinned_buckets[matched_id].append(w)
            else:
                key = cg or ci or f"win-{w.get_xid()}"
                unpinned_groups.setdefault(key, []).append(w)

        for pdef in self.pinned_defs:
            pid = pdef["id"]
            if pid in self.pinned_slots:
                self.pinned_slots[pid].update_state(pinned_buckets[pid], active_win)

        for key in list(self.dynamic_slots.keys()):
            if key not in unpinned_groups:
                slot = self.dynamic_slots.pop(key)
                self.dynamic_box.remove(slot)

        for key, wins in unpinned_groups.items():
            w0 = wins[0]
            raw_pb = w0.get_icon()
            scaled_pb = (
                raw_pb.scale_simple(ICON_PX, ICON_PX, GdkPixbuf.InterpType.BILINEAR)
                if raw_pb
                else load_scaled_pixbuf(["application-x-executable"], ICON_PX)
            )
            if key not in self.dynamic_slots:
                title = w0.get_class_group_name() or w0.get_name() or "App"
                slot = AppDockSlot(self, title, scaled_pb, app_id=key, is_pinned=False, windows=wins)
                self.dynamic_slots[key] = slot
                self.dynamic_box.pack_start(slot, False, False, 0)
                slot.show_all()
            self.dynamic_slots[key].update_state(wins, active_win, scaled_pb)


def main():
    pid_file = os.path.join(RUNTIME_DIR, "win11_taskbar.pid")
    if os.path.exists(pid_file):
        try:
            old = int(open(pid_file).read().strip())
            if old != os.getpid():
                os.kill(old, signal.SIGTERM)
        except Exception:
            pass
    with open(pid_file, "w") as f:
        f.write(str(os.getpid()))

    if not os.path.exists(SHELL_SOCK):
        spawn(f"python3 '{SHELL_PY}' --daemon")

    provider = Gtk.CssProvider()
    provider.load_from_data(theme_css(TASKBAR_CSS))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    bar = Win11Taskbar()
    signal.signal(signal.SIGTERM, lambda *_: Gtk.main_quit())
    bar.show_all()
    bar.search_widget._sync_visibility()
    Gtk.main()


if __name__ == "__main__":
    main()
