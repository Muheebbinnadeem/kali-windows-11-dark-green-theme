#!/usr/bin/env bash
# ==============================================================================
#  Apply Windows 11 Appearance to LightDM Login Screen (Kali Linux)
# ==============================================================================
set -euo pipefail

REPO_DIR="${1:-$HOME/.local/share/win11-muheeb}"
BG_DIR="/usr/share/backgrounds/win11-muheeb"
GREETER_CONF="/etc/lightdm/lightdm-gtk-greeter.conf"
BAK_CONF="/etc/lightdm/lightdm-gtk-greeter.conf.win11-bak"

# Determine active wallpaper from user settings if present
WALL_FILE="win11-muheeb-dark.png"
if [ -n "${SUDO_USER:-}" ]; then
    USER_HOME=$(eval echo "~$SUDO_USER")
else
    USER_HOME="$HOME"
fi
SETTINGS_JSON="$USER_HOME/.config/win11-muheeb/settings.json"
if [ -f "$SETTINGS_JSON" ]; then
    THEME=$(python3 -c "import json; print(json.load(open('$SETTINGS_JSON')).get('accent_theme','green'))" 2>/dev/null || echo "green")
    case "$THEME" in
        blue)  WALL_FILE="win11-muheeb-blue.png" ;;
        red)   WALL_FILE="win11-muheeb-red.png" ;;
        black) WALL_FILE="win11-muheeb-black.png" ;;
        *)     WALL_FILE="win11-muheeb-dark.png" ;;
    esac
fi

mkdir -p "$BG_DIR" /usr/share/themes /usr/share/icons

# Copy wallpapers, GTK theme, icons & cursors system-wide so LightDM can read them
[ -f "$REPO_DIR/wallpapers/$WALL_FILE" ] && cp -f "$REPO_DIR/wallpapers/$WALL_FILE" "$BG_DIR/login-bg.png"
chmod 644 "$BG_DIR/login-bg.png" 2>/dev/null || true

if [ -d "$USER_HOME/.themes/Win11-Muheeb-Green-Dark" ]; then
    rm -rf /usr/share/themes/Win11-Muheeb-Green-Dark
    cp -a "$USER_HOME/.themes/Win11-Muheeb-Green-Dark" /usr/share/themes/
fi
if [ -d "$USER_HOME/.local/share/icons/Win11-green-dark" ]; then
    rm -rf /usr/share/icons/Win11-green-dark
    cp -a "$USER_HOME/.local/share/icons/Win11-green-dark" /usr/share/icons/
fi
if [ -d "$USER_HOME/.local/share/icons/Win11-Cursors-Dark" ]; then
    rm -rf /usr/share/icons/Win11-Cursors-Dark
    cp -a "$USER_HOME/.local/share/icons/Win11-Cursors-Dark" /usr/share/icons/
fi

# Backup original LightDM config once
if [ -f "$GREETER_CONF" ] && [ ! -f "$BAK_CONF" ]; then
    cp -a "$GREETER_CONF" "$BAK_CONF"
fi

cat > "$GREETER_CONF" <<EOF
[greeter]
background = $BG_DIR/login-bg.png
user-background = false
theme-name = Win11-Muheeb-Green-Dark
icon-theme-name = Win11-green-dark
cursor-theme-name = Win11-Cursors-Dark
cursor-theme-size = 32
font-name = Inter 11
xft-antialias = true
xft-dpi = 120
xft-hintstyle = slight
xft-rgba = rgb
indicators = ~spacer;~clock;~spacer;~session;~a11y;~power
clock-format = %I:%M %p  •  %A, %B %d
position = 50%,center 52%,center
default-user-image = #avatar-default-symbolic
round-user-image = true
hide-user-image = false
screensaver-timeout = 60
EOF

echo "[✓] Windows 11 Login Screen (LightDM) configured successfully!"
