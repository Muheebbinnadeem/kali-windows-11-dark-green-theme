#!/usr/bin/env python3
"""
Centralized Windows 11 Multi-Accent Theme Engine (Green, Blue, Red, Black)
Manages CSS recoloring, transparent desktop rubberband selection, wallpaper switching,
LightDM login theme syncing, and live taskbar/daemon reload.
"""
import json
import os
import subprocess

CONFIG_DIR = os.path.expanduser("~/.config/win11-muheeb")
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.json")

THEMES = {
    "green": {
        "name": "Dark Green",
        "accent": "#10B981",
        "bright": "#34D399",
        "dark": "#059669",
        "soft": "#6EE7B7",
        "text": "#ECFDF5",
        "muted": "#9EB3A8",
        "accent_rgb": "16, 185, 129",
        "bright_rgb": "52, 211, 153",
        "dark_rgb": "5, 150, 105",
        "card_bg": "rgba(15, 24, 20, 0.97)",
        "footer_bg": "rgba(10, 16, 13, 0.97)",
        "sub_bg": "rgba(24, 38, 31, 0.92)",
        "tile_bg": "rgba(29, 45, 37, 0.92)",
        "pill_bg": "rgba(32, 49, 41, 0.88)",
        "bar_bg": (0.055, 0.095, 0.075, 0.96),
        "bar_border": (0.35, 0.85, 0.65, 0.22),
        "accent_f": (0.20, 0.83, 0.60),
        "logo_quads": [(0.20, 0.83, 0.60), (0.02, 0.59, 0.41), (0.06, 0.73, 0.51), (0.02, 0.37, 0.27)],
        "wallpaper": "win11-muheeb-dark.png",
        "thunar_bg": "#0E1713",
        "thunar_bar": "#13201A",
        "thunar_side": "#101B16",
        "thunar_view": "#0D1511",
        "menu_bg": "#14221C",
    },
    "blue": {
        "name": "Dark Blue",
        "accent": "#3B82F6",
        "bright": "#60A5FA",
        "dark": "#2563EB",
        "soft": "#93C5FD",
        "text": "#EFF6FF",
        "muted": "#9CAEC4",
        "accent_rgb": "59, 130, 246",
        "bright_rgb": "96, 165, 250",
        "dark_rgb": "37, 99, 235",
        "card_bg": "rgba(14, 20, 31, 0.97)",
        "footer_bg": "rgba(10, 14, 22, 0.97)",
        "sub_bg": "rgba(22, 32, 48, 0.92)",
        "tile_bg": "rgba(28, 40, 58, 0.92)",
        "pill_bg": "rgba(31, 44, 65, 0.88)",
        "bar_bg": (0.055, 0.078, 0.120, 0.96),
        "bar_border": (0.38, 0.65, 0.98, 0.26),
        "accent_f": (0.38, 0.65, 0.98),
        "logo_quads": [(0.38, 0.65, 0.98), (0.15, 0.39, 0.92), (0.23, 0.51, 0.96), (0.11, 0.31, 0.85)],
        "wallpaper": "win11-muheeb-blue.png",
        "thunar_bg": "#0D131E",
        "thunar_bar": "#131C2B",
        "thunar_side": "#101724",
        "thunar_view": "#0B111B",
        "menu_bg": "#141E2E",
    },
    "red": {
        "name": "Dark Red",
        "accent": "#EF4444",
        "bright": "#F87171",
        "dark": "#DC2626",
        "soft": "#FCA5A5",
        "text": "#FEF2F2",
        "muted": "#C4A3A6",
        "accent_rgb": "239, 68, 68",
        "bright_rgb": "248, 113, 113",
        "dark_rgb": "220, 38, 38",
        "card_bg": "rgba(26, 14, 16, 0.97)",
        "footer_bg": "rgba(18, 10, 12, 0.97)",
        "sub_bg": "rgba(42, 22, 26, 0.92)",
        "tile_bg": "rgba(50, 27, 31, 0.92)",
        "pill_bg": "rgba(56, 30, 35, 0.88)",
        "bar_bg": (0.105, 0.055, 0.062, 0.96),
        "bar_border": (0.97, 0.44, 0.44, 0.26),
        "accent_f": (0.97, 0.44, 0.44),
        "logo_quads": [(0.97, 0.44, 0.44), (0.86, 0.15, 0.15), (0.94, 0.27, 0.27), (0.60, 0.11, 0.11)],
        "wallpaper": "win11-muheeb-red.png",
        "thunar_bg": "#180D0F",
        "thunar_bar": "#241316",
        "thunar_side": "#1E1013",
        "thunar_view": "#150B0D",
        "menu_bg": "#261418",
    },
    "black": {
        "name": "Pitch Black",
        "accent": "#D4D4D8",
        "bright": "#F4F4F5",
        "dark": "#3F3F46",
        "soft": "#E4E4E7",
        "text": "#FAFAFA",
        "muted": "#A1A1AA",
        "accent_rgb": "212, 212, 216",
        "bright_rgb": "244, 244, 245",
        "dark_rgb": "82, 82, 91",
        "card_bg": "rgba(11, 11, 14, 0.98)",
        "footer_bg": "rgba(7, 7, 9, 0.98)",
        "sub_bg": "rgba(22, 22, 26, 0.94)",
        "tile_bg": "rgba(30, 30, 35, 0.94)",
        "pill_bg": "rgba(36, 36, 42, 0.90)",
        "bar_bg": (0.032, 0.032, 0.040, 0.97),
        "bar_border": (0.85, 0.85, 0.88, 0.20),
        "accent_f": (0.92, 0.92, 0.95),
        "logo_quads": [(0.95, 0.95, 0.97), (0.45, 0.45, 0.50), (0.72, 0.72, 0.76), (0.24, 0.24, 0.28)],
        "wallpaper": "win11-muheeb-black.png",
        "thunar_bg": "#0A0A0C",
        "thunar_bar": "#121215",
        "thunar_side": "#0E0E11",
        "thunar_view": "#08080A",
        "menu_bg": "#141418",
    },
}


