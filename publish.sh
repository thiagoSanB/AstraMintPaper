#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

MSG="${1:-chore: update AstraMintPaper}"

echo "0/5 - Destravando arquivos protegidos (se aplicavel)..."
sudo chattr -R -i "$DIR/main.py" "$DIR/setup.sh" "$DIR/launch.sh" "$DIR/uninstall.sh" "$DIR/publish.sh" "$DIR/SHA256SUMS" "$DIR/engine" "$DIR/plugins" "$DIR/ui" "$DIR/assets" 2>/dev/null || true

echo "1/5 - Verificando sintaxe dos arquivos Python..."
"$DIR/venv/bin/python3" -m py_compile main.py engine/*.py plugins/*.py ui/*.py

echo "2/5 - Atualizando assinatura de integridade (SHA256SUMS)..."
"$DIR/venv/bin/python3" engine/integrity.py

echo "3/5 - Reiniciando o AstraMintPaper..."
pkill -f "AstraMintPaper/main.py" 2>/dev/null || true
rm -f /tmp/astramintpaper_*.lock
"$DIR/launch.sh"

echo "4/5 - Enviando alteracoes para o GitHub..."
git add .
if git diff --cached --quiet; then
    echo "Nenhuma alteracao nova para commitar."
else
    git commit -m "$MSG"
    git push origin main
fi

if [[ "$1" == "--release" || "$2" == "--release" ]]; then
    git tag -f -a v1.0.0 -m "AstraMintPaper v1.0.0 - Official Release"
    git push -f origin v1.0.0
    gh release upload v1.0.0 SHA256SUMS --clobber
    echo "Release v1.0.0 atualizada!"
fi

echo "5/5 - Reativando trava imutavel nos arquivos do aplicativo..."
sudo chattr -R +i "$DIR/main.py" "$DIR/setup.sh" "$DIR/launch.sh" "$DIR/uninstall.sh" "$DIR/publish.sh" "$DIR/SHA256SUMS" "$DIR/engine" "$DIR/plugins" "$DIR/ui" "$DIR/assets" 2>/dev/null || true
echo "Concluido e protegido!"
