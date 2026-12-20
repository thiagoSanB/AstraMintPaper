# Guia Completo de Manutenção e Segurança — AstraMintPaper

Este guia explica como editar, testar, publicar atualizações no GitHub e gerenciar a proteção contra invasão/adulteração dos arquivos do **AstraMintPaper**.

---

## 1. Como funciona a Proteção Imutável (`chattr +i`)

Os arquivos principais do aplicativo estão protegidos em nível de kernel (`chattr +i`). Isso impede que qualquer script malicioso ou invasor sem senha `sudo` altere, apague ou injete código no seu programa.

* **Arquivos travados (somente leitura/execução):** `main.py`, `setup.sh`, `launch.sh`, `uninstall.sh`, `publish.sh`, `SHA256SUMS` e as pastas `engine/`, `plugins/`, `ui/` e `assets/`.
* **Arquivos livres (funcionamento normal do app):** `config.json`, `videos/` e `.first_run_done` continuam livres para você trocar papéis de parede, ajustar volume, brilho e filtros pelo editor a qualquer momento.
* **Para quem baixar no GitHub:** O atributo `chattr +i` é local do seu disco e não afeta quem clonar ou baixar o projeto pelo GitHub.

---

## 2. Como editar arquivos no futuro (VS Code ou Terminal)

Como os arquivos de código estão travados contra edição, siga estes 3 passos sempre que quiser modificar o código:

### Passo A — Destravar a pasta antes de editar
```bash
sudo chattr -R -i ~/AstraMintPaper
```
*(Depois desse comando, o VS Code ou o terminal conseguirão salvar alterações normalmente).*

### Passo B — Fazer suas alterações no código
Edite os arquivos desejados (`main.py`, `ui/editor.py`, `plugins/mp4.py`, etc.).

### Passo C — Validar, reiniciar, publicar no GitHub e trancar novamente
Rode o script automático `./publish.sh` passando uma descrição do que você mudou:
```bash
cd ~/AstraMintPaper
./publish.sh "descricao da sua mudanca"
```

Se a mudança for importante e você também quiser atualizar os arquivos da **Release oficial (`v1.0.0`)** no GitHub:
```bash
./publish.sh "descricao da sua mudanca" --release
```

---

## 3. O que o script `./publish.sh` faz automaticamente

1. **Destrava (`chattr -i`):** Libera os arquivos para atualização.
2. **Valida a sintaxe (`py_compile`):** Verifica se não há erros de digitação nos arquivos Python.
3. **Atualiza a assinatura (`engine/integrity.py`):** Gera o novo `SHA256SUMS` para o app não emitir aviso de adulteração ao abrir.
4. **Reinicia o programa (`pkill` + `./launch.sh`):** Fecha a versão antiga, remove o arquivo `.lock` e abre a nova em segundo plano.
5. **Envia para o GitHub (`git add` / `commit` / `push`):** Publica na branch `main` e aciona a auditoria automática do GitHub Actions (`bandit` + `shellcheck`).
6. **Reativa a blindagem (`chattr +i`):** Trava novamente todos os arquivos de código no kernel.

---

## 4. Comandos Manuais de Emergência (Referência)

* **Ver se há algum arquivo travado ou destravado:**
  ```bash
  lsattr ~/AstraMintPaper
  ```
* **Conferir manualmente a integridade dos arquivos:**
  ```bash
  sha256sum -c SHA256SUMS
  ```
* **Forçar reinicialização do app caso trave:**
  ```bash
  pkill -9 -f "AstraMintPaper/main.py"
  rm -f /tmp/astramintpaper_*.lock
  ./launch.sh
  ```
