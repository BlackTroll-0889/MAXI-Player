#!/usr/bin/env bash
set -e
mkdir -p release_pkgs
BIN="dist/MAXI-Player"

if [ ! -f "$BIN" ]; then
    echo "❌ Спочатку зберіть dist/MAXI-Player через PyInstaller!"
    exit 1
fi

echo "📦 1. Готуємо пакет для Ubuntu / Debian / Mint (.deb)..."
DEB_DIR="build/deb_pkg"
rm -rf "$DEB_DIR"
mkdir -p "$DEB_DIR/DEBIAN" "$DEB_DIR/usr/bin" "$DEB_DIR/usr/share/applications" "$DEB_DIR/usr/share/icons/hicolor/scalable/apps"
cp "$BIN" "$DEB_DIR/usr/bin/maxi-player"
chmod 755 "$DEB_DIR/usr/bin/maxi-player"

cat << 'EOF' > "$DEB_DIR/DEBIAN/control"
Package: maxi-player
Version: 1.0.0
Section: sound
Priority: optional
Architecture: amd64
Maintainer: Black Troll AI <bastionsecc@proton.me>
Description: MAXI Player — Black Troll AI Edition (Native Linux Audio Player)
EOF

cat << 'EOF' > "$DEB_DIR/usr/share/icons/hicolor/scalable/apps/maxi-player.svg"
<svg xmlns="http://w3.org" viewBox="0 0 128 128">
  <circle cx="64" cy="64" r="58" fill="#181b20" stroke="#ff8800" stroke-width="6"/>
  <polygon points="50,38 50,90 92,64" fill="#ff8800"/>
</svg>
EOF

cat << 'EOF' > "$DEB_DIR/usr/share/applications/maxi-player.desktop"
[Desktop Entry]
Type=Application
Name=MAXI Player
Comment=MAXI Player — Black Troll AI Edition
Exec=/usr/bin/maxi-player
Icon=maxi-player
Terminal=false
Categories=AudioVideo;Audio;Player;
EOF

if command -v dpkg-deb >/dev/null 2>&1; then
    dpkg-deb --build "$DEB_DIR" "release_pkgs/maxi-player_1.0.0_amd64.deb"
    echo "✅ Створено: release_pkgs/maxi-player_1.0.0_amd64.deb"
else
    echo "⚠️ dpkg-deb не встановлено локально (зібереться автоматично через GitHub Actions під Ubuntu)"
fi

echo "📦 2. Збираємо універсальний портативний архів (.tar.gz) для всіх дистрибутивів..."
TAR_DIR="build/MAXI-Player-Linux-x86_64"
rm -rf "$TAR_DIR"
mkdir -p "$TAR_DIR"
cp "$BIN" "$TAR_DIR/MAXI-Player"
[ -f install.sh ] && cp install.sh "$TAR_DIR/"
[ -f README.md ] && cp README.md "$TAR_DIR/"
tar -czf "release_pkgs/MAXI-Player-v1.0-Linux-x86_64.tar.gz" -C build "MAXI-Player-Linux-x86_64"
echo "✅ Створено: release_pkgs/MAXI-Player-v1.0-Linux-x86_64.tar.gz"