def get_theme_name():
    try:
        if os.path.isfile(SETTINGS_PATH):
            t = json.load(open(SETTINGS_PATH, "r", encoding="utf-8")).get("accent_theme", "green")
            if t in THEMES:
                return t
    except Exception:
        pass
    return "green"


def get_theme(name=None):
    return THEMES.get(name or get_theme_name(), THEMES["green"])


def theme_css(raw_bytes, name=None):
    """Recolor green-base GTK CSS bytes into the active Windows 11 theme palette."""
    tname = name or get_theme_name()
    if tname == "green" or tname not in THEMES:
        return raw_bytes
    t = THEMES[tname]
    s = raw_bytes.decode("utf-8") if isinstance(raw_bytes, bytes) else raw_bytes
    replacements = [
        ("rgba(15, 24, 20, 0.97)", t["card_bg"]),
        ("rgba(13, 23, 18, 0.97)", t["card_bg"]),
        ("rgba(10, 16, 13, 0.97)", t["footer_bg"]),
        ("rgba(24, 38, 31, 0.92)", t["sub_bg"]),
        ("rgba(24, 38, 31, 0.94)", t["sub_bg"]),
        ("rgba(24, 39, 32, 0.92)", t["sub_bg"]),
        ("rgba(29, 45, 37, 0.92)", t["tile_bg"]),
        ("rgba(32, 49, 41, 0.88)", t["pill_bg"]),
        ("rgba(25, 40, 33, 0.96)", t["tile_bg"]),
        ("rgba(20, 33, 27, 0.96)", t["sub_bg"]),
        ("rgba(28, 44, 36, 0.85)", t["sub_bg"]),
        ("rgba(16, 48, 35, 0.96)", t["tile_bg"]),
        ("rgba(20, 62, 44, 0.98)", t["pill_bg"]),
        ("rgba(34, 52, 43, 0.85)", t["pill_bg"]),
        ("rgba(41, 62, 52, 0.96)", t["pill_bg"]),
        ("52, 211, 153", t["bright_rgb"]),
        ("16, 185, 129", t["accent_rgb"]),
        ("5, 150, 105", t["dark_rgb"]),
        ("#34D399", t["bright"]),
        ("#10B981", t["accent"]),
        ("#059669", t["dark"]),
        ("#6EE7B7", t["soft"]),
        ("#ECFDF5", t["text"]),
        ("#D1FAE5", t["text"]),
        ("#9EB3A8", t["muted"]),
        ("#14221C", t["menu_bg"]),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return s.encode("utf-8") if isinstance(raw_bytes, bytes) else s


CACHE_ICON_DIR = os.path.expanduser("~/.cache/win11-muheeb/icons")

SVG_COLOR_MAPS = {
    "red": {
        "#4ADE80": "#FCA5A5", "#34D399": "#F87171", "#10B981": "#EF4444",
        "#059669": "#DC2626", "#047857": "#B91C1C", "#065F46": "#991B1B",
        "#064E3B": "#7F1D1D", "#6EE7B7": "#FCA5A5", "#A7F3D0": "#FECACA",
        "#D1FAE5": "#FEE2E2", "#ECFDF5": "#FEF2F2",
        "#182620": "#26181A", "#1E2924": "#2B1B1D", "#2A3B33": "#3D2529",
        "#33423B": "#472C31", "#4B6358": "#664047", "#5E7D6F": "#7D5259",
        "#647A70": "#825A61", "#688578": "#8A5E66", "#94A89F": "#B58E95",
        "#9CB8AC": "#C29BA2", "#D5E2DC": "#EBD5D9",
    },
    "blue": {
        "#4ADE80": "#93C5FD", "#34D399": "#60A5FA", "#10B981": "#3B82F6",
        "#059669": "#2563EB", "#047857": "#1D4ED8", "#065F46": "#1E40AF",
        "#064E3B": "#1E3A8A", "#6EE7B7": "#93C5FD", "#A7F3D0": "#BFDBFE",
        "#D1FAE5": "#DBEAFE", "#ECFDF5": "#EFF6FF",
        "#182620": "#171E2C", "#1E2924": "#1C2436", "#2A3B33": "#26334A",
        "#33423B": "#2F3E59", "#4B6358": "#445A7D", "#5E7D6F": "#57729E",
        "#647A70": "#617AA3", "#688578": "#6984B0", "#94A89F": "#95ABC9",
        "#9CB8AC": "#A0B8D6", "#D5E2DC": "#D7E3F2",
    },
    "black": {
        "#4ADE80": "#F4F4F5", "#34D399": "#E4E4E7", "#10B981": "#A1A1AA",
        "#059669": "#52525B", "#047857": "#3F3F46", "#065F46": "#27272A",
        "#064E3B": "#18181B", "#6EE7B7": "#E4E4E7", "#A7F3D0": "#D4D4D8",
        "#D1FAE5": "#F4F4F5", "#ECFDF5": "#FAFAFA",
        "#182620": "#18181B", "#1E2924": "#1F1F23", "#2A3B33": "#2C2C32",
        "#33423B": "#36363D", "#4B6358": "#4F4F57", "#5E7D6F": "#686872",
        "#647A70": "#71717A", "#688578": "#787882", "#94A89F": "#A1A1AA",
        "#9CB8AC": "#B4B4BC", "#D5E2DC": "#E4E4E7",
    },
}


def get_themed_icon_path(svg_path, name=None):
    """Return a theme-recolored cached copy of any bundled SVG icon for blue/red/black themes."""
    if not svg_path or not isinstance(svg_path, str) or not svg_path.lower().endswith(".svg") or not os.path.isfile(svg_path):
        return svg_path
    tname = name or get_theme_name()
    cmap = SVG_COLOR_MAPS.get(tname)
    if not cmap:
        return svg_path
    out_dir = os.path.join(CACHE_ICON_DIR, tname)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, os.path.basename(svg_path))
    try:
        src_mtime = os.path.getmtime(svg_path)
        if os.path.isfile(out_path) and os.path.getmtime(out_path) >= src_mtime:
            return out_path
        txt = open(svg_path, "r", encoding="utf-8").read()
        for old_hex, new_hex in cmap.items():
            txt = txt.replace(old_hex, new_hex).replace(old_hex.lower(), new_hex)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(txt)
        return out_path
    except Exception:
        return svg_path


