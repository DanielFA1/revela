<div align="center">

# Revela

**Convert, upscale and restore images — 100% on your computer.**
No ads, no website queues, no sign-up, nothing stored.

[Português](README.md) · **English** · [Español](README.es.md)

[![CI](https://github.com/DanielFA1/revela/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielFA1/revela/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/DanielFA1/revela)](https://github.com/DanielFA1/revela/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

![Revela interface](docs/preview.png)

</div>

Tired of converter websites stacking ads on ads, adding fake delays and file limits — for something
that takes less than a second? Revela runs locally and delivers instantly. It also upscales, restores
faces and removes backgrounds with AI, locally too — and on your GPU, if you have one.

## Features

**Conversion**
- PNG, JPG, WEBP, **AVIF**, GIF, TIFF, BMP, **ICO** and **PDF** (several images become a single PDF)
- Opens iPhone **HEIC**, TIFF, GIF and everything else Pillow reads
- **Animated GIF and WEBP** stay animated (as GIF, WEBP or PNG), with every edit applied to each frame
- **Compress to X KB**: finds the best quality that fits the size you want
- **File names**: prefix, suffix or batch numbering (`trip_01`, `trip_02`…)

**AI (optional, local)**
- **Upscale 2×/3×/4×** — Real-ESRGAN (best), FSRCNN (fast) or Lanczos (no AI)
- **Restore faces** — GFPGAN 1.4, great for old or blurry photos
- **Remove background** — ISNet, transparent or a solid color
- **GPU**: NVIDIA (CUDA), Apple (MPS) or AMD/Intel on Windows (DirectML), with automatic CPU fallback

**Editing**
- **Manual crop** by dragging the area on the preview (with 1:1, 4:5, 16:9… ratio lock), or center crop
- **Aspect ratio without cropping**: fits the image into 1:1, 9:16… filled with the background color, a color or transparency
- **Border** all around, on the sides or top and bottom, with an automatic color that blends into the background
- Resize by pixels or %, rotate, flip, brightness, contrast, saturation, temperature, sharpness,
  blur, black and white and **auto-adjust**, all with **live preview**
- **Watermark** with text or a logo, in 9 positions or tiled, with size and opacity
- **Strips EXIF metadata** (GPS, camera, date) by default

**Interface**
- In **English, Portuguese and Spanish**
- Ready-made **presets** (profile photo, story, chat, website, product, icon) plus your own
- Remembers your last settings, has **undo/redo** (Ctrl+Z) and **keyboard shortcuts** (press `?`)
- **Server-side queue**: big batches with queue position, current step, progress and a **cancel button**
- **Before × after** slider with zoom, individual download or `.zip`
- **Installable as an app** (PWA) right from the browser

## Download (Windows, no Python needed)

From the [**Releases**](https://github.com/DanielFA1/revela/releases/latest) page:

| File | What's inside |
|---|---|
| `Revela-…-windows-x64.zip` (~25 MB) | Conversion, compression, crop, adjustments and classic upscale |
| `Revela-IA-…-windows-x64.zip` | All of the above + Real-ESRGAN, FSRCNN, face restoration and background removal (on CPU) |

Extract and double-click `Revela.exe`: the browser opens by itself. Closing the black window quits Revela.

> Windows may warn about an "unknown publisher" because the executable isn't signed. Click
> *More info → Run anyway*. The build script lives in `packaging/` and the build runs publicly on GitHub Actions.

To **use the GPU**, install the Python version (below).

## Installing with Python

Requires [Python 3.10+](https://www.python.org/downloads/).

```bash
git clone https://github.com/DanielFA1/revela.git
cd revela
pip install -e .            # conversion and editing
pip install -e ".[ia]"      # + AI upscale, faces and background
```

> **Tip:** without a GPU, install the CPU-only PyTorch first — it's much smaller:
> `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`

### Using the GPU

Revela detects the GPU on its own; the AI section of the interface shows "GPU accelerated".

| GPU | What to install |
|---|---|
| **NVIDIA** | `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128` — install **both together** from that index, otherwise PyPI's `torchvision` won't match the CUDA `torch`. For backgrounds: `pip install onnxruntime-gpu` (instead of `onnxruntime`). |
| **AMD / Intel (Windows)** | `pip install torch-directml` and `pip install onnxruntime-directml` |
| **Apple Silicon** | nothing: PyTorch on Mac already uses MPS |

On a GTX 1660 SUPER, a 4× Real-ESRGAN upscale of a 512×512 image drops from ~2.9 s (CPU) to ~1.0 s.
To force the CPU: `REVELA_DEVICE=cpu`.

## Usage

```bash
python -m revela --abrir
```

On Windows, just double-click **`iniciar.bat`**. Then click **Install app** in the browser to get
Revela in your start menu.

AI models are downloaded the first time each feature is used (Real-ESRGAN ~5 MB, background ~180 MB,
faces ~350 MB) and verified with SHA-256. The interface tells you beforehand.

### Options

| Command line | Environment variable | Default | |
|---|---|---|---|
| `--host` | `REVELA_HOST` | `127.0.0.1` | `0.0.0.0` allows other devices on your network |
| `--port` | `REVELA_PORT` | `5000` | if taken, the next free one is used |
| `--abrir` / `--sem-abrir` | | | open (or don't) the browser on start |
| `--dev` | | | development mode (reloads on save) |
| | `REVELA_DEVICE` | `auto` | `cpu`, `cuda`, `mps` or `directml` |
| | `REVELA_WORKERS` | `2` | images processed at the same time |
| | `REVELA_FILA_MAX` | `200` | tasks accepted waiting in the queue |
| | `REVELA_RESULTADO_MIN` | `15` | minutes a result that wasn't downloaded stays in memory |
| | `REVELA_MODELS_DIR` | `./models` | where to keep models (in the `.exe`: `%LOCALAPPDATA%\Revela\models`) |
| | `REVELA_MAX_UPLOAD_MB` | `500` | maximum upload size |
| | `REVELA_MAX_ENTRADA_MP` | `100` | maximum megapixels of an input image |
| | `REVELA_MAX_SAIDA_MP` | `64` | maximum megapixels of a result |

### API

Everything the interface does is available over HTTP. The simplest way is synchronous:

```bash
curl -F imagens=@photo.jpg -F formato=WEBP -F escala=2 -F metodo=realesrgan \
     http://localhost:5000/processar -o photo.webp
```

For big batches, use the **queue** (it's what the interface uses):

```bash
curl -F imagem=@photo.jpg -F escala=4 -F corte=0.25,0,0.5,1 http://localhost:5000/tarefas
# → {"id": "…", "status": "fila", "posicao": 3, …}
curl http://localhost:5000/tarefas/<id>              # status, step, progress
curl http://localhost:5000/tarefas/<id>/resultado -o out.png
curl -X DELETE http://localhost:5000/tarefas/<id>    # cancel
```

Error messages follow the `Accept-Language` header (pt, en, es). Every parameter is in
`revela/pipeline.py` (`Opcoes` class); `corte` is `x,y,width,height` as fractions (0–1) of the original image.
A logo watermark is sent as a file in the `marca_logo` field:

```bash
curl -F imagens=@photo.jpg -F marca=logo -F marca_logo=@logo.png -F marca_pos=br \
     -F proporcao=1:1 -F proporcao_modo=completar http://localhost:5000/processar -o photo.png
```

## Privacy

- No file is ever written to disk: everything is processed in memory and returned. Queue results are
  dropped once downloaded, canceled, or after `REVELA_RESULTADO_MIN` minutes.
- Responses carrying images are sent with `Cache-Control: no-store`, and the service worker never stores them.
- The page loads nothing from outside (fonts and icons are served locally).
- Your settings, presets and watermark logo (if up to 1.5 MB) are kept only in your browser
  (`localStorage`) for your next visit. None of it goes to the server.
- The only outside connection is downloading AI models, from each project's official repository.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) (in Portuguese — PRs in English are welcome too), including how
to add a language. Bugs and ideas are welcome in the [issues](https://github.com/DanielFA1/revela/issues).

## License

Code under [MIT](LICENSE). AI models have their own licenses: see [docs/MODELOS.md](docs/MODELOS.md).
