#!/usr/bin/env python3
"""
Windows 11 Full System Applications Suite (Dark Green Mica Edition):
  - TaskViewOverlay       : Real Windows 11 Task View (open windows grid + Virtual Desktops strip)
  - TaskManagerWindow     : Windows 11 Task Manager (Processes + End Task, Performance with live sparklines & progress bars, Startup Apps)
  - SettingsControlWindow : Unified Windows 11 Settings + Classic Control Panel + Auto Internet Time (NTP) Sync
"""
import collections
import datetime
import email.utils
import json
import math
import os
import shlex
import shutil
import subprocess
import threading
import time
import urllib.request

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango, Wnck

try:
    import psutil
except ImportError:
    psutil = None

from win11_theme import THEMES, apply_accent_theme, get_theme, get_theme_name

SETTINGS_PATH = os.path.expanduser("~/.config/win11-muheeb/settings.json")


def run_cmd(cmd, timeout=3.0):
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


def force_present_window(win):
    """Bring background daemon window reliably to front on X11/XFWM4."""
    win.set_keep_above(True)
    win.present_with_time(Gdk.CURRENT_TIME)
    def _release():
        win.set_keep_above(False)
        try:
            gw = win.get_window()
            if gw:
                gw.raise_()
            win.present()
        except Exception:
            pass
        return False
    GLib.timeout_add(160, _release)


