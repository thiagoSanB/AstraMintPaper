#!/usr/bin/env bash
# Gera o pacote .deb a partir da raiz do projeto.
# Uso: ./packaging/build-deb.sh 1.3.0
set -euo pipefail
umask 022

VERSAO="${1:?Informe a versao, por exemplo: 1.3.0}"
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PKG="$TMP/pkg"
APP="$PKG/usr/lib/astramintpaper"

cd "$RAIZ"
sha256sum --quiet -c SHA256SUMS

install -d "$APP" "$PKG/DEBIAN" "$PKG/usr/bin" "$PKG/usr/share/applications" \
    "$PKG/usr/share/icons/hicolor/128x128/apps" "$PKG/usr/share/doc/astramintpaper"

# Copia somente o que o app usa, a partir dos arquivos do manifesto
awk '{print $2}' SHA256SUMS | while read -r arq; do
    install -Dm644 "$arq" "$APP/$arq"
done
for arq in SHA256SUMS config.example.json assets/astramintpaper.png assets/shaders/*.glsl; do
    install -Dm644 "$arq" "$APP/$arq"
done

install -m644 assets/astramintpaper.png "$PKG/usr/share/icons/hicolor/128x128/apps/"
install -m644 LICENSE "$PKG/usr/share/doc/astramintpaper/copyright"

cat > "$PKG/usr/bin/astramintpaper" << 'LAUNCH'
#!/bin/sh
exec /usr/bin/python3 /usr/lib/astramintpaper/main.py "$@"
LAUNCH
chmod 755 "$PKG/usr/bin/astramintpaper"

cat > "$PKG/usr/share/applications/astramintpaper.desktop" << 'DESKTOP'
[Desktop Entry]
Type=Application
Name=AstraMintPaper
Comment=Live wallpaper engine
Exec=astramintpaper
Icon=astramintpaper
Terminal=false
Categories=Utility;GTK;
StartupNotify=false
DESKTOP

cat > "$PKG/DEBIAN/control" << CONTROL
Package: astramintpaper
Version: $VERSAO
Section: utils
Priority: optional
Architecture: all
Maintainer: thiagoSanB <thiagoSanB@users.noreply.github.com>
Homepage: https://github.com/thiagoSanB/AstraMintPaper
Depends: python3, python3-gi, python3-gi-cairo, python3-cairo, python3-psutil,
 gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gir1.2-ayatanaappindicator3-0.1,
 gir1.2-gtklayershell-0.1, mpv, ffmpeg, wmctrl, x11-utils
Recommends: gir1.2-xapp-1.0
Description: Live wallpaper engine for Linux
 Video, image and HTML wallpapers with clock and visual effects.
CONTROL

dpkg-deb --root-owner-group --build "$PKG" "$RAIZ/astramintpaper_${VERSAO}_all.deb"
