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
        restarter = (
            "import os, signal, subprocess, sys, time\n"
            "time.sleep(0.15)\n"
            "me = os.getpid()\n"
            "targets = ('win11_shell.py', 'win11_taskbar.py')\n"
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
            "for args in ([sys.executable, sys.argv[1], '--daemon'], [sys.executable, sys.argv[2]]):\n"
            "    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)\n"
        )
        subprocess.Popen(
            ["python3", "-c", restarter, shell_py, taskbar_py],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
