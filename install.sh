#!/usr/bin/env bash
set -euo pipefail

if [ -f /etc/os-release ]; then
    . /etc/os-release
    DISTRO_ID="${ID:-unknown}"
    DISTRO_LIKE="${ID_LIKE:-}"
else
    DISTRO_ID="unknown"
    DISTRO_LIKE=""
fi

if [[ "$DISTRO_ID" == "arch" || "$DISTRO_LIKE" == *"arch"* ]]; then
    sudo pacman -S --needed --noconfirm python python-pyqt6 mpv ffmpeg
elif [[ "$DISTRO_ID" == "debian" || "$DISTRO_ID" == "ubuntu" || "$DISTRO_LIKE" == *"debian"* || "$DISTRO_LIKE" == *"ubuntu"* ]]; then
    sudo apt-get update && sudo apt-get install -y python3 python3-pyqt6 libmpv2 mpv ffmpeg
elif [[ "$DISTRO_ID" == "fedora" || "$DISTRO_ID" == "rhel" || "$DISTRO_ID" == "rocky" || "$DISTRO_ID" == "almalinux" || "$DISTRO_LIKE" == *"fedora"* || "$DISTRO_LIKE" == *"rhel"* ]]; then
    if ! rpm -q rpmfusion-free-release >/dev/null 2>&1; then
        sudo dnf install -y "https://rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm" "https://rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm"
    fi
    sudo dnf install -y python3 python3-pyqt6 mpv-libs mpv ffmpeg
elif [[ "$DISTRO_ID" == *"suse"* || "$DISTRO_LIKE" == *"suse"* ]]; then
    sudo zypper install -y python3 python3-qt6 mpv ffmpeg
else
    echo "Невідомий дистрибутив ($DISTRO_ID). Встановіть вручну: python3, PyQt6, mpv, ffmpeg."
fi

INSTALL_DIR="$HOME/.local/share/maxi-player"
BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"

mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$APP_DIR" "$ICON_DIR"
cp -r core themes ui main.py radio_ukraine.m3u8 radio_world.m3u8 "$INSTALL_DIR/"

cat << 'RUN' > "$BIN_DIR/maxi-player"
#!/usr/bin/env bash
cd "$HOME/.local/share/maxi-player" || exit 1
exec python3 main.py "$@"
RUN
chmod +x "$BIN_DIR/maxi-player"

[ -f flatpak/io.github.BlackTroll_0889.MAXIPlayer.svg ] && cp flatpak/io.github.BlackTroll_0889.MAXIPlayer.svg "$ICON_DIR/maxi-player.svg"

cat << DESK > "$APP_DIR/maxi-player.desktop"
[Desktop Entry]
Type=Application
Name=MAXI Player
Exec=$BIN_DIR/maxi-player
Icon=maxi-player
Terminal=false
Categories=AudioVideo;Audio;Player;
DESK

echo "Готово! Запускайте командою: maxi-player"
