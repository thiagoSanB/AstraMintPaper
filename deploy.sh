#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

MSG="${1:-chore: update AstraMintPaper}"

echo "[1/4] Validando sintaxe Python..."
./venv/bin/python3 -m py_compile main.py engine/*.py plugins/*.py ui/*.py

echo "[2/4] Atualizando manifesto SHA256SUMS..."
./venv/bin/python3 engine/integrity.py

echo "[3/4] Reiniciando AstraMintPaper localmente..."
pkill -f "AstraMintPaper/main.py" 2>/dev/null || true
rm -f /tmp/astramintpaper_*.lock
./launch.sh

echo "[4/4] Enviando para o GitHub e atualizando Release v1.0.0..."
git add .
if ! git diff --cached --quiet; then
    git commit -m "$MSG"
    git push
    git tag -f -a v1.0.0 -m "AstraMintPaper v1.0.0 - Official Release"
    git push -f origin v1.0.0
    gh release upload v1.0.0 SHA256SUMS --clobber
    echo "Concluido! Codigo, SHA256SUMS e Release v1.0.0 atualizados."
else
    echo "Nenhuma alteracao pendente para enviar ao GitHub."
fi
