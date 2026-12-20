#!/usr/bin/env bash
set -e

pkill -f "AstraMintPaper/main.py" 2>/dev/null || true
rm -f "$HOME/.local/share/applications/astramintpaper.desktop"
rm -f "$HOME/.config/autostart/astramintpaper.desktop"
rm -f /tmp/astramintpaper_*.lock

if command -v gsettings >/dev/null 2>&1; then
    gsettings set org.cinnamon.desktop.background draw-background true 2>/dev/null || true
fi

echo "Atalhos e inicializacao automatica do AstraMintPaper removidos com sucesso!"
