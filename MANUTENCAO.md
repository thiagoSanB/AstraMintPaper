# Guia de Manutenção e Atualização — AstraMintPaper

Sempre que você editar qualquer arquivo do projeto (pelo VS Code ou pelo terminal), siga estas etapas para testar localmente e atualizar o GitHub sem disparar alertas de integridade.

---

## Opção Rápida (1 Comando)
Use o script automático `deploy.sh` passando uma descrição curta do que você mudou:

```bash
./deploy.sh "fix: descreva aqui o que você alterou"
```

---

## Opção Manual (Passo a Passo Explicado)

### Passo 1: Entrar na pasta e validar a sintaxe do Python
Verifica se não há erros de digitação nos arquivos Python antes de reiniciar o programa:
```bash
cd ~/AstraMintPaper
./venv/bin/python3 -m py_compile main.py engine/*.py plugins/*.py ui/*.py
```

### Passo 2: Atualizar a assinatura de integridade (`SHA256SUMS`)
**Obrigatório** sempre que editar `.py` ou `.sh`. Sem isso, o app exibirá o alerta de arquivo adulterado ao abrir e o GitHub Actions reprovará o commit:
```bash
./venv/bin/python3 engine/integrity.py
```

### Passo 3: Reiniciar o AstraMintPaper no seu computador
Encerra o processo atual, remove o bloqueio de instância única e inicia o app atualizado em segundo plano:
```bash
pkill -f "AstraMintPaper/main.py" 2>/dev/null || true
rm -f /tmp/astramintpaper_*.lock
./launch.sh
```

### Passo 4: Enviar as alterações para o GitHub (`main`)
Salva o histórico no repositório remoto:
```bash
git add .
git commit -m "feat: descrição da sua alteração"
git push
```

### Passo 5: Atualizar a Release oficial (`v1.0.0`) ou lançar uma nova (`v1.0.1`)
* **Para atualizar a Release `v1.0.0` atual** (ideal para pequenas correções):
  ```bash
  git tag -f -a v1.0.0 -m "AstraMintPaper v1.0.0"
  git push -f origin v1.0.0
  gh release upload v1.0.0 SHA256SUMS --clobber
  ```
* **Para lançar uma nova versão** (ex: `v1.0.1`, ideal quando adicionar recursos novos):
  ```bash
  git tag -a v1.0.1 -m "AstraMintPaper v1.0.1"
  git push origin v1.0.1
  gh release create v1.0.1 SHA256SUMS --title "AstraMintPaper v1.0.1" --notes "Descrição das novidades"
  ```