def render_themed_icons(repo_root, name=None):
    """Pre-render all bundled SVG icons for active theme and update Desktop shortcut icons."""
    tname = name or get_theme_name()
    icons_dir = os.path.join(repo_root, "assets", "icons")
    if os.path.isdir(icons_dir):
        for fn in os.listdir(icons_dir):
            if fn.endswith(".svg"):
                get_themed_icon_path(os.path.join(icons_dir, fn), tname)
    # Update Desktop shortcut icons so App Store & About & Info also match active theme!
    desktop_dir = os.path.expanduser("~/Desktop")
    for dfn, svg_name in (("Install-Apps.desktop", "win11-store.svg"), ("About-Info.desktop", "win11-info.svg")):
        dpath = os.path.join(desktop_dir, dfn)
        if os.path.isfile(dpath):
            try:
                icon_path = get_themed_icon_path(os.path.join(icons_dir, svg_name), tname)
                lines = open(dpath, "r", encoding="utf-8").read().splitlines()
                new_lines = [f"Icon={icon_path}" if ln.startswith("Icon=") else ln for ln in lines]
                with open(dpath, "w", encoding="utf-8") as f:
                    f.write("\n".join(new_lines) + "\n")
            except Exception:
                pass


def render_user_gtk_css(repo_root, name=None):
    t = get_theme(name)
    tpl_path = os.path.join(repo_root, "config", "gtk-3.0", "win11-muheeb.css.tpl")
    if not os.path.isfile(tpl_path):
        return
    txt = open(tpl_path, "r", encoding="utf-8").read()
    mapping = {
        "__THUNAR_BG__": t["thunar_bg"],
        "__THUNAR_BAR__": t["thunar_bar"],
        "__THUNAR_SIDE__": t["thunar_side"],
        "__THUNAR_VIEW__": t["thunar_view"],
        "__MENU_BG__": t["menu_bg"],
        "__ACCENT__": t["accent"],
        "__ACCENT_BRIGHT__": t["bright"],
        "__ACCENT_DARK__": t["dark"],
        "__ACCENT_RGB__": t["accent_rgb"],
        "__ACCENT_BRIGHT_RGB__": t["bright_rgb"],
        "__ACCENT_DARK_RGB__": t["dark_rgb"],
        "__TEXT__": t["text"],
        "__MUTED__": t["muted"],
    }
    for k, v in mapping.items():
        txt = txt.replace(k, v)
    out = os.path.expanduser("~/.config/gtk-3.0/gtk.css")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(txt)


