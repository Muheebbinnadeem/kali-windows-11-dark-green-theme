#!/usr/bin/env bash
# ==============================================================================
#  Windows 11 Pro Theme — All-in-One Universal Linux Installer
#  Supports: Kali Linux, Linux Mint, antiX, Debian, Ubuntu, MX Linux,
#            Arch Linux, Manjaro, EndeavourOS, Fedora & openSUSE
# ==============================================================================
set -euo pipefail

REPO_URL="https://github.com/Muheebbinnadeem/kali-windows-11-dark-green-theme.git"
TARGET_DIR="${WIN11_INSTALL_SRC:-$HOME/.local/share/win11-theme-repo}"

echo "=================================================================="
echo "  Windows 11 Pro Theme — Universal Linux Installer"
echo "  Kali | Linux Mint | antiX | Arch | Ubuntu | Debian | Fedora"
echo "=================================================================="

install_git() {
    if command -v git >/dev/null 2>&1; then
        return 0
    fi
    echo "[*] Installing git..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -qq && sudo apt-get install -y git curl
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -Sy --noconfirm git curl
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y git curl
    elif command -v zypper >/dev/null 2>&1; then
        sudo zypper --non-interactive install git curl
    else
        echo "[!] Please install 'git' manually and re-run."
        exit 1
    fi
}

install_git

if [ -d "$TARGET_DIR/.git" ]; then
    echo "[*] Updating existing repository in $TARGET_DIR..."
    git -C "$TARGET_DIR" pull --ff-only origin main || true
else
    echo "[*] Cloning repository to $TARGET_DIR..."
    rm -rf "$TARGET_DIR"
    git clone --depth=1 "$REPO_URL" "$TARGET_DIR"
fi

cd "$TARGET_DIR"
chmod +x install.sh uninstall.sh
exec ./install.sh "$@"
