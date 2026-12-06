#!/usr/bin/env python3
"""
Configure Kali Linux XFCE 4.20 to exact original 96-DPI Windows 11 Dark Green specifications:
  - Always boots into Windows 11 Dark Green ('Made by Muheeb') via ~/.config/autostart & GTK settings.ini
  - Hides duplicate Linux nm-applet & blueman tray icons (managed directly inside Win+A Quick Settings)
  - Renders crisp monochrome 16px Fluent tray icons & customizable Search Box via Cairo genmon pills
  - Maps ALL Windows 11 keyboard shortcuts (Win, Win+S, Win+A, Win+N, Win+W, Win+E, Win+I, Win+R,
    Win+X, Win+Shift+S, Print, Win+Print, Win+L, Win+D, Win+Tab, Win+V, Win+Arrows Aero Snap,
    Ctrl+Shift+Esc Task Manager, Alt+F4, Ctrl+Win+Left/Right/D/F4 Virtual Desktops)
"""
import os
import shutil
import subprocess


def sh(cmd):
    subprocess.run(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def xfset(channel, prop, vtype, val):
    subprocess.run(
        ["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", vtype, "-s", str(val)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def xfreset(channel, prop):
    subprocess.run(
        ["xfconf-query", "-c", channel, "-p", prop, "-r", "-R"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def create_launcher(plugin_id, name, comment, exec_cmd, icon_path):
    ldir = os.path.expanduser(f"~/.config/xfce4/panel/launcher-{plugin_id}")
    os.makedirs(ldir, exist_ok=True)
    dfile = f"win11-{plugin_id}.desktop"
    with open(os.path.join(ldir, dfile), "w", encoding="utf-8") as f:
        f.write(
            f"[Desktop Entry]\n"
            f"Version=1.0\n"
            f"Type=Application\n"
            f"Name={name}\n"
            f"Comment={comment}\n"
            f"Exec={exec_cmd}\n"
            f"Icon={icon_path}\n"
            f"Terminal=false\n"
            f"StartupNotify=false\n"
        )
    xfreset("xfce4-panel", f"/plugins/plugin-{plugin_id}")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}", "string", "launcher")
    subprocess.run(
        [
            "xfconf-query", "-c", "xfce4-panel", "-p", f"/plugins/plugin-{plugin_id}/items",
            "-n", "-a", "-t", "string", "-s", dfile,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def create_genmon(plugin_id, cmd, period_ms=3000):
    xfreset("xfce4-panel", f"/plugins/plugin-{plugin_id}")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}", "string", "genmon")
    rc_dir = os.path.expanduser("~/.config/xfce4/panel")
    os.makedirs(rc_dir, exist_ok=True)
    with open(os.path.join(rc_dir, f"genmon-{plugin_id}.rc"), "w", encoding="utf-8") as f:
        f.write(f"Command={cmd}\nUseLabel=0\nText=\nUpdatePeriod={period_ms}\nFont=Inter 9\n")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/command", "string", cmd)
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/use-label", "bool", "false")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/update-period", "int", str(period_ms))
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/enable-single-row", "bool", "true")


def create_separator(plugin_id, expand=True):
    xfreset("xfce4-panel", f"/plugins/plugin-{plugin_id}")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}", "string", "separator")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/expand", "bool", "true" if expand else "false")
    xfset("xfce4-panel", f"/plugins/plugin-{plugin_id}/style", "int", "0")


def configure_permanent_persistence(install_dir):
    """Ensure theme, icons, cursors, and hidden duplicate applets persist across EVERY reboot."""
    # 1. GTK3 & GTK4 settings.ini + ~/.icons/default/index.theme
    for gdir in ("~/.config/gtk-3.0", "~/.config/gtk-4.0"):
        p = os.path.expanduser(gdir)
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, "settings.ini"), "w", encoding="utf-8") as f:
            f.write(
                "[Settings]\n"
                "gtk-theme-name=Win11-Muheeb-Green-Dark\n"
                "gtk-icon-theme-name=Win11-green-dark\n"
                "gtk-cursor-theme-name=Win11-Cursors-Dark\n"
                "gtk-cursor-theme-size=32\n"
                "gtk-font-name=Inter 11.5\n"
                "gtk-application-prefer-dark-theme=1\n"
                "gtk-decoration-layout=icon:minimize,maximize,close\n"
            )

    def_cur = os.path.expanduser("~/.icons/default")
    os.makedirs(def_cur, exist_ok=True)
    with open(os.path.join(def_cur, "index.theme"), "w", encoding="utf-8") as f:
        f.write("[Icon Theme]\nName=Default\nInherits=Win11-Cursors-Dark\n")

    # 2. Autostart overrides: disable separate nm-applet & blueman tray icons, enable Win11 Enforcer
    auto_dir = os.path.expanduser("~/.config/autostart")
    os.makedirs(auto_dir, exist_ok=True)
    for hidden_app in ("nm-applet.desktop", "blueman.desktop"):
        with open(os.path.join(auto_dir, hidden_app), "w", encoding="utf-8") as f:
            f.write(f"[Desktop Entry]\nType=Application\nName={hidden_app}\nHidden=true\n")

    enforcer = os.path.join(install_dir, "bin", "win11_session_enforcer.sh")
    with open(os.path.join(auto_dir, "win11-muheeb-session.desktop"), "w", encoding="utf-8") as f:
        f.write(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Windows 11 Dark Green Session (Made by Muheeb)\n"
            "Comment=Always apply exact Windows 11 theme, sizing, and shortcuts on login\n"
            f"Exec=bash '{enforcer}'\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )

    # Stop active separate nm-applet / blueman-applet icons safely (bracket trick prevents self-kill)
    sh("pkill -x nm-applet")
    sh("pkill -x blueman-applet")
    sh("pkill -x blueman-tray")


def configure_all_win11_shortcuts(shell_py):
    """Configure full authentic Windows 11 shortcut suite in XFCE + XFWM4."""
    # Remove raw Super_L binding so Super+<Key> chords never conflict;
    # use xcape -> <Primary>Escape for solo Windows key tap!
    xfreset("xfce4-keyboard-shortcuts", "/commands/custom/Super_L")
    voice_py = os.path.join(os.path.dirname(shell_py), "win11_voice.py")

    shortcuts = {
        "<Primary>Escape": f"python3 '{shell_py}' start",         # Solo Win key (via xcape) & Ctrl+Esc
        "<Super>s": f"python3 '{shell_py}' search",               # Win + S -> Customizable Search
        "<Super>q": f"python3 '{shell_py}' search",               # Win + Q -> Search
        "<Super>a": f"python3 '{shell_py}' control",              # Win + A -> Wi-Fi/BT Quick Settings
        "<Super>n": f"python3 '{shell_py}' notifications",        # Win + N -> Notifications & Calendar
        "<Super>w": f"python3 '{shell_py}' widgets",              # Win + W -> Widgets Board
        "<Super>c": f"python3 '{voice_py}' toggle",               # Win + C -> Bilingual Voice Assistant ("Hey Laptop")
        "<Super>e": "thunar",                                     # Win + E -> File Explorer
        "<Super>i": f"python3 '{shell_py}' settings",             # Win + I -> Win11 Settings
        "<Super>r": f"python3 '{shell_py}' run",                  # Win + R -> Win11 Run Dialog
        "<Super>x": f"python3 '{shell_py}' winx",                 # Win + X -> Power User Menu
        "<Super><Shift>s": f"python3 '{shell_py}' snip",          # Win + Shift + S -> Snipping Tool
        "Print": f"python3 '{shell_py}' snip",                    # PrtScn -> Win11 Snipping Tool Bar
        "<Super>Print": f"python3 '{shell_py}' snip-full",        # Win + PrtScn -> Instant Fullscreen Screenshot
        "<Super>l": "xflock4",                                    # Win + L -> Lock Screen
        "<Super>v": f"python3 '{shell_py}' clipboard",            # Win + V -> Native Windows 11 Clipboard History
        "<Super>period": f"python3 '{shell_py}' emoji",           # Win + . -> Emoji & Symbols Picker
        "<Super>Tab": f"python3 '{shell_py}' taskview",             # Win + Tab -> Native Windows 11 Task View
        "<Primary><Shift>Escape": f"python3 '{shell_py}' taskmgr", # Ctrl + Shift + Esc -> Win11 Task Manager
        "<Super>pause": f"python3 '{shell_py}' winver",           # Win + Pause -> About Windows
    }
    for key_combo, cmd in shortcuts.items():
        xfset("xfce4-keyboard-shortcuts", f"/commands/custom/{key_combo}", "string", cmd)

    # XFWM4 Window Management & Windows 11 Aero Snap Shortcuts
    wm_shortcuts = {
        "<Super>d": "show_desktop_key",              # Win + D -> Show Desktop
        "<Super>Up": "maximize_window_key",          # Win + Up -> Maximize
        "<Super>Down": "hide_window_key",            # Win + Down -> Minimize
        "<Super>Left": "tile_left_key",              # Win + Left -> Snap Left Half
        "<Super>Right": "tile_right_key",            # Win + Right -> Snap Right Half
        "<Alt>F4": "close_window_key",               # Alt + F4 -> Close Window
        "<Alt>Tab": "cycle_windows_key",             # Alt + Tab -> Switch Windows
        "<Primary><Super>Right": "right_workspace_key",  # Ctrl + Win + Right -> Next Desktop
        "<Primary><Super>Left": "left_workspace_key",    # Ctrl + Win + Left -> Prev Desktop
        "<Primary><Super>d": "add_workspace_key",        # Ctrl + Win + D -> New Desktop
        "<Primary><Super>F4": "del_workspace_key",       # Ctrl + Win + F4 -> Close Desktop
    }
    for key_combo, action in wm_shortcuts.items():
        xfset("xfce4-keyboard-shortcuts", f"/xfwm4/custom/{key_combo}", "string", action)

    # Start xcape for solo Windows key tap -> <Primary>Escape
    if shutil.which("xcape"):
        sh("pkill -x xcape")
        subprocess.Popen(
            "xcape -e 'Super_L=Control_L|Escape;Super_R=Control_L|Escape'",
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def main():
    install_dir = os.path.expanduser("~/.local/share/win11-muheeb")
    shell_py = os.path.join(install_dir, "shell", "win11_shell.py")
    pill_py = os.path.join(install_dir, "bin", "win11_panel_pill.py")
    icons_dir = os.path.join(install_dir, "assets", "icons")
    wall_dark = os.path.join(install_dir, "wallpapers", "win11-muheeb-dark.png")

    configure_permanent_persistence(install_dir)

    # 1. Windows 11 Recommended 125% Laptop Scale: 120 DPI, Inter 10.5pt, 28px Cursor
    xfset("xsettings", "/Net/ThemeName", "string", "Win11-Muheeb-Green-Dark")
    xfset("xsettings", "/Net/IconThemeName", "string", "Win11-green-dark")
    xfset("xsettings", "/Gtk/CursorThemeName", "string", "Win11-Cursors-Dark")
    xfset("xsettings", "/Gtk/CursorThemeSize", "int", "32")
    xfset("xsettings", "/Gtk/FontName", "string", "Inter 11.5")
    xfset("xsettings", "/Gtk/DecorationLayout", "string", "icon:minimize,maximize,close")
    xfset("xsettings", "/Xft/DPI", "int", "126")

    sh("gsettings set org.gnome.desktop.interface gtk-theme 'Win11-Muheeb-Green-Dark'")
    sh("gsettings set org.gnome.desktop.interface icon-theme 'Win11-green-dark'")
    sh("gsettings set org.gnome.desktop.interface cursor-theme 'Win11-Cursors-Dark'")
    sh("gsettings set org.gnome.desktop.interface cursor-size 32")
    sh("gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'")
    sh("gsettings set org.gnome.desktop.interface font-name 'Inter 11.5'")
    sh("gsettings set org.gnome.desktop.interface text-scaling-factor 1.25")

    xfset("xfwm4", "/general/theme", "string", "Win11-Muheeb-Green-Dark")
    xfset("xfwm4", "/general/button_layout", "string", "O|HMC")
    xfset("xfwm4", "/general/title_alignment", "string", "left")
    xfset("xfwm4", "/general/title_font", "string", "Inter Semi-Bold 11")
    xfset("xfwm4", "/general/use_compositing", "bool", "true")
    xfset("xfwm4", "/general/show_popup_shadow", "bool", "false")
    xfset("xfwm4", "/general/show_dock_shadow", "bool", "false")
    xfset("xfwm4", "/general/tile_on_move", "bool", "true")

    # Render active theme GTK CSS (transparent desktop rubberband + Explorer + Menus)
    try:
        import sys
        sys.path.insert(0, os.path.join(install_dir, "shell"))
        from win11_theme import get_theme, render_themed_icons, render_user_gtk_css
        render_user_gtk_css(install_dir)
        render_themed_icons(install_dir)
        active_wall = os.path.join(install_dir, "wallpapers", get_theme()["wallpaper"])
        if os.path.isfile(active_wall):
            wall_dark = active_wall
    except Exception:
        pass

    # Configure XFCE Screensaver / Lock Screen to match Windows 11 wallpaper
    xfset("xfce4-screensaver", "/lock/enabled", "bool", "true")
    xfset("xfce4-screensaver", "/saver/enabled", "bool", "true")
    xfset("xfce4-screensaver", "/saver/mode", "int", "0")

    # 2. Wallpaper & 125%+ Windows 11 Desktop Icon Size (64px icons, 11pt label)
    for p in subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-l"], capture_output=True, text=True).stdout.splitlines():
        if p.endswith("/last-image") or p.endswith("/image-path"):
            xfset("xfce4-desktop", p, "string", wall_dark)
        elif p.endswith("/image-style"):
            xfset("xfce4-desktop", p, "int", "5")

    xfset("xfce4-desktop", "/backdrop/screen0/monitoreDP-1/workspace0/last-image", "string", wall_dark)
    xfset("xfce4-desktop", "/backdrop/screen0/monitoreDP-1/workspace0/image-style", "int", "5")
    xfset("xfce4-desktop", "/desktop-icons/icon-size", "int", "64")
    xfset("xfce4-desktop", "/desktop-icons/font-size", "double", "11.0")
    xfset("xfce4-desktop", "/desktop-icons/use-custom-font-size", "bool", "true")

    # 3. Thunar File Explorer (125%+ Spacious Folders & Sidebar)
    xfset("thunar", "/last-location-bar", "string", "ThunarLocationEntry")
    xfset("thunar", "/last-side-pane", "string", "THUNAR_SIDEPANE_TYPE_SHORTCUTS")
    xfset("thunar", "/last-separator-position", "int", "265")
    xfset("thunar", "/last-icon-view-zoom-level", "string", "THUNAR_ZOOM_LEVEL_150_PERCENT")
    xfset("thunar", "/last-statusbar-visible", "bool", "true")
    xfset("thunar", "/last-menubar-visible", "bool", "false")
    xfset("thunar", "/misc-symbolic-icons-in-toolbar", "bool", "true")
    xfset(
        "thunar", "/last-toolbar-items", "string",
        "back:1,forward:1,open-parent:1,reload:1,open-home:1,new-tab:1,location-bar:1,search:1,view-as-icons:1,view-as-detailed-list:1,toggle-split-view:1,menu:1",
    )

    bm_file = os.path.expanduser("~/.config/gtk-3.0/bookmarks")
    if os.path.isfile(bm_file):
        clean_bm = [
            ln.strip() for ln in open(bm_file, encoding="utf-8").read().splitlines()
            if ln.strip() and "Made-by-Muheeb" not in ln
        ]
        with open(bm_file, "w", encoding="utf-8") as f:
            f.write("\n".join(clean_bm) + ("\n" if clean_bm else ""))

    # 4. Notifications & Complete Windows 11 Shortcut Suite + Built-in Desktop App Installer
    xfset("xfce4-notifyd", "/notify-location", "uint", "3")
    configure_all_win11_shortcuts(shell_py)

    desktop_dir = os.path.expanduser("~/Desktop")
    os.makedirs(desktop_dir, exist_ok=True)
    old_badge = os.path.join(desktop_dir, "Win11-Made-by-Muheeb.desktop")
    if os.path.exists(old_badge):
        try:
            os.remove(old_badge)
        except OSError:
            pass

    installer_desktop = os.path.join(desktop_dir, "Install-Apps.desktop")
    store_icon = os.path.join(icons_dir, "win11-store.svg")
    with open(installer_desktop, "w", encoding="utf-8") as f:
        f.write(
            "[Desktop Entry]\n"
            "Version=1.0\n"
            "Type=Application\n"
            "Name=App Store (Install Apps)\n"
            "Comment=Browse, search & install apps with sudo\n"
            f"Exec=python3 '{shell_py}' installapp\n"
            f"Icon={store_icon}\n"
            "Terminal=false\n"
            "StartupNotify=true\n"
            "Categories=System;PackageManager;\n"
        )
    os.chmod(installer_desktop, 0o755)
    sh(f"gio set '{installer_desktop}' metadata::trusted true")

    info_desktop = os.path.join(desktop_dir, "About-Info.desktop")
    info_icon = os.path.join(icons_dir, "win11-info.svg")
    with open(info_desktop, "w", encoding="utf-8") as f:
        f.write(
            "[Desktop Entry]\n"
            "Version=1.0\n"
            "Type=Application\n"
            "Name=About & Info\n"
            "Comment=Windows 11 Edition Info & Support Account Details\n"
            f"Exec=python3 '{shell_py}' winver\n"
            f"Icon={info_icon}\n"
            "Terminal=false\n"
            "StartupNotify=true\n"
            "Categories=System;\n"
        )
    os.chmod(info_desktop, 0o755)
    sh(f"gio set '{info_desktop}' metadata::trusted true")

    # Sync Desktop & Folder Right-Click Context Actions (Refresh, Personalize, App Store, Terminal)
    try:
        import xml.etree.ElementTree as ET
        uca_path = os.path.expanduser("~/.config/Thunar/uca.xml")
        if os.path.isfile(uca_path):
            root = ET.parse(uca_path).getroot()
        else:
            root = ET.Element("actions")
        for act in list(root.findall("action")):
            if act.findtext("unique-id", "").startswith("991100"):
                root.remove(act)
        uca_specs = [
            ("Open in Windows Terminal", "", "9911001", "sh -c 'cd %f && (qterminal || xfce4-terminal || x-terminal-emulator)'", os.path.join(icons_dir, "win11-terminal.svg"), "Open folder in Terminal"),
            ("Refresh Desktop & View", "", "9911002", "sh -c 'xfdesktop --reload; xdotool key F5 >/dev/null 2>&1 || true'", "view-refresh", "Refresh desktop icons and active window"),
            ("Personalize & Display", "", "9911003", f"python3 '{shell_py}' settings", os.path.join(icons_dir, "win11-settings.svg"), "Open Windows 11 Settings"),
            ("App Store (Install Apps)", "", "9911004", f"python3 '{shell_py}' installapp", store_icon, "Browse and install apps"),
            ("🟢 Dark Green Theme", "Theme Color", "9911005", "win11-muheeb theme green", "preferences-desktop-theme", "Switch to Windows 11 Dark Green theme"),
            ("🔵 Dark Blue Theme", "Theme Color", "9911006", "win11-muheeb theme blue", "preferences-desktop-theme", "Switch to Windows 11 Dark Blue theme"),
            ("🔴 Dark Red Theme", "Theme Color", "9911007", "win11-muheeb theme red", "preferences-desktop-theme", "Switch to Windows 11 Dark Red theme"),
            ("⚫ Pitch Black Theme", "Theme Color", "9911008", "win11-muheeb theme black", "preferences-desktop-theme", "Switch to Windows 11 Pitch Black theme"),
            ("🚪 Sign Out & Power", "", "9911009", f"python3 '{shell_py}' power", "system-log-out", "Windows 11 Sign-Out & Power screen"),
        ]
        for nm, sub, uid, cmd, ic, desc in uca_specs:
            el = ET.SubElement(root, "action")
            ET.SubElement(el, "icon").text = ic
            ET.SubElement(el, "name").text = nm
            ET.SubElement(el, "submenu").text = sub
            ET.SubElement(el, "unique-id").text = uid
            ET.SubElement(el, "command").text = cmd
            ET.SubElement(el, "description").text = desc
            ET.SubElement(el, "range").text = "*"
            ET.SubElement(el, "patterns").text = "*"
            ET.SubElement(el, "directories")
        os.makedirs(os.path.dirname(uca_path), exist_ok=True)
        ET.ElementTree(root).write(uca_path, encoding="UTF-8", xml_declaration=True)
    except Exception:
        pass

    # 5. Start Instant Shell Daemon + Native Windows 11 Dock Taskbar + Voice Assistant Daemon
    sh("pkill -x xfce4-panel")
    for pfile_name, pat in (
        ("win11_taskbar.pid", "[w]in11_taskbar.py"),
        ("win11_shell_daemon.pid", "[w]in11_shell.py --daemon"),
        ("win11_voice.pid", "[w]in11_voice.py"),
    ):
        pf = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/tmp/win11-{os.getuid()}"), pfile_name)
        if os.path.isfile(pf):
            try:
                os.kill(int(open(pf).read().strip()), 15)
            except Exception:
                pass
        sh(f"pkill -f '{pat}'")

    subprocess.Popen(
        ["python3", shell_py, "--daemon"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    taskbar_py = os.path.join(install_dir, "shell", "win11_taskbar.py")
    subprocess.Popen(
        ["python3", taskbar_py],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    voice_py = os.path.join(install_dir, "shell", "win11_voice.py")
    subprocess.Popen(
        ["python3", voice_py, "--daemon"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    sh("xfdesktop --reload")
    sh("thunar -q")
    print("Configured Permanent 125% Windows 11 Dark Green Desktop (Daemon + Taskbar + Voice + Installer).")


if __name__ == "__main__":
    main()
