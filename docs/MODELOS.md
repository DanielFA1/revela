# Modelos de IA e licenças de terceiros

O Revela **não inclui** os pesos dos modelos no repositório. Eles são baixados do
repositório oficial de cada projeto no primeiro uso, conferidos por **SHA-256**
(`revela/ia/modelos.py`) e guardados em `models/` (ou em `REVELA_MODELS_DIR`).

| Recurso | Modelo | Origem | Licença do projeto de origem | Tamanho |
|---|---|---|---|---|
| Upscale (melhor) | `realesr-general-x4v3` | [xinntao/Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | BSD-3-Clause | ~5 MB |
| Upscale (rápido) | FSRCNN x2/x3/x4 | [Saafke/FSRCNN_Tensorflow](https://github.com/Saafke/FSRCNN_Tensorflow) | Apache-2.0 | ~40 KB cada |
| Restaurar rostos | GFPGAN v1.4 | [TencentARC/GFPGAN](https://github.com/TencentARC/GFPGAN) | Apache-2.0, com exceções para componentes de terceiros listadas no LICENSE deles | ~350 MB |
| Detectar rostos | YuNet (2023mar) | [opencv/opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT (modelo) / Apache-2.0 (repositório) | ~230 KB |
| Remover fundo | ISNet (`isnet-general-use`) | [xuebinqin/DIS](https://github.com/xuebinqin/DIS), via [rembg](https://github.com/danielgatis/rembg) | Apache-2.0 (DIS) / MIT (rembg) | ~180 MB |

Bibliotecas usadas para rodar os modelos: [spandrel](https://github.com/chaiNNer-org/spandrel) (MIT),
[PyTorch](https://pytorch.org) (BSD-3-Clause), [OpenCV](https://opencv.org) (Apache-2.0),
[ONNX Runtime](https://onnxruntime.ai) (MIT).

> **Uso comercial:** o código do Revela é MIT, mas os *pesos* dos modelos seguem a licença de quem os
> publicou — e alguns foram treinados com conjuntos de dados que têm termos próprios. Se você for usar
> o Revela comercialmente, confira os termos de cada projeto acima.

## Fontes

Bricolage Grotesque e JetBrains Mono são distribuídas em `revela/static/fonts/` sob a
SIL Open Font License 1.1 (textos completos ao lado dos arquivos).

## Adicionando um modelo novo

1. Adicione uma entrada em `MODELOS` em `revela/ia/modelos.py` com URL oficial e SHA-256
   (`sha256sum arquivo` ou `certutil -hashfile arquivo SHA256` no Windows).
2. Adicione a linha na tabela acima com a licença.
3. Se for opcional, exponha a disponibilidade em `revela/ia/__init__.py:status()`.
