# AstraMintPaper

Motor de papéis de parede animados (MP4, WebM, MKV, HTML) para Linux com suporte híbrido **X11 e Wayland**, gerenciamento individual para **múltiplos monitores** (incluindo 4K), **shaders de cor e brilho em GPU**, **verificação de integridade SHA-256** e interface multilíngue (**PT / ES / EN**).

## Principais Recursos
- **X11 & Wayland:** Compatível com Cinnamon, XFCE, MATE, KDE Plasma e compositores Wayland (`wlr-layer-shell` / `mpvpaper`).
- **Multi-Monitor Independente:** Configuração individual por tela com detecção automática de resolução e decodificação adaptativa (4K e Full HD/HD).
- **Preview antes de salvar:** Teste papéis de parede com **Confirmar** e grave definitivamente com **Salvar** (fechar a janela no `X` restaura o papel de parede e o áudio anteriores).
- **Shaders GLSL e Controle Global:** Aplique filtros (**Normal, Quente, Frio, Preto e Branco, Inverter Cores**), ajuste de **Brilho** e limite de **FPS (30/60)** simultaneamente em todos os monitores via GPU.
- **Pausa Inteligente:** Pausa automaticamente apenas no monitor onde houver janela em tela cheia/maximizada e pausa todas as telas ao bloquear a sessão.
- **Editor Visual Aprimorado (v1.1.0):** Busca em tempo real no seletor de vídeos, ordenação alfabética instantânea (`a⋯z` / `z⋯a`), miniaturas com efeito de película e ampliação sobreposta no hover, botão de recarregar no cabeçalho e cores adaptativas aos temas Claro, Escuro e Misto do sistema.
- **Controle Inteligente de Áudio:** Detecta automaticamente se o vídeo possui trilha sonora, bloqueando o controle de volume em vídeos mudos.
- **Segurança e Estabilidade:** Verificação de integridade `SHA256SUMS` na inicialização, bloqueio de instância única, Watchdog gráfico e controle de memória.

## Instalação Rápida

```bash
git clone https://github.com
cd AstraMintPaper
chmod +x setup.sh
./setup.sh
```

Após instalar, procure por **AstraMintPaper** no menu de aplicativos do seu sistema ou ative **Iniciar com o sistema** pelo ícone na bandeja.


> **Nota:** Para exibir as miniaturas dos vídeos no editor visual, recomenda-se ter o `ffmpeg` instalado no sistema (`sudo apt install ffmpeg`).

## Verificação de Integridade
Para auditar manualmente os arquivos antes de executar:

```bash
sha256sum -c SHA256SUMS
```

---
*Desenvolvido por [thiagoSanB](https://github.com) sob licença MIT.*
