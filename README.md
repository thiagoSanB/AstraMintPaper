# AstraMintPaper

Motor de papéis de parede animados (MP4, WebM, MKV, HTML) para Linux com suporte híbrido **X11 e Wayland**, gerenciamento individual para **múltiplos monitores** (incluindo 4K), **filtros de cor globais**, **verificação de integridade SHA-256** e interface multilíngue (**PT / ES / EN**).

> Fork aprimorado e expandido a partir do projeto original [MintpaperEngine](https://github.com/Neppity3303/MintpaperEngine).

## Principais Recursos
- **X11 & Wayland:** Compatível com Cinnamon, XFCE, MATE, KDE Plasma e compositores Wayland (`wlr-layer-shell` / `mpvpaper`).
- **Multi-Monitor Independente:** Configuração individual por tela com detecção automática de resolução e decodificação adaptativa (4K e Full HD/HD).
- **Preview antes de salvar:** Teste vídeos com **Confirmar** e grave definitivamente com **Salvar** (fechar a janela no `X` restaura o papel de parede e áudio anteriores).
- **Filtros de Cor Globais:** Aplique **Normal, Quente, Frio, Preto e Branco** ou **Inverter Cores** simultaneamente em todos os monitores.
- **Pausa Inteligente:** Pausa automaticamente apenas no monitor onde houver janela em tela cheia/maximizada e pausa todas as telas ao bloquear a sessão.
- **Segurança e Estabilidade:** Verificação de integridade `SHA256SUMS` na inicialização, bloqueio de instância única, Watchdog gráfico e controle de memória.

## Instalação Rápida

```bash
git clone https://https://github.com
cd AstraMintPaper
chmod +x setup.sh
./setup.sh
```

Após instalar, procure por **AstraMintPaper** no menu de aplicativos do seu sistema ou ative **Iniciar com o sistema** pelo ícone na bandeja.

## Verificação de Integridade
Para auditar manualmente os arquivos antes de executar:

```bash
sha256sum -c SHA256SUMS
```
