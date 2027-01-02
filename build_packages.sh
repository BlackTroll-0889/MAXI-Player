#!/usr/bin/env bash
VER="${GITHUB_REF_NAME#v}"; [[ "$VER" =~ ^[0-9]+\.[0-9]+ ]] || VER="2.0.4"
set -euo pipefail
mkdir -p release_pkgs
BIN="dist/MAXI-Player"

if [ ! -f "$BIN" ]; then
    echo "❌ Спочатку зберіть dist/MAXI-Player через PyInstaller!"
    exit 1
fi

DEB_DIR="build/deb_pkg"
rm -rf "$DEB_DIR"
mkdir -p "$DEB_DIR/DEBIAN" "$DEB_DIR/usr/bin" "$DEB_DIR/usr/share/applications" "$DEB_DIR/usr/share/icons/hicolor/scalable/apps"
cp "$BIN" "$DEB_DIR/usr/bin/maxi-player"
chmod 755 "$DEB_DIR/usr/bin/maxi-player"

cat << 'CTRL' > "$DEB_DIR/DEBIAN/control"
Package: maxi-player
Version: $VER
Section: sound
Priority: optional
Architecture: amd64
Depends: libc6, libmpv2 | libmpv1, ffmpeg, libgl1, libegl1, libxkbcommon0, libdbus-1-3
Maintainer: Black Troll AI <bastionsecc@proton.me>
Description: MAXI Player — Black Troll AI Edition (Native Linux Audio Player)
 Native Linux Audio Player powered by libmpv and PyQt6.
CTRL

cp flatpak/io.github.BlackTroll_0889.MAXIPlayer.svg "$DEB_DIR/usr/share/icons/hicolor/scalable/apps/maxi-player.svg"

cat << 'DESK' > "$DEB_DIR/usr/share/applications/maxi-player.desktop"
[Desktop Entry]
Type=Application
Name=MAXI Player
Comment=MAXI Player — Black Troll AI Edition
Exec=/usr/bin/maxi-player
Icon=maxi-player
Terminal=false
Categories=AudioVideo;Audio;Player;
DESK

if command -v dpkg-deb >/dev/null 2>&1; then
    dpkg-deb --root-owner-group --build "$DEB_DIR" "release_pkgs/maxi-player_${VER}_amd64.deb"
    echo "✅ Створено: release_pkgs/maxi-player_${VER}_amd64.deb"
fi

TAR_DIR="build/MAXI-Player-Linux-x86_64"
rm -rf "$TAR_DIR"
mkdir -p "$TAR_DIR"
cp "$BIN" "$TAR_DIR/MAXI-Player"
cp -r core themes ui main.py radio_ukraine.m3u8 radio_world.m3u8 "$TAR_DIR/"
[ -f install.sh ] && cp install.sh "$TAR_DIR/"
[ -f README.md ] && cp README.md "$TAR_DIR/"
tar -czf "release_pkgs/MAXI-Player-v${VER}-Linux-x86_64.tar.gz" -C build "MAXI-Player-Linux-x86_64"
echo "✅ Створено: release_pkgs/MAXI-Player-v${VER}-Linux-x86_64.tar.gz"
