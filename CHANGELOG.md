# Changelog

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
