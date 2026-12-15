# Changelog

## 1.2.0

- **Borda**: margem em volta, nas laterais ou em cima e embaixo, em % do maior lado. A cor
  automática (padrão) pega a cor da beirada da imagem para a borda se misturar ao fundo; também
  dá para escolher uma cor ou transparente.
- **Proporção sem cortar**: "Completar sem cortar" deixa a imagem inteira no meio e preenche até
  1:1, 9:16… com a cor da borda. Na API: `proporcao_modo=completar`.
- **Animações**: GIF e WEBP animados continuam animados ao salvar em GIF, WEBP ou PNG (APNG), com
  corte, ajustes, borda e marca d'água em cada quadro. Em formatos sem animação a interface avisa
  que só o 1º quadro é usado.
- **Mais ajustes**: auto-ajuste (autocontraste por canal), preto e branco, temperatura, nitidez e
  desfoque, todos com prévia ao vivo.
- **Marca d'água** de texto ou logo, em 9 posições ou em mosaico, com tamanho e opacidade.
- **Saída em GIF e TIFF** (TIFF com compressão LZW, sem perda).
- **Nome dos arquivos**: prefixo, sufixo ou numeração em lote.
- **Predefinições** (foto de perfil, story, WhatsApp, site, produto, ícone) e predefinições próprias.
- **Lembra as configurações** entre visitas (no `localStorage` do navegador), com **desfazer/refazer**.
- **Atalhos de teclado**: Ctrl+Enter, Ctrl+Z/Y, Ctrl+O, R, H, V, C, setas, Delete; `?` mostra a lista.
- **Remoção de fundo no executável com IA** (rembg + ONNX Runtime).

## 1.1.0

- **Executável para Windows** (PyInstaller): versão leve (~25 MB, arquivo único) e versão com IA,
  publicadas automaticamente na Release ao enviar uma tag `v*`.
- **Interface em português, inglês e espanhol**, com seletor no topo; mensagens de erro do servidor
  seguem o `Accept-Language`. README nos 3 idiomas.
- **Corte manual**: arraste a área na prévia, com trava de proporção, por imagem ou "usar em todas".
  O corte acompanha rotação e espelhamento. Na API: `corte=x,y,largura,altura` (frações).
- **GPU**: NVIDIA (CUDA, com fp16 quando o modelo suporta), Apple (MPS) e DirectML; remoção de fundo
  usa o provider de GPU do ONNX Runtime. `REVELA_DEVICE` força um dispositivo.
- **Fila no servidor** (`/tarefas`): posição, etapa, progresso por bloco do upscale e cancelamento
  no meio do processamento. `REVELA_WORKERS`, `REVELA_FILA_MAX`, `REVELA_RESULTADO_MIN`.
- Respostas com imagens vão com `Cache-Control: no-store`, e o service worker nunca guarda resultados.
- Se a porta estiver ocupada, usa a próxima; se o Revela já estiver aberto, só abre o navegador.

## 1.0.0

- Reestruturação em pacote (`python -m revela`), servidor waitress, testes e CI.
- Upscale Real-ESRGAN/FSRCNN, restauração de rostos, remoção de fundo, AVIF/HEIC/ICO/PDF,
  compressão até X KB, ajustes com prévia ao vivo, remoção de EXIF, PWA instalável.
