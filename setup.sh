#!/usr/bin/env bash
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

echo "================================================"
echo "  Instalando AstraMintPaper em: $APP_DIR"
echo "================================================"

# 1. Instala dependencias conforme o gerenciador de pacotes do sistema
if command -v apt >/dev/null 2>&1; then
    echo "Sistema baseado em Debian/Ubuntu/Mint detectado..."
    sudo apt update
    sudo apt install -y python3-venv python3-gi gir1.2-gtk-3.0 \
        gir1.2-ayatanaappindicator3-0.1 gir1.2-gtklayershell-0.1 \
        mpv wmctrl x11-utils ffmpeg python3-gi-cairo python3-psutil \
        gir1.2-webkit2-4.1
elif command -v dnf >/dev/null 2>&1; then
    echo "Sistema baseado em Fedora/RHEL detectado..."
    sudo dnf install -y python3 python3-gobject gtk3 \
        libayatana-appindicator-gtk3 gtk-layer-shell \
        mpv wmctrl xprop
elif command -v pacman >/dev/null 2>&1; then
    echo "Sistema baseado em Arch/Manjaro detectado..."
    sudo pacman -S --needed --noconfirm python python-gobject gtk3 \
        libayatana-appindicator gtk-layer-shell \
        mpv wmctrl xorg-xprop
else
    echo "Aviso: Gerenciador de pacotes nao reconhecido. Certifique-se de ter Python 3, GTK3, PyGObject, AppIndicator3 e MPV instalados."
fi

# 2. Cria ambiente virtual portavel
rm -rf venv
python3 -m venv --system-site-packages venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install psutil

# 3. Cria atalho no Menu de Aplicativos (padrao XDG)
mkdir -p "$HOME/.local/share/applications"
cat << DESKTOP > "$HOME/.local/share/applications/astramintpaper.desktop"
[Desktop Entry]
Name=AstraMintPaper
Comment=Live Wallpaper Engine (X11 & Wayland)
Exec="$APP_DIR/venv/bin/python3" "$APP_DIR/main.py"
Icon=$APP_DIR/assets/astramintpaper.png
Terminal=false
Type=Application
Categories=Utility;GTK;
StartupNotify=false
DESKTOP
chmod +x "$HOME/.local/share/applications/astramintpaper.desktop"

# 4. Cria script launch.sh portavel
cat << LAUNCH > "$APP_DIR/launch.sh"
#!/usr/bin/env bash
DIR="\$(cd "\$(dirname "\${BASH_SOURCE[0]}")" && pwd)"
nohup "\$DIR/venv/bin/python3" "\$DIR/main.py" >/dev/null 2>&1 &
LAUNCH
chmod +x "$APP_DIR/launch.sh"

# 5. Pergunta se o usuario deseja iniciar junto com o sistema
echo ""
read -r -p "Deseja que o AstraMintPaper inicie automaticamente ao ligar o computador? [S/n]: " RESP
RESP=${RESP:-S}

AUTOSTART_DIR="$HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/astramintpaper.desktop"

if [[ "$RESP" =~ ^[SsYy]$ ]]; then
    mkdir -p "$AUTOSTART_DIR"
    cat << AUTO > "$AUTOSTART_FILE"
[Desktop Entry]
Type=Application
Name=AstraMintPaper
Comment=Live Wallpaper Engine (X11 & Wayland)
Exec="$APP_DIR/venv/bin/python3" "$APP_DIR/main.py"
Icon=$APP_DIR/assets/astramintpaper.png
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=3
Terminal=false
StartupNotify=false
AUTO
    chmod +x "$AUTOSTART_FILE"
    echo "-> Inicializacao automatica ATIVADA!"
else
    rm -f "$AUTOSTART_FILE"
    echo "-> Inicializacao automatica nao ativada (voce pode ativar depois pelo icone perto do relogio)."
fi

echo "================================================"
echo "  INSTALACAO CONCLUIDA!"
echo "================================================"