def apply_accent_theme(theme_name, repo_root, restart_shell=True):
    """Switch active accent theme live (green | blue | red | black) across shell, taskbar, wallpaper & GTK CSS."""
    if theme_name not in THEMES:
        theme_name = "green"
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = {}
    if os.path.isfile(SETTINGS_PATH):
        try:
            cfg = json.load(open(SETTINGS_PATH, "r", encoding="utf-8"))
        except Exception:
            cfg = {}
    cfg["accent_theme"] = theme_name
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

    render_user_gtk_css(repo_root, theme_name)
    render_themed_icons(repo_root, theme_name)

    t = THEMES[theme_name]
    wpath = os.path.join(repo_root, "wallpapers", t["wallpaper"])
    if os.path.isfile(wpath):
        try:
            props = subprocess.run(
                ["xfconf-query", "-c", "xfce4-desktop", "-l"],
                capture_output=True,
                text=True,
                timeout=3,
            ).stdout.splitlines()
            for p in props:
                if p.endswith("/last-image") or p.endswith("/image-path"):
                    subprocess.run(
                        ["xfconf-query", "-c", "xfce4-desktop", "-p", p, "-n", "-t", "string", "-s", wpath],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
            subprocess.run(["xfdesktop", "--reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        # Update xfce4-screensaver lock background too
        subprocess.run(
            ["xfconf-query", "-c", "xfce4-screensaver", "-p", "/lock/enabled", "-n", "-t", "bool", "-s", "true"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Update LightDM wallpaper if passwordless sudo is available
        if subprocess.run("sudo -n true", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            bg_dir = "/usr/share/backgrounds/win11-muheeb"
            subprocess.run(
                f"sudo mkdir -p '{bg_dir}' && sudo cp -f '{wpath}' '{bg_dir}/login-bg.png' && sudo chmod 644 '{bg_dir}/login-bg.png'",
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    if restart_shell:
        shell_py = os.path.join(repo_root, "shell", "win11_shell.py")
        taskbar_py = os.path.join(repo_root, "shell", "win11_taskbar.py")
        voice_py = os.path.join(repo_root, "shell", "win11_voice.py")
        restarter = (
            "import os, signal, subprocess, sys, time\n"
            "time.sleep(0.15)\n"
            "me = os.getpid()\n"
            "targets = ('win11_shell.py', 'win11_taskbar.py', 'win11_voice.py')\n"
            "for pid_s in os.listdir('/proc'):\n"
            "    if not pid_s.isdigit(): continue\n"
            "    pid = int(pid_s)\n"
            "    if pid == me: continue\n"
            "    try:\n"
            "        raw = open(f'/proc/{pid}/cmdline', 'rb').read().decode('utf-8', 'ignore')\n"
            "    except Exception:\n"
            "        continue\n"
            "    if 'python' in raw and any(t in raw for t in targets) and 'win11_theme' not in raw:\n"
            "        try: os.kill(pid, signal.SIGTERM)\n"
            "        except Exception: pass\n"
            "time.sleep(0.35)\n"
            "for args in ([sys.executable, sys.argv[1], '--daemon'], [sys.executable, sys.argv[2]], [sys.executable, sys.argv[3], '--daemon']):\n"
            "    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)\n"
        )
        subprocess.Popen(
            ["python3", "-c", restarter, shell_py, taskbar_py, voice_py],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