def load_user_settings():
    defaults = {
        "search_style": "box",
        "search_label": "Search",
        "search_gleam": True,
        "web_engine": "google",
        "enable_calc": True,
        "enable_files": True,
        "scale_pct": 125,
        "auto_time": True,
        "timezone": "",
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


def sync_internet_time_async(callback=None, interactive_auth=False):
    """Auto-detect timezone via IP & sync clock via timedatectl/NTP/HTTP Date in background."""
    def _worker():
        tz = ""
        http_dt = None
        try:
            with urllib.request.urlopen("http://ip-api.com/line/?fields=timezone", timeout=3.0) as r:
                tz = r.read().decode("utf-8").strip()
                hdr_date = r.headers.get("Date")
                if hdr_date:
                    http_dt = email.utils.parsedate_to_datetime(hdr_date)
        except Exception:
            try:
                req = urllib.request.Request("https://www.google.com", method="HEAD")
                with urllib.request.urlopen(req, timeout=3.0) as r:
                    hdr_date = r.headers.get("Date")
                    if hdr_date:
                        http_dt = email.utils.parsedate_to_datetime(hdr_date)
            except Exception:
                pass

        # Save detected timezone & offset so UI clock stays accurate even without root
        cfg = load_user_settings()
        if tz and "/" in tz:
            cfg["timezone"] = tz
        if http_dt is not None:
            offset_sec = http_dt.timestamp() - time.time()
            # Apply soft offset for minute-level skew only; ignore exact timezone/RTC-local 5h jumps
            cfg["ntp_offset_sec"] = round(offset_sec, 2) if (10 < abs(offset_sec) < 1800) else 0
        save_user_settings(cfg)

        # Apply OS-level timezone + NTP via timedatectl (or pkexec if requested)
        cmds = []
        if tz and "/" in tz:
            cmds.append(f"timedatectl set-timezone {shlex.quote(tz)}")
        cmds.append("timedatectl set-ntp true")
        if http_dt is not None:
            utc_str = http_dt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            cmds.append(f"timedatectl set-time {shlex.quote(utc_str)} || date -u -s {shlex.quote(utc_str)}")
        joined = " ; ".join(cmds)

        ok = False
        res = subprocess.run(joined, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            ok = True
        elif interactive_auth:
            res2 = subprocess.run(
                ["pkexec", "bash", "-c", joined],
                capture_output=True,
                text=True,
            )
            ok = res2.returncode == 0

        msg = (
            f"Synced ({tz or 'UTC'})"
            if ok
            else (f"Clock aligned via Internet ({tz or 'UTC'})" if http_dt else "Check internet connection")
        )
        if callback:
            GLib.idle_add(callback, ok, msg, tz)

    threading.Thread(target=_worker, daemon=True).start()


# ==============================================================================
#  1. WINDOWS 11 TASK VIEW (Open Windows Switcher + Virtual Desktops)
# ==============================================================================
class TaskViewOverlay(Gtk.Window):
    def __init__(self, on_close):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.set_title("Task View")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_app_paintable(True)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)

        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        g = mon.get_geometry()
        self.set_size_request(g.width, g.height - 66)
        self.resize(g.width, g.height - 66)
        self.move(g.x, g.y)

        self.wnck = Wnck.Screen.get_default()
        self.wnck.force_update()

        self.connect("draw", self._draw_backdrop)
        self.connect("key-press-event", self._on_key)

        # Click outside cards closes Task View
        eb = Gtk.EventBox()
        eb.set_visible_window(False)
        eb.connect("button-press-event", lambda _, ev: self._bg_click(ev))
        self.add(eb)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        root.set_margin_top(36)
        root.set_margin_bottom(24)
        root.set_margin_start(48)
        root.set_margin_end(48)
        eb.add(root)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        tl = Gtk.Label(xalign=0)
        tl.set_markup("<span size='15500' weight='700' color='#ECFDF5'>Task View</span>")
        hdr.pack_start(tl, True, True, 0)

        hint = Gtk.Label(label="Click a window to switch • Esc to close")
        hint.get_style_context().add_class("muted-label")
        hdr.pack_end(hint, False, False, 8)

        cb = Gtk.Button(label="✕")
        cb.get_style_context().add_class("pill-btn")
        cb.connect("clicked", lambda *_: self.close_view())
        hdr.pack_end(cb, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # Scrollable Windows Grid
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.flow = Gtk.FlowBox()
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_max_children_per_line(4)
        self.flow.set_min_children_per_line(2)
        self.flow.set_row_spacing(18)
        self.flow.set_column_spacing(18)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        sc.add(self.flow)
        root.pack_start(sc, True, True, 0)

        # Bottom Virtual Desktops Bar
        self.desk_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.desk_bar.set_halign(Gtk.Align.CENTER)
        self.desk_bar.get_style_context().add_class("mica-card")
        self.desk_bar.set_margin_top(6)
        root.pack_end(self.desk_bar, False, False, 0)

        self.refresh()

    def _bg_click(self, ev):
        if ev.button == 1:
            self.close_view()
            return True
        return False

    def _on_key(self, _, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close_view()
            return True
        return False

    def close_view(self):
        self.hide()
        if self.on_close:
            self.on_close()

    def _draw_backdrop(self, widget, ctx):
        alloc = widget.get_allocation()
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0.03, 0.06, 0.045, 0.84)
        ctx.rectangle(0, 0, alloc.width, alloc.height)
        ctx.fill()
        ctx.set_operator(cairo.OPERATOR_OVER)
        return False

    def refresh(self):
        self.wnck.force_update()
        for ch in self.flow.get_children():
            self.flow.remove(ch)

        active_ws = self.wnck.get_active_workspace()
        active_win = self.wnck.get_active_window()

        wins = [
            w for w in self.wnck.get_windows()
            if not w.is_skip_tasklist()
            and not w.is_skip_pager()
            and w.get_window_type() not in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK, Wnck.WindowType.SPLASHSCREEN)
            and w.get_name() != "Win11-Taskbar-Muheeb"
        ]

        if not wins:
            empty = Gtk.Label()
            empty.set_markup("<span size='13000' color='#9EB3A8'>No open windows on this desktop</span>")
            self.flow.add(empty)
        else:
            for w in wins:
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
                card.get_style_context().add_class("widget-subcard")
                card.set_size_request(280, 175)

                top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                pb = w.get_icon()
                if pb:
                    top.pack_start(
                        Gtk.Image.new_from_pixbuf(pb.scale_simple(24, 24, GdkPixbuf.InterpType.BILINEAR)),
                        False, False, 0,
                    )
                title = Gtk.Label(label=w.get_name() or w.get_class_group_name() or "Window", xalign=0)
                title.set_ellipsize(Pango.EllipsizeMode.END)
                title.set_max_width_chars(22)
                title.get_style_context().add_class("section-title")
                top.pack_start(title, True, True, 0)

                xbtn = Gtk.Button(label="✕")
                xbtn.get_style_context().add_class("pill-btn")
                xbtn.connect("clicked", lambda _, win=w: (win.close(Gdk.CURRENT_TIME), GLib.timeout_add(150, self.refresh)))
                top.pack_end(xbtn, False, False, 0)
                card.pack_start(top, False, False, 0)

                # Preview Body Button
                sw_btn = Gtk.Button()
                sw_btn.get_style_context().add_class("accent-btn" if w == active_win else "qs-tile")
                vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                vb.set_valign(Gtk.Align.CENTER)
                big_pb = w.get_icon()
                if big_pb:
                    vb.pack_start(
                        Gtk.Image.new_from_pixbuf(big_pb.scale_simple(52, 52, GdkPixbuf.InterpType.BILINEAR)),
                        False, False, 0,
                    )
                ws = w.get_workspace()
                ws_name = ws.get_name() if ws else "Desktop"
                sub = Gtk.Label(label=f"{w.get_class_group_name() or 'App'} • {ws_name}")
                sub.set_ellipsize(Pango.EllipsizeMode.END)
                vb.pack_start(sub, False, False, 0)
                sw_btn.add(vb)
                sw_btn.connect("clicked", lambda _, win=w: self._focus_window(win))
                card.pack_start(sw_btn, True, True, 0)

                self.flow.add(card)

        # Virtual Desktops Strip
        for ch in self.desk_bar.get_children():
            self.desk_bar.remove(ch)

        inner_d = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        inner_d.set_margin_top(10)
        inner_d.set_margin_bottom(10)
        inner_d.set_margin_start(14)
        inner_d.set_margin_end(14)

        workspaces = self.wnck.get_workspaces()
        for idx, ws in enumerate(workspaces, start=1):
            db = Gtk.Button(label=f"Desktop {idx}")
            db.get_style_context().add_class("accent-btn" if ws == active_ws else "pill-btn")
            db.connect("clicked", lambda _, wspace=ws: (wspace.activate(Gdk.CURRENT_TIME), self.close_view()))
            inner_d.pack_start(db, False, False, 0)

        add_d = Gtk.Button(label="+ New desktop")
        add_d.get_style_context().add_class("pill-btn")
        add_d.connect("clicked", lambda *_: self._add_workspace())
        inner_d.pack_start(add_d, False, False, 0)

        if len(workspaces) > 1:
            rem_d = Gtk.Button(label="− Remove last")
            rem_d.get_style_context().add_class("pill-btn")
            rem_d.connect("clicked", lambda *_: self._remove_workspace())
            inner_d.pack_start(rem_d, False, False, 0)

        self.desk_bar.pack_start(inner_d, False, False, 0)
        self.show_all()

    def _focus_window(self, win):
        ts = Gdk.CURRENT_TIME
        ws = win.get_workspace()
        if ws and ws != self.wnck.get_active_workspace():
            ws.activate(ts)
        if win.is_minimized():
            win.unminimize(ts)
        win.activate(ts)
        self.close_view()

    def _add_workspace(self):
        n = self.wnck.get_workspace_count()
        self.wnck.change_workspace_count(n + 1)
        GLib.timeout_add(120, self.refresh)

    def _remove_workspace(self):
        n = self.wnck.get_workspace_count()
        if n > 1:
            self.wnck.change_workspace_count(n - 1)
            GLib.timeout_add(120, self.refresh)


# ==============================================================================
#  2. WINDOWS 11 TASK MANAGER (Processes, Live Sparklines & Progress Bars, Startup)
# ==============================================================================
class SparklineCanvas(Gtk.DrawingArea):
    def __init__(self, color=(0.20, 0.83, 0.60)):
        super().__init__()
        self.history = collections.deque([0.0] * 45, maxlen=45)
        self.color = color
        self.set_size_request(-1, 88)
        self.connect("draw", self._on_draw)

    def push(self, pct):
        self.history.append(max(0.0, min(100.0, float(pct))))
        self.queue_draw()

    def _on_draw(self, widget, ctx):
        alloc = widget.get_allocation()
        w, h = alloc.width, alloc.height
        if w <= 2 or h <= 2:
            return False

        # Background + subtle grid
        ctx.set_source_rgba(0.06, 0.11, 0.085, 0.95)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()

        ctx.set_source_rgba(0.20, 0.83, 0.60, 0.12)
        ctx.set_line_width(1.0)
        for frac in (0.25, 0.5, 0.75):
            y = h * frac
            ctx.move_to(0, y)
            ctx.line_to(w, y)
        for frac in (0.25, 0.5, 0.75):
            x = w * frac
            ctx.move_to(x, 0)
            ctx.line_to(x, h)
        ctx.stroke()

        pts = list(self.history)
        step = w / max(1, len(pts) - 1)
        r, g, b = self.color

        # Fill area
        ctx.new_sub_path()
        ctx.move_to(0, h)
        for i, val in enumerate(pts):
            ctx.line_to(i * step, h - (val / 100.0) * (h - 6) - 2)
        ctx.line_to(w, h)
        ctx.close_path()
        ctx.set_source_rgba(r, g, b, 0.22)
        ctx.fill()

        # Crisp top stroke
        ctx.new_sub_path()
        for i, val in enumerate(pts):
            x = i * step
            y = h - (val / 100.0) * (h - 6) - 2
            if i == 0:
                ctx.move_to(x, y)
            else:
                ctx.line_to(x, y)
        ctx.set_source_rgba(r, g, b, 0.96)
        ctx.set_line_width(2.0)
        ctx.stroke()

        # Outer border
        ctx.set_source_rgba(r, g, b, 0.35)
        ctx.set_line_width(1.0)
        ctx.rectangle(0.5, 0.5, w - 1, h - 1)
        ctx.stroke()
        return False


class TaskManagerWindow(Gtk.Window):
    def __init__(self, on_close):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.set_title("Task Manager")
        self.set_default_size(940, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", lambda *_: (self.hide(), self._stop(), self.on_close() if self.on_close else None, True)[3])

        self._timer_id = None
        self._last_net = psutil.net_io_counters() if psutil else None

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.get_style_context().add_class("mica-card")
        self.add(root)

        # Left Windows 11 Navigation Rail
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        rail.set_size_request(195, -1)
        rail.set_margin_top(16)
        rail.set_margin_bottom(16)
        rail.set_margin_start(12)
        rail.set_margin_end(8)

        hdr = Gtk.Label(xalign=0)
        hdr.set_markup("<span size='12500' weight='700' color='#34D399'>Task Manager</span>")
        hdr.set_margin_bottom(8)
        rail.pack_start(hdr, False, False, 4)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)

        self.nav_btns = {}
        for sid, slbl in [
            ("processes", "📊  Processes"),
            ("performance", "⚡  Performance"),
            ("startup", "🚀  Startup apps"),
        ]:
            b = Gtk.Button(label=slbl)
            b.get_child().set_xalign(0)
            b.get_style_context().add_class("accent-btn" if sid == "processes" else "pill-btn")
            b.connect("clicked", lambda _, s=sid: self._switch_tab(s))
            self.nav_btns[sid] = b
            rail.pack_start(b, False, False, 0)

        rail.pack_start(Gtk.Box(), True, True, 0)
        close_b = Gtk.Button(label="Close")
        close_b.get_style_context().add_class("pill-btn")
        close_b.connect("clicked", lambda *_: (self.hide(), self._stop(), self.on_close() if self.on_close else None))
        rail.pack_end(close_b, False, False, 0)

        root.pack_start(rail, False, False, 0)
        root.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content.set_margin_top(14)
        content.set_margin_bottom(14)
        content.set_margin_start(16)
        content.set_margin_end(16)
        content.pack_start(self.stack, True, True, 0)
        root.pack_start(content, True, True, 0)

        self.stack.add_named(self._build_processes_tab(), "processes")
        self.stack.add_named(self._build_performance_tab(), "performance")
        self.stack.add_named(self._build_startup_tab(), "startup")

    def _switch_tab(self, sid):
        for k, b in self.nav_btns.items():
            ctx = b.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if k == sid else "pill-btn")
        self.stack.set_visible_child_name(sid)

    def _build_processes_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.proc_search = Gtk.Entry()
        self.proc_search.set_placeholder_text("Filter processes by name or PID...")
        self.proc_search.get_style_context().add_class("search-pill")
        self.proc_search.connect("changed", lambda *_: self._refresh_data())
        top.pack_start(self.proc_search, True, True, 0)

        self.summary_lbl = Gtk.Label(label="CPU: --%  •  RAM: --%")
        self.summary_lbl.get_style_context().add_class("muheeb-badge")
        top.pack_start(self.summary_lbl, False, False, 0)

        end_btn = Gtk.Button(label="End task")
        end_btn.get_style_context().add_class("accent-btn")
        end_btn.connect("clicked", self._end_selected_task)
        top.pack_end(end_btn, False, False, 0)
        box.pack_start(top, False, False, 0)

        # Store: Name, PID, CPU%, MEM_MB, CPU_FLOAT, MEM_FLOAT
        self.proc_store = Gtk.ListStore(str, int, str, str, int, int)
        self.proc_view = Gtk.TreeView(model=self.proc_store)
        self.proc_view.set_headers_clickable(True)

        r_txt = Gtk.CellRendererText()
        col_name = Gtk.TreeViewColumn("Name", r_txt, text=0)
        col_name.set_expand(True)
        col_name.set_sort_column_id(0)
        self.proc_view.append_column(col_name)

        col_pid = Gtk.TreeViewColumn("PID", r_txt, text=1)
        col_pid.set_sort_column_id(1)
        self.proc_view.append_column(col_pid)

        r_prog1 = Gtk.CellRendererProgress()
        col_cpu = Gtk.TreeViewColumn("CPU", r_prog1, value=4, text=2)
        col_cpu.set_min_width(130)
        col_cpu.set_sort_column_id(4)
        self.proc_view.append_column(col_cpu)

        r_prog2 = Gtk.CellRendererProgress()
        col_mem = Gtk.TreeViewColumn("Memory", r_prog2, value=5, text=3)
        col_mem.set_min_width(150)
        col_mem.set_sort_column_id(5)
        self.proc_view.append_column(col_mem)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sc.add(self.proc_view)
        box.pack_start(sc, True, True, 0)
        return box

    def _build_performance_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)

        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_row_homogeneous(True)
        grid.set_column_spacing(14)
        grid.set_row_spacing(14)

        self.cpu_graph = SparklineCanvas((0.20, 0.83, 0.60))
        self.ram_graph = SparklineCanvas((0.06, 0.73, 0.51))
        self.dsk_graph = SparklineCanvas((0.25, 0.78, 0.90))
        self.net_graph = SparklineCanvas((0.96, 0.78, 0.25))

        self.cpu_pb = Gtk.ProgressBar()
        self.ram_pb = Gtk.ProgressBar()
        self.dsk_pb = Gtk.ProgressBar()
        self.net_pb = Gtk.ProgressBar()

        self.cpu_lbl = Gtk.Label(xalign=0)
        self.ram_lbl = Gtk.Label(xalign=0)
        self.dsk_lbl = Gtk.Label(xalign=0)
        self.net_lbl = Gtk.Label(xalign=0)

        cards = [
            ("CPU", self.cpu_lbl, self.cpu_pb, self.cpu_graph),
            ("Memory (RAM)", self.ram_lbl, self.ram_pb, self.ram_graph),
            ("Disk (/)", self.dsk_lbl, self.dsk_pb, self.dsk_graph),
            ("Network Throughput", self.net_lbl, self.net_pb, self.net_graph),
        ]
        for idx, (title, lbl, pb, gr) in enumerate(cards):
            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            c.get_style_context().add_class("widget-subcard")
            t = Gtk.Label(label=title, xalign=0)
            t.get_style_context().add_class("section-title")
            lbl.get_style_context().add_class("muted-label")
            c.pack_start(t, False, False, 0)
            c.pack_start(lbl, False, False, 0)
            c.pack_start(pb, False, False, 0)
            c.pack_start(gr, True, True, 0)
            grid.attach(c, idx % 2, idx // 2, 1, 1)

        box.pack_start(grid, True, True, 0)
        return box

    def _build_startup_tab(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        lbl = Gtk.Label(label="Login & Startup Applications (~/.config/autostart)", xalign=0)
        lbl.get_style_context().add_class("section-title")
        box.pack_start(lbl, False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.startup_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sc.add(self.startup_list)
        box.pack_start(sc, True, True, 0)
        self._load_startup()
        return box

    def _load_startup(self):
        for ch in self.startup_list.get_children():
            self.startup_list.remove(ch)
        adir = os.path.expanduser("~/.config/autostart")
        if os.path.isdir(adir):
            for fn in sorted(os.listdir(adir)):
                if not fn.endswith(".desktop"):
                    continue
                fp = os.path.join(adir, fn)
                txt = open(fp, encoding="utf-8", errors="ignore").read()
                hidden = "Hidden=true" in txt
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                row.get_style_context().add_class("notif-item")
                row.pack_start(Gtk.Label(label=fn.replace(".desktop", ""), xalign=0), True, True, 0)
                st = Gtk.Label(label="Disabled" if hidden else "Enabled")
                st.get_style_context().add_class("muted-label")
                row.pack_end(st, False, False, 8)
                self.startup_list.pack_start(row, False, False, 0)

    def _end_selected_task(self, *_):
        sel = self.proc_view.get_selection()
        model, it = sel.get_selected()
        if it:
            pid = model[it][1]
            try:
                os.kill(pid, 15)
                GLib.timeout_add(300, self._refresh_data)
            except Exception as e:
                spawn_detached(f"notify-send 'Task Manager' 'Could not end PID {pid}: {e}'")

    def _refresh_data(self):
        if not self.get_visible() or not psutil:
            return False

        cpu = psutil.cpu_percent(interval=None)
        vm = psutil.virtual_memory()
        dsk = psutil.disk_usage("/")

        net_now = psutil.net_io_counters()
        net_kbps = 0.0
        if self._last_net:
            dt = 1.5
            diff = (net_now.bytes_sent - self._last_net.bytes_sent) + (net_now.bytes_recv - self._last_net.bytes_recv)
            net_kbps = max(0.0, diff / dt / 1024.0)
        self._last_net = net_now

        self.summary_lbl.set_text(f"CPU: {cpu:.0f}%  •  RAM: {vm.percent:.0f}%")

        # Update Performance Tab
        self.cpu_pb.set_fraction(min(1.0, cpu / 100.0))
        self.cpu_lbl.set_text(f"{cpu:.1f}%  •  {psutil.cpu_count()} logical processors")
        self.cpu_graph.push(cpu)

        used_gb = (vm.total - vm.available) / (1024 ** 3)
        tot_gb = vm.total / (1024 ** 3)
        self.ram_pb.set_fraction(min(1.0, vm.percent / 100.0))
        self.ram_lbl.set_text(f"{used_gb:.1f} / {tot_gb:.1f} GB ({vm.percent:.0f}%)")
        self.ram_graph.push(vm.percent)

        dsk_used = dsk.used / (1024 ** 3)
        dsk_tot = dsk.total / (1024 ** 3)
        self.dsk_pb.set_fraction(min(1.0, dsk.percent / 100.0))
        self.dsk_lbl.set_text(f"{dsk_used:.1f} / {dsk_tot:.1f} GB ({dsk.percent:.0f}%)")
        self.dsk_graph.push(dsk.percent)

        net_pct = min(100.0, net_kbps / 50.0)
        self.net_pb.set_fraction(min(1.0, net_pct / 100.0))
        self.net_lbl.set_text(f"{net_kbps:.1f} KB/s live traffic")
        self.net_graph.push(net_pct)

        # Update Processes List (only rebuild when Processes tab is visible to stay ultra-light)
        if self.stack.get_visible_child_name() == "processes":
            q = self.proc_search.get_text().strip().lower()
            rows = []
            for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
                try:
                    info = p.info
                    nm = info["name"] or ""
                    pid = info["pid"]
                    if q and q not in nm.lower() and q not in str(pid):
                        continue
                    c = min(100.0, float(info["cpu_percent"] or 0.0))
                    m_mb = (info["memory_info"].rss / (1024 * 1024)) if info["memory_info"] else 0.0
                    m_pct = min(100.0, (m_mb / max(1.0, vm.total / (1024 * 1024))) * 100.0)
                    rows.append((nm, pid, f"{c:.1f}%", f"{m_mb:.1f} MB", int(c), int(m_pct)))
                except Exception:
                    pass
            rows.sort(key=lambda r: (r[4], r[5]), reverse=True)
            self.proc_store.clear()
            for r in rows[:65]:
                self.proc_store.append(list(r))
        return True

    def present_win(self):
        if psutil:
            psutil.cpu_percent(interval=None)
        self._load_startup()
        self.show_all()
        force_present_window(self)
        self._refresh_data()
        if not self._timer_id:
            self._timer_id = GLib.timeout_add(1500, self._refresh_data)

    def _stop(self):
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = None


# ==============================================================================
#  3. WINDOWS 11 SETTINGS & CONTROL PANEL + AUTO INTERNET TIME SYNC
# ==============================================================================
class SettingsControlWindow(Gtk.Window):
    def __init__(self, repo_root, on_close, initial_tab="system"):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.repo_root = repo_root
        self.on_close = on_close
        self.cfg = load_user_settings()
        self.set_title("Settings & Control Panel")
        self.set_default_size(940, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", lambda *_: (self.hide(), self.on_close() if self.on_close else None, True)[2])

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.get_style_context().add_class("mica-card")
        self.add(root)

        # Left Navigation Sidebar
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        rail.set_size_request(225, -1)
        rail.set_margin_top(16)
        rail.set_margin_bottom(16)
        rail.set_margin_start(12)
        rail.set_margin_end(8)

        hdr = Gtk.Label(xalign=0)
        hdr.set_markup(f"<span size='12500' weight='700' color='{get_theme()['bright']}'>Settings</span>")
        hdr.set_margin_bottom(8)
        rail.pack_start(hdr, False, False, 4)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)

        self.nav_btns = {}
        pages = [
            ("system", "🖥️  System"),
            ("network", "📶  Network & internet"),
            ("bluetooth", "ᛒ  Bluetooth & devices"),
            ("personalization", "🎨  Personalization"),
            ("time", "🕒  Time & language"),
            ("controlpanel", "🎛️  Control Panel"),
        ]
        for pid, plbl in pages:
            b = Gtk.Button(label=plbl)
            b.get_child().set_xalign(0)
            b.get_style_context().add_class("accent-btn" if pid == initial_tab else "pill-btn")
            b.connect("clicked", lambda _, p=pid: self.switch_tab(p))
            self.nav_btns[pid] = b
            rail.pack_start(b, False, False, 0)

        rail.pack_start(Gtk.Box(), True, True, 0)
        close_b = Gtk.Button(label="Close")
        close_b.get_style_context().add_class("pill-btn")
        close_b.connect("clicked", lambda *_: (self.hide(), self.on_close() if self.on_close else None))
        rail.pack_end(close_b, False, False, 0)

        root.pack_start(rail, False, False, 0)
        root.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        wrap.set_margin_top(18)
        wrap.set_margin_bottom(18)
        wrap.set_margin_start(22)
        wrap.set_margin_end(22)
        wrap.pack_start(self.stack, True, True, 0)
        sc.add(wrap)
        root.pack_start(sc, True, True, 0)

        self.stack.add_named(self._build_system_page(), "system")
        self.stack.add_named(self._build_network_page(), "network")
        self.stack.add_named(self._build_bluetooth_page(), "bluetooth")
        self.stack.add_named(self._build_personalization_page(), "personalization")
        self.stack.add_named(self._build_time_page(), "time")
        self.stack.add_named(self._build_control_panel_page(), "controlpanel")

        self.switch_tab(initial_tab)

    def switch_tab(self, pid):
        for k, b in self.nav_btns.items():
            ctx = b.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if k == pid else "pill-btn")
        self.stack.set_visible_child_name(pid)

    def _card(self, title):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("widget-subcard")
        t = Gtk.Label(label=title, xalign=0)
        t.get_style_context().add_class("section-title")
        box.pack_start(t, False, False, 0)
        return box

    def _build_system_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        # Display Scale
        dc = self._card("Display Scale & Layout")
        drow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cur_scale = int(self.cfg.get("scale_pct", 125))
        for pct, slbl in [(100, "100%"), (125, "125% (Recommended)"), (150, "150%")]:
            db = Gtk.Button(label=slbl)
            db._pct = pct
            db.get_style_context().add_class("accent-btn" if cur_scale == pct else "pill-btn")
            db.connect("clicked", self._set_scale, pct, drow)
            drow.pack_start(db, True, True, 0)
        dc.pack_start(drow, False, False, 0)
        box.pack_start(dc, False, False, 0)

        # Storage Progress Bar
        sc = self._card("Storage & Memory Health")
        if psutil:
            dsk = psutil.disk_usage("/")
            vm = psutil.virtual_memory()
            for lbl, pct, info in [
                ("System Drive (/)", dsk.percent, f"{dsk.used / (1024**3):.1f} GB used of {dsk.total / (1024**3):.1f} GB"),
                ("Memory (RAM)", vm.percent, f"{(vm.total - vm.available) / (1024**3):.1f} GB used of {vm.total / (1024**3):.1f} GB"),
            ]:
                r = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                rh = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
                rh.pack_start(Gtk.Label(label=lbl, xalign=0), True, True, 0)
                il = Gtk.Label(label=info)
                il.get_style_context().add_class("muted-label")
                rh.pack_end(il, False, False, 0)
                pb = Gtk.ProgressBar()
                pb.set_fraction(min(1.0, pct / 100.0))
                r.pack_start(rh, False, False, 0)
                r.pack_start(pb, False, False, 0)
                sc.pack_start(r, False, False, 0)
        box.pack_start(sc, False, False, 0)

        # Quick System Actions
        ac = self._card("System Tools")
        arow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for lbl, cmd in [
            ("📊 Task Manager", "win11-muheeb taskmgr"),
            ("🖥️ Display Monitors", "xfce4-display-settings"),
            ("🔋 Power & Sleep", "xfce4-power-manager-settings"),
            ("ℹ️ About & Info", "win11-muheeb winver"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("pill-btn")
            b.connect("clicked", lambda _, c=cmd: spawn_detached(c))
            arow.pack_start(b, True, True, 0)
        ac.pack_start(arow, False, False, 0)
        box.pack_start(ac, False, False, 0)

        # Settings Watermark & Developer Edition Attribution (only displayed inside Settings & About)
        wm = self._card("Edition & Theme Attribution")
        wml = Gtk.Label(xalign=0)
        wml.set_line_wrap(True)
        wml.set_markup(
            "<span weight='700' color='#34D399'>Windows 11 Pro • Dark Green Edition — Made by Muheeb</span>\n"
            "<span size='9400' color='#CFE3D9'>Author: <b>Muheeb Bin Nadeem</b>  •  Askari Bank Ltd: <tt>02110200000209</tt>  •  WhatsApp: <tt>0307 4171882</tt></span>"
        )
        wm.pack_start(wml, False, False, 0)
        box.pack_start(wm, False, False, 0)
        return box

    def _build_network_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        c = self._card("Wi-Fi & Network Status")
        ip = run_cmd("hostname -I | awk '{print $1}'") or "Not connected"
        ssid = run_cmd("nmcli -t -f active,ssid dev wifi list --rescan no | grep '^yes:' | cut -d: -f2") or "Disconnected"
        c.pack_start(Gtk.Label(label=f"Active Wi-Fi: {ssid}   •   Local IP: {ip}", xalign=0), False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for lbl, cmd in [
            ("📶 Open Wi-Fi Manager (Win+A)", "win11-muheeb control"),
            ("🌐 Network Connections (nm-connection-editor)", "nm-connection-editor"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("accent-btn" if "Win+A" in lbl else "pill-btn")
            b.connect("clicked", lambda _, cm=cmd: spawn_detached(cm))
            row.pack_start(b, True, True, 0)
        c.pack_start(row, False, False, 0)
        box.pack_start(c, False, False, 0)
        return box

    def _build_bluetooth_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        c = self._card("Bluetooth & Devices")
        c.pack_start(Gtk.Label(label="Pair, connect, or disconnect Bluetooth devices and printers.", xalign=0), False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for lbl, cmd in [
            ("ᛒ Manage Bluetooth (Win+A)", "win11-muheeb control"),
            ("🔵 Full Bluetooth Manager", "blueman-manager"),
            ("🖱️ Mouse & Touchpad", "xfce4-mouse-settings"),
            ("⌨️ Keyboard", "xfce4-keyboard-settings"),
        ]:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("pill-btn")
            b.connect("clicked", lambda _, cm=cmd: spawn_detached(cm))
            row.pack_start(b, True, True, 0)
        c.pack_start(row, False, False, 0)
        box.pack_start(c, False, False, 0)
        return box

    def _build_personalization_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        # Multi-Color Theme Switcher (Green, Blue, Red, Black)
        tc = self._card("Theme Color (Taskbar, Menus, Explorer & Wallpaper)")
        trow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cur_t = get_theme_name()
        for tid, tlbl in [
            ("green", "🟢 Dark Green"),
            ("blue", "🔵 Dark Blue"),
            ("red", "🔴 Dark Red"),
            ("black", "⚫ Pitch Black"),
        ]:
            tb = Gtk.Button(label=tlbl)
            tb.get_style_context().add_class("accent-btn" if cur_t == tid else "pill-btn")
            tb.connect("clicked", lambda _, t=tid: apply_accent_theme(t, self.repo_root, restart_shell=True))
            trow.pack_start(tb, True, True, 0)
        tc.pack_start(trow, False, False, 0)
        box.pack_start(tc, False, False, 0)

        wc = self._card("Background Wallpaper (Windows 11 Bloom)")
        wrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for lbl, fname in [
            ("🟢 Green", "win11-muheeb-dark.png"),
            ("🔵 Blue", "win11-muheeb-blue.png"),
            ("🔴 Red", "win11-muheeb-red.png"),
            ("⚫ Black", "win11-muheeb-black.png"),
            ("🌿 Light", "win11-muheeb-light.png"),
        ]:
            wb = Gtk.Button(label=lbl)
            wb.get_style_context().add_class("pill-btn")
            wb.connect("clicked", self._set_wallpaper, fname)
            wrow.pack_start(wb, True, True, 0)
        wc.pack_start(wrow, False, False, 0)
        box.pack_start(wc, False, False, 0)

        sc = self._card("Taskbar Search Style")
        srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for sid, slbl in [("box", "Search box"), ("compact", "Search icon and label"), ("icon", "Search icon only"), ("hidden", "Hide")]:
            sb = Gtk.Button(label=slbl)
            sb._sid = sid
            sb.get_style_context().add_class("accent-btn" if self.cfg.get("search_style") == sid else "pill-btn")
            sb.connect("clicked", self._apply_search_style, sid, srow)
            srow.pack_start(sb, True, True, 0)
        sc.pack_start(srow, False, False, 0)
        box.pack_start(sc, False, False, 0)

        # Windows 11 Login & Lock Screen (LightDM)
        lc = self._card("Login & Lock Screen (Windows 11 Appearance)")
        lrow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbtn = Gtk.Button(label="🔐  Apply Windows 11 Login Screen (sudo)")
        lbtn.get_style_context().add_class("accent-btn")
        lbtn.connect("clicked", lambda *_: spawn_detached(f"pkexec bash '{os.path.join(self.repo_root, 'bin', 'apply_win11_login.sh')}' '{self.repo_root}'"))
        pbtn = Gtk.Button(label="🚪  Preview Sign-Out & Power Screen")
        pbtn.get_style_context().add_class("pill-btn")
        pbtn.connect("clicked", lambda *_: spawn_detached("win11-muheeb power"))
        lrow.pack_start(lbtn, True, True, 0)
        lrow.pack_start(pbtn, True, True, 0)
        lc.pack_start(lrow, False, False, 0)
        box.pack_start(lc, False, False, 0)
        return box

    def _build_time_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        tc = self._card("Date & Time — Automatic Internet Sync (NTP)")

        self.time_readout = Gtk.Label(xalign=0)
        self._update_time_label()
        tc.pack_start(self.time_readout, False, False, 0)

        auto_chk = Gtk.CheckButton(label="Set time & time zone automatically from Internet (NTP)")
        auto_chk.set_active(bool(self.cfg.get("auto_time", True)))
        auto_chk.connect("toggled", self._on_auto_time_toggle)
        tc.pack_start(auto_chk, False, False, 0)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.sync_btn = Gtk.Button(label="⟳  Sync now with Internet")
        self.sync_btn.get_style_context().add_class("accent-btn")
        self.sync_btn.connect("clicked", self._on_sync_now)
        self.sync_status = Gtk.Label(label="Automatic internet clock ready")
        self.sync_status.get_style_context().add_class("muted-label")
        row.pack_start(self.sync_btn, False, False, 0)
        row.pack_start(self.sync_status, True, True, 0)
        tc.pack_start(row, False, False, 0)
        box.pack_start(tc, False, False, 0)
        return box

    def _build_control_panel_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        c = self._card("Control Panel — Adjust your computer's settings")

        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_column_spacing(10)
        grid.set_row_spacing(10)

        applets = [
            ("🛡️ System & Security", "Task Manager, Firewall & Kali Tweaks", "win11-muheeb taskmgr"),
            ("🌐 Network & Internet", "Wi-Fi Networks, VPN & Proxy", "nm-connection-editor"),
            ("🔊 Hardware & Sound", "Audio Devices, Mixer & Printers", "pavucontrol || xfce4-settings-manager"),
            ("🎨 Appearance", "Themes, Icons, Fonts & Desktop", "xfce4-appearance-settings"),
            ("🕒 Clock & Region", "Internet NTP Time & Timezone", None),
            ("🔋 Power Options", "Battery, Screen Sleep & Lid Actions", "xfce4-power-manager-settings"),
            ("🖱️ Devices & Input", "Mouse, Touchpad & Keyboard", "xfce4-mouse-settings"),
            ("🪟 Window Manager", "Titlebars, Snap & Workspaces", "xfwm4-settings"),
        ]
        for idx, (title, desc, cmd) in enumerate(applets):
            btn = Gtk.Button()
            btn.get_style_context().add_class("rec-row")
            vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            t = Gtk.Label(xalign=0)
            t.set_markup(f"<span weight='700' color='#34D399'>{GLib.markup_escape_text(title)}</span>")
            d = Gtk.Label(label=desc, xalign=0)
            d.get_style_context().add_class("muted-label")
            vb.pack_start(t, False, False, 0)
            vb.pack_start(d, False, False, 0)
            btn.add(vb)
            if cmd:
                btn.connect("clicked", lambda _, cm=cmd: spawn_detached(cm))
            else:
                btn.connect("clicked", lambda *_: self.switch_tab("time"))
            grid.attach(btn, idx % 2, idx // 2, 1, 1)

        c.pack_start(grid, True, True, 0)
        box.pack_start(c, True, True, 0)
        return box

    def _update_time_label(self):
        now = datetime.datetime.now()
        tz_info = run_cmd("timedatectl show -p Timezone --value") or self.cfg.get("timezone") or "Local"
        self.time_readout.set_markup(
            f"<span size='15000' weight='700'>{now.strftime('%I:%M:%S %p')}</span>  •  {now.strftime('%A, %B %d, %Y')}\n"
            f"<span color='#9EB3A8'>Time zone: {tz_info}</span>"
        )

    def _on_auto_time_toggle(self, chk):
        self.cfg["auto_time"] = chk.get_active()
        save_user_settings(self.cfg)
        if chk.get_active():
            self._on_sync_now(None)

    def _on_sync_now(self, _):
        self.sync_status.set_text("Contacting internet NTP & timezone...")
        sync_internet_time_async(self._on_sync_done, interactive_auth=True)

    def _on_sync_done(self, ok, msg, tz):
        self.sync_status.set_text(msg)
        self._update_time_label()
        return False

    def _set_scale(self, _, pct, container):
        self.cfg["scale_pct"] = pct
        save_user_settings(self.cfg)
        dpi = max(96, min(168, int(round(100.8 * pct / 100.0))))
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

    def _apply_search_style(self, _, sid, container):
        self.cfg["search_style"] = sid
        save_user_settings(self.cfg)
        for ch in container.get_children():
            ctx = ch.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if getattr(ch, "_sid", "") == sid else "pill-btn")

    def present_win(self, tab=None):
        self.show_all()
        if tab:
            self.switch_tab(tab)
        self._update_time_label()
        force_present_window(self)


# ==============================================================================
#  4. MICROSOFT STORE / PLAY STORE STYLE APP STORE (SUDO APT + CATALOG)
# ==============================================================================
STORE_CATALOG = [
    # Featured / Internet & Social
    {"name": "Brave Browser", "pkg": "brave-browser", "bin": "brave-browser", "icon": "brave-browser", "cat": "Internet", "featured": True, "desc": "Fast privacy-focused browser with built-in ad blocker"},
    {"name": "Firefox ESR", "pkg": "firefox-esr", "bin": "firefox-esr", "icon": "firefox-esr", "cat": "Internet", "featured": True, "desc": "Open-source web browser by Mozilla"},
    {"name": "Chromium", "pkg": "chromium", "bin": "chromium", "icon": "chromium", "cat": "Internet", "featured": False, "desc": "Open-source Chromium web browser"},
    {"name": "Telegram Desktop", "pkg": "telegram-desktop", "bin": "telegram-desktop", "icon": "telegram", "cat": "Internet", "featured": True, "desc": "Fast & secure cloud messaging desktop app"},
    {"name": "qBittorrent", "pkg": "qbittorrent", "bin": "qbittorrent", "icon": "qbittorrent", "cat": "Internet", "featured": False, "desc": "Lightweight open-source BitTorrent client"},
    {"name": "FileZilla", "pkg": "filezilla", "bin": "filezilla", "icon": "filezilla", "cat": "Internet", "featured": False, "desc": "Cross-platform FTP, FTPS and SFTP client"},
    {"name": "Thunderbird", "pkg": "thunderbird", "bin": "thunderbird", "icon": "thunderbird", "cat": "Internet", "featured": False, "desc": "Full-featured email, calendar & RSS client"},

    # Media & Creative
    {"name": "VLC Media Player", "pkg": "vlc", "bin": "vlc", "icon": "vlc", "cat": "Media", "featured": True, "desc": "Universal multimedia player for all video & audio formats"},
    {"name": "GIMP Image Editor", "pkg": "gimp", "bin": "gimp", "icon": "gimp", "cat": "Media", "featured": True, "desc": "Professional photo retouching & graphic design suite"},
    {"name": "OBS Studio", "pkg": "obs-studio", "bin": "obs", "icon": "com.obsproject.Studio", "cat": "Media", "featured": True, "desc": "Screen recording & live streaming studio"},
    {"name": "Audacity", "pkg": "audacity", "bin": "audacity", "icon": "audacity", "cat": "Media", "featured": False, "desc": "Multi-track audio editor and recorder"},
    {"name": "Kdenlive", "pkg": "kdenlive", "bin": "kdenlive", "icon": "kdenlive", "cat": "Media", "featured": False, "desc": "Non-linear multi-track video editing studio"},
    {"name": "Inkscape", "pkg": "inkscape", "bin": "inkscape", "icon": "org.inkscape.Inkscape", "cat": "Media", "featured": False, "desc": "Vector graphics editor for SVG & illustrations"},
    {"name": "Flameshot", "pkg": "flameshot", "bin": "flameshot", "icon": "org.flameshot.Flameshot", "cat": "Media", "featured": False, "desc": "Feature-rich screenshot & annotation tool"},

    # Developer & Terminal
    {"name": "VS Code", "pkg": "code", "bin": "code", "icon": "com.visualstudio.code", "cat": "Developer", "featured": True, "desc": "Modern AI-ready code editor & IDE"},
    {"name": "Git", "pkg": "git", "bin": "git", "icon": "git", "cat": "Developer", "featured": False, "desc": "Distributed version control system"},
    {"name": "Neovim", "pkg": "neovim", "bin": "nvim", "icon": "nvim", "cat": "Developer", "featured": False, "desc": "Hyperextensible Vim-based code editor"},
    {"name": "htop Monitor", "pkg": "htop", "bin": "htop", "icon": "htop", "cat": "Developer", "featured": True, "desc": "Interactive terminal process & CPU viewer"},
    {"name": "btop++", "pkg": "btop", "bin": "btop", "icon": "utilities-system-monitor", "cat": "Developer", "featured": False, "desc": "Stylish modern resource monitor for terminal"},
    {"name": "tmux", "pkg": "tmux", "bin": "tmux", "icon": "utilities-terminal", "cat": "Developer", "featured": False, "desc": "Terminal multiplexer for split panes & sessions"},
    {"name": "Docker Engine", "pkg": "docker.io", "bin": "docker", "icon": "application-x-executable", "cat": "Developer", "featured": False, "desc": "Container runtime for isolated apps & labs"},
    {"name": "Python 3 Pip", "pkg": "python3-pip", "bin": "pip3", "icon": "text-x-python", "cat": "Developer", "featured": False, "desc": "Official Python package installer"},
    {"name": "Fastfetch", "pkg": "fastfetch", "bin": "fastfetch", "icon": "utilities-terminal", "cat": "Developer", "featured": False, "desc": "Blazing-fast neofetch-style system info tool"},

    # Productivity & Utilities
    {"name": "LibreOffice Suite", "pkg": "libreoffice", "bin": "libreoffice", "icon": "libreoffice-writer", "cat": "Utilities", "featured": True, "desc": "Full Word, Excel & PowerPoint compatible office suite"},
    {"name": "GParted", "pkg": "gparted", "bin": "gparted", "icon": "gparted", "cat": "Utilities", "featured": False, "desc": "Graphical disk partition manager"},
    {"name": "Timeshift", "pkg": "timeshift", "bin": "timeshift-gtk", "icon": "timeshift", "cat": "Utilities", "featured": False, "desc": "System restore & snapshot backup utility"},
    {"name": "Disk Usage Analyzer", "pkg": "baobab", "bin": "baobab", "icon": "org.gnome.baobab", "cat": "Utilities", "featured": False, "desc": "Visual treemap storage space explorer"},
    {"name": "Calculator", "pkg": "gnome-calculator", "bin": "gnome-calculator", "icon": "accessories-calculator", "cat": "Utilities", "featured": False, "desc": "Scientific & programmer desktop calculator"},
    {"name": "BleachBit", "pkg": "bleachbit", "bin": "bleachbit", "icon": "bleachbit", "cat": "Utilities", "featured": False, "desc": "Free disk space cleaner & cache optimizer"},

    # Kali Security Suite
    {"name": "Nmap", "pkg": "nmap", "bin": "nmap", "icon": "nmap", "cat": "Security", "featured": True, "desc": "Network discovery and security port auditing scanner"},
    {"name": "Wireshark", "pkg": "wireshark", "bin": "wireshark", "icon": "wireshark", "cat": "Security", "featured": True, "desc": "Deep network protocol analyzer & packet sniffer"},
    {"name": "Burp Suite", "pkg": "burpsuite", "bin": "burpsuite", "icon": "burpsuite", "cat": "Security", "featured": False, "desc": "Web application security testing & proxy platform"},
    {"name": "SQLMap", "pkg": "sqlmap", "bin": "sqlmap", "icon": "utilities-terminal", "cat": "Security", "featured": False, "desc": "Automatic SQL injection & database takeover tool"},
    {"name": "Hydra", "pkg": "hydra", "bin": "hydra", "icon": "security-high", "cat": "Security", "featured": False, "desc": "Parallel network login cracker supporting 50+ protocols"},
    {"name": "Aircrack-ng", "pkg": "aircrack-ng", "bin": "aircrack-ng", "icon": "network-wireless", "cat": "Security", "featured": False, "desc": "Complete Wi-Fi security auditing suite"},
    {"name": "Gobuster", "pkg": "gobuster", "bin": "gobuster", "icon": "system-search", "cat": "Security", "featured": False, "desc": "High-speed directory & DNS brute-forcing tool"},
]


class AppInstallerWindow(Gtk.Window):
    """Microsoft Store / Play Store style Windows 11 App Store backed by sudo apt-get."""

    def __init__(self, on_close=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.set_title("App Store")
        self.set_default_size(980, 660)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", lambda *_: (self.hide(), self.on_close() if self.on_close else None, True)[2])

        self._installing = False
        self._pulse_id = None
        self._active_cat = "Home"
        self._apt_results = []
        self._installed_cache = set()
        self._refresh_installed_cache()

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.get_style_context().add_class("mica-card")
        self.add(root)

        # Left Store Navigation Rail
        rail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        rail.set_size_request(210, -1)
        rail.set_margin_top(16)
        rail.set_margin_bottom(16)
        rail.set_margin_start(14)
        rail.set_margin_end(10)

        brand = Gtk.Label(xalign=0)
        brand.set_markup(f"<span size='14000' weight='700' color='{get_theme()['bright']}'>🛍️  App Store</span>")
        brand.set_margin_bottom(8)
        rail.pack_start(brand, False, False, 0)

        self.cat_btns = {}
        cats = [
            ("Home", "🏠  Home & Featured"),
            ("Internet", "🌐  Internet & Social"),
            ("Media", "🎨  Media & Creative"),
            ("Developer", "🛠️  Developer & CLI"),
            ("Utilities", "📄  Productivity & Tools"),
            ("Security", "🛡️  Kali Security"),
            ("Installed", "✓  Installed Apps"),
        ]
        for cid, clbl in cats:
            b = Gtk.Button(label=clbl)
            b.get_child().set_xalign(0)
            b.get_style_context().add_class("accent-btn" if cid == "Home" else "pill-btn")
            b.connect("clicked", lambda _, c=cid: self._select_cat(c))
            self.cat_btns[cid] = b
            rail.pack_start(b, False, False, 0)

        rail.pack_start(Gtk.Box(), True, True, 0)

        ref_b = Gtk.Button(label="🔄  Refresh Store")
        ref_b.get_style_context().add_class("pill-btn")
        ref_b.connect("clicked", lambda *_: (self._refresh_installed_cache(), self._render_cards()))
        rail.pack_start(ref_b, False, False, 0)

        close_b = Gtk.Button(label="Close")
        close_b.get_style_context().add_class("pill-btn")
        close_b.connect("clicked", lambda *_: (self.hide(), self.on_close() if self.on_close else None))
        rail.pack_start(close_b, False, False, 0)

        root.pack_start(rail, False, False, 0)
        root.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        # Main Store Content
        main_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        main_col.set_margin_top(16)
        main_col.set_margin_bottom(14)
        main_col.set_margin_start(16)
        main_col.set_margin_end(16)
        root.pack_start(main_col, True, True, 0)

        # Search + Direct APT Install Row
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.pkg_entry = Gtk.Entry()
        self.pkg_entry.set_placeholder_text("Search apps in Store or type any Linux package name (e.g. vlc, nmap, neovim)...")
        self.pkg_entry.get_style_context().add_class("search-pill")
        self.pkg_entry.connect("changed", lambda *_: self._render_cards())
        self.pkg_entry.connect("activate", lambda *_: self._search_apt())
        top.pack_start(self.pkg_entry, True, True, 0)

        sbtn = Gtk.Button(label="🔍 Search APT")
        sbtn.get_style_context().add_class("pill-btn")
        sbtn.connect("clicked", lambda *_: self._search_apt())
        top.pack_start(sbtn, False, False, 0)

        self.inst_btn = Gtk.Button(label="⬇ Install (sudo)")
        self.inst_btn.get_style_context().add_class("accent-btn")
        self.inst_btn.connect("clicked", lambda *_: self._run_apt("install", self.pkg_entry.get_text().strip()))
        top.pack_start(self.inst_btn, False, False, 0)
        main_col.pack_start(top, False, False, 0)

        self.cat_title = Gtk.Label(xalign=0)
        self.cat_title.set_markup("<span size='12000' weight='700' color='#ECFDF5'>Featured Apps</span>")
        main_col.pack_start(self.cat_title, False, False, 0)

        # Scrollable 2-Column Store Card Grid
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.cards_flow = Gtk.FlowBox()
        self.cards_flow.set_valign(Gtk.Align.START)
        self.cards_flow.set_max_children_per_line(2)
        self.cards_flow.set_min_children_per_line(2)
        self.cards_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.cards_flow.set_column_spacing(10)
        self.cards_flow.set_row_spacing(10)
        sc.add(self.cards_flow)
        main_col.pack_start(sc, True, True, 0)

        # Bottom Progress + Collapsible Log Area
        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.status_lbl = Gtk.Label(label="Click any app's Install button or type a package name above.", xalign=0)
        self.status_lbl.get_style_context().add_class("muted-label")
        status_row.pack_start(self.status_lbl, True, True, 0)

        self.log_toggle = Gtk.ToggleButton(label="Show Install Log")
        self.log_toggle.get_style_context().add_class("pill-btn")
        self.log_toggle.connect("toggled", lambda b: self.log_sc.set_visible(b.get_active()))
        status_row.pack_end(self.log_toggle, False, False, 0)
        main_col.pack_start(status_row, False, False, 0)

        self.pb = Gtk.ProgressBar()
        self.pb.set_fraction(0.0)
        main_col.pack_start(self.pb, False, False, 0)

        self.log_sc = Gtk.ScrolledWindow()
        self.log_sc.set_size_request(-1, 115)
        self.log_sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_buf = self.log_view.get_buffer()
        self.log_sc.add(self.log_view)
        main_col.pack_start(self.log_sc, False, False, 0)

        self._render_cards()

    def _refresh_installed_cache(self):
        installed = set()
        for app in STORE_CATALOG:
            if app.get("bin") and shutil.which(app["bin"]):
                installed.add(app["pkg"])
        self._installed_cache = installed

    def _select_cat(self, cid):
        self._active_cat = cid
        self._apt_results = []
        for k, b in self.cat_btns.items():
            ctx = b.get_style_context()
            ctx.remove_class("accent-btn")
            ctx.remove_class("pill-btn")
            ctx.add_class("accent-btn" if k == cid else "pill-btn")
        self._render_cards()

    def _load_app_icon(self, icon_name, size=40):
        theme = Gtk.IconTheme.get_default()
        for cand in (icon_name, "system-software-install", "application-x-executable"):
            if not cand:
                continue
            try:
                pb = theme.load_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
                if pb:
                    return Gtk.Image.new_from_pixbuf(pb)
            except Exception:
                pass
        return Gtk.Image.new_from_icon_name("system-software-install", Gtk.IconSize.DND)

    def _make_store_card(self, item):
        pkg = item["pkg"]
        installed = pkg in self._installed_cache or (item.get("bin") and bool(shutil.which(item["bin"])))

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.get_style_context().add_class("widget-subcard")
        card.set_size_request(340, -1)

        card.pack_start(self._load_app_icon(item.get("icon"), 40), False, False, 2)

        info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_lbl = Gtk.Label(xalign=0)
        title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_lbl.set_markup(f"<span size='10800' weight='700' color='#ECFDF5'>{GLib.markup_escape_text(item['name'])}</span>")
        info_col.pack_start(title_lbl, False, False, 0)

        meta_lbl = Gtk.Label(xalign=0)
        badge = "Installed ✓" if installed else item.get("cat", "Package")
        col = get_theme()["bright"] if installed else get_theme()["muted"]
        meta_lbl.set_markup(f"<span size='8600' color='{col}'>{GLib.markup_escape_text(pkg)} • {GLib.markup_escape_text(badge)}</span>")
        info_col.pack_start(meta_lbl, False, False, 0)

        desc_lbl = Gtk.Label(xalign=0)
        desc_lbl.set_line_wrap(True)
        desc_lbl.set_lines(2)
        desc_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        desc_lbl.set_max_width_chars(34)
        desc_lbl.set_markup(f"<span size='8800' color='#CFE3D9'>{GLib.markup_escape_text(item.get('desc', ''))}</span>")
        info_col.pack_start(desc_lbl, False, False, 0)
        card.pack_start(info_col, True, True, 0)

        btn_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        btn_col.set_valign(Gtk.Align.CENTER)
        if installed:
            if item.get("bin"):
                ob = Gtk.Button(label="▶ Open")
                ob.get_style_context().add_class("accent-btn")
                ob.connect("clicked", lambda _, b=item["bin"]: spawn_detached(b))
                btn_col.pack_start(ob, False, False, 0)
            rb = Gtk.Button(label="Remove")
            rb.get_style_context().add_class("pill-btn")
            rb.connect("clicked", lambda _, p=pkg: self._run_apt("remove", p))
            btn_col.pack_start(rb, False, False, 0)
        else:
            ib = Gtk.Button(label="⬇ Get")
            ib.get_style_context().add_class("accent-btn")
            ib.connect("clicked", lambda _, p=pkg: self._run_apt("install", p))
            btn_col.pack_start(ib, False, False, 0)
        card.pack_end(btn_col, False, False, 0)
        return card

    def _render_cards(self):
        for ch in self.cards_flow.get_children():
            self.cards_flow.remove(ch)

        q = self.pkg_entry.get_text().strip().lower()
        items = []
        if self._apt_results and q:
            items = self._apt_results
            self.cat_title.set_markup(f"<span size='11500' weight='700' color='#ECFDF5'>APT Results for “{GLib.markup_escape_text(q)}”</span>")
        elif q:
            items = [
                a for a in STORE_CATALOG
                if q in a["name"].lower() or q in a["pkg"].lower() or q in a["desc"].lower()
            ]
            self.cat_title.set_markup(f"<span size='11500' weight='700' color='#ECFDF5'>Matching Store Apps (Press Enter to search full APT repo)</span>")
        elif self._active_cat == "Home":
            items = [a for a in STORE_CATALOG if a.get("featured")]
            self.cat_title.set_markup("<span size='11500' weight='700' color='#ECFDF5'>Featured &amp; Top Picks</span>")
        elif self._active_cat == "Installed":
            items = [a for a in STORE_CATALOG if a["pkg"] in self._installed_cache or (a.get("bin") and shutil.which(a["bin"]))]
            self.cat_title.set_markup("<span size='11500' weight='700' color='#ECFDF5'>Installed Store Apps</span>")
        else:
            items = [a for a in STORE_CATALOG if a["cat"] == self._active_cat]
            self.cat_title.set_markup(f"<span size='11500' weight='700' color='#ECFDF5'>{GLib.markup_escape_text(self._active_cat)} Apps</span>")

        if not items and q:
            items = [{"name": q, "pkg": q, "bin": q, "icon": q, "cat": "APT", "desc": "Direct package install via sudo apt-get"}]

        for item in items:
            self.cards_flow.add(self._make_store_card(item))
        self.cards_flow.show_all()

    def _append_log(self, line):
        it = self.log_buf.get_end_iter()
        self.log_buf.insert(it, line)
        adj = self.log_sc.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def _search_apt(self):
        q = self.pkg_entry.get_text().strip()
        if not q:
            self._apt_results = []
            self._render_cards()
            return
        self.status_lbl.set_text(f"Searching repository for '{q}'...")

        def _w():
            parsed = []
            if shutil.which("apt-cache"):
                out = run_cmd(f"apt-cache search --names-only {shlex.quote(q)} | head -n 20", timeout=5.0)
                if not out:
                    out = run_cmd(f"apt-cache search {shlex.quote(q)} | head -n 20", timeout=5.0)
                for ln in out.splitlines():
                    if " - " in ln:
                        pkg, desc = ln.split(" - ", 1)
                        pkg = pkg.strip()
                        parsed.append({"name": pkg.title(), "pkg": pkg, "bin": pkg, "icon": pkg, "cat": "APT Repo", "desc": desc.strip()})
            elif shutil.which("pacman"):
                out = run_cmd(f"pacman -Ss {shlex.quote(q)} | head -n 40", timeout=6.0)
                lines = out.splitlines()
                for i in range(0, len(lines) - 1, 2):
                    hdr = lines[i].split()[0] if lines[i].split() else ""
                    pkg = hdr.split("/")[-1].strip()
                    desc = lines[i + 1].strip()
                    if pkg:
                        parsed.append({"name": pkg.title(), "pkg": pkg, "bin": pkg, "icon": pkg, "cat": "Arch Repo", "desc": desc})
            elif shutil.which("dnf"):
                out = run_cmd(f"dnf search -q {shlex.quote(q)} | head -n 25", timeout=8.0)
                for ln in out.splitlines():
                    if ":" in ln:
                        pkg, desc = ln.split(":", 1)
                        pkg = pkg.split(".")[0].strip()
                        if pkg and not pkg.startswith("="):
                            parsed.append({"name": pkg.title(), "pkg": pkg, "bin": pkg, "icon": pkg, "cat": "Fedora Repo", "desc": desc.strip()})
            elif shutil.which("zypper"):
                out = run_cmd(f"zypper -q search {shlex.quote(q)} | tail -n +4 | head -n 20", timeout=8.0)
                for ln in out.splitlines():
                    parts = [p.strip() for p in ln.split("|")]
                    if len(parts) >= 4 and parts[1]:
                        parsed.append({"name": parts[1].title(), "pkg": parts[1], "bin": parts[1], "icon": parts[1], "cat": "openSUSE", "desc": parts[2]})

            def _apply():
                self._apt_results = parsed
                self._render_cards()
                self.status_lbl.set_text(f"Found {len(parsed)} packages for '{q}'.")
                return False

            GLib.idle_add(_apply)

        threading.Thread(target=_w, daemon=True).start()

    def _run_apt(self, action, raw_pkg=""):
        if self._installing:
            return
        raw = (raw_pkg or self.pkg_entry.get_text()).strip()
        pkgs = [p for p in raw.split() if p.replace("-", "").replace(".", "").replace("+", "").isalnum()]
        if not pkgs:
            self.status_lbl.set_text("Please enter or select a valid package name (e.g. vlc, htop).")
            return

        pkg_str = " ".join(pkgs)
        self._installing = True
        self.inst_btn.set_sensitive(False)
        self.log_buf.set_text("")
        self.log_toggle.set_active(True)
        self.log_sc.show()
        self.status_lbl.set_text(f"Running {action} for {pkg_str}...")
        self._pulse_id = GLib.timeout_add(90, lambda: (self.pb.pulse(), self._installing)[1])

        def _w():
            if shutil.which("apt-get"):
                if action == "install":
                    cmd = f"apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y {pkg_str}"
                else:
                    cmd = f"DEBIAN_FRONTEND=noninteractive apt-get remove -y {pkg_str}"
            elif shutil.which("pacman"):
                cmd = f"pacman -S --needed --noconfirm {pkg_str}" if action == "install" else f"pacman -R --noconfirm {pkg_str}"
            elif shutil.which("dnf"):
                cmd = f"dnf install -y {pkg_str}" if action == "install" else f"dnf remove -y {pkg_str}"
            elif shutil.which("zypper"):
                cmd = f"zypper --non-interactive install {pkg_str}" if action == "install" else f"zypper --non-interactive remove {pkg_str}"
            else:
                GLib.idle_add(self._append_log, "No supported package manager found (apt/pacman/dnf/zypper).\n")
                return

            has_nopass = subprocess.run("sudo -n true", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
            full_cmd = ["sudo", "bash", "-c", cmd] if has_nopass else ["pkexec", "bash", "-c", cmd]

            proc = subprocess.Popen(
                full_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            for ln in proc.stdout:
                GLib.idle_add(self._append_log, ln)
            rc = proc.wait()

            def _done():
                self._installing = False
                if self._pulse_id:
                    GLib.source_remove(self._pulse_id)
                    self._pulse_id = None
                self.pb.set_fraction(1.0 if rc == 0 else 0.0)
                self.inst_btn.set_sensitive(True)
                self._refresh_installed_cache()
                self._render_cards()
                if rc == 0:
                    self.status_lbl.set_text(f"Success: {pkg_str} {action}ed!")
                    spawn_detached(f"notify-send 'App Store' '{pkg_str} {action}ed successfully!'")
                else:
                    self.status_lbl.set_text(f"Failed (exit {rc}). Check package name or sudo password.")
                return False

            GLib.idle_add(_done)

        threading.Thread(target=_w, daemon=True).start()

    def present_win(self):
        self._refresh_installed_cache()
        self._render_cards()
        self.show_all()
        if not self.log_toggle.get_active():
            self.log_sc.hide()
        force_present_window(self)
        GLib.idle_add(self.pkg_entry.grab_focus)
