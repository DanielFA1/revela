<div align="center">

# Revela

**Convierte, amplía y restaura imágenes — 100% en tu computadora.**
Sin anuncios, sin colas de sitios web, sin registro, sin guardar nada.

[Português](README.md) · [English](README.en.md) · **Español**

[![CI](https://github.com/DanielFA1/revela/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielFA1/revela/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/DanielFA1/revela)](https://github.com/DanielFA1/revela/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Licencia](https://img.shields.io/badge/licencia-MIT-green)

![Interfaz de Revela](docs/preview.png)

</div>

¿Cansado de sitios de conversión con anuncio sobre anuncio, esperas artificiales y límites de archivos
— para algo que tarda menos de un segundo? Revela funciona en local y entrega al instante. Además amplía,
restaura rostros y quita fondos con IA, también en local — y en la GPU, si tienes una.

## Qué hace

**Conversión**
- PNG, JPG, WEBP, **AVIF**, GIF, TIFF, BMP, **ICO** y **PDF** (varias imágenes se convierten en un solo PDF)
- Abre **HEIC** del iPhone, TIFF, GIF y todo lo que Pillow lee
- **GIF y WEBP animados** siguen animados (en GIF, WEBP o PNG), con todas las ediciones en cada fotograma
- **Comprimir hasta X KB**: encuentra la mejor calidad que cabe en el tamaño que quieres
- **Nombre de los archivos**: prefijo, sufijo o numeración en lote (`viaje_01`, `viaje_02`…)

**IA (opcional, local)**
- **Ampliación 2×/3×/4×** — Real-ESRGAN (la mejor), FSRCNN (rápida) o Lanczos (sin IA)
- **Restaurar rostros** — GFPGAN 1.4, ideal para fotos antiguas o borrosas
- **Quitar fondo** — ISNet, transparente o de un color sólido
- **GPU**: NVIDIA (CUDA), Apple (MPS) o AMD/Intel en Windows (DirectML), con vuelta automática a la CPU

**Edición**
- **Recorte manual** arrastrando el área en la vista previa (con bloqueo de proporción 1:1, 4:5, 16:9…), o recorte centrado
- **Proporción sin recortar**: completa la imagen hasta 1:1, 9:16… con el color del fondo, un color o transparencia
- **Borde** alrededor, en los laterales o arriba y abajo, con color automático que se funde con el fondo
- Redimensionar por píxeles o %, girar, voltear, brillo, contraste, saturación, temperatura, nitidez,
  desenfoque, blanco y negro y **auto-ajuste**, todo con **vista previa en vivo**
- **Marca de agua** de texto o logo, en 9 posiciones o en mosaico, con tamaño y opacidad
- **Quita los metadatos EXIF** (GPS, cámara, fecha) por defecto

**Interfaz**
- En **español, portugués e inglés**
- **Ajustes rápidos** listos (foto de perfil, story, WhatsApp, web, producto, icono) y los tuyos propios
- Recuerda tu última configuración, tiene **deshacer/rehacer** (Ctrl+Z) y **atajos de teclado** (pulsa `?`)
- **Cola en el servidor**: lotes grandes con posición en la cola, paso actual, progreso y **botón de cancelar**
- Comparador **antes × después** con lupa, descarga individual o `.zip`
- **Instalable como app** (PWA) desde el navegador

## Descargar (Windows, sin instalar Python)

En la página de [**Releases**](https://github.com/DanielFA1/revela/releases/latest):

| Archivo | Qué incluye |
|---|---|
| `Revela-…-windows-x64.zip` (~25 MB) | Conversión, compresión, recorte, ajustes y ampliación clásica |
| `Revela-IA-…-windows-x64.zip` | Todo lo anterior + Real-ESRGAN, FSRCNN, restauración de rostros y quitar fondo (en la CPU) |

Extrae y haz doble clic en `Revela.exe`: el navegador se abre solo. Cerrar la ventana negra cierra Revela.

> Windows puede avisar de "editor desconocido" porque el ejecutable no está firmado. Haz clic en
> *Más información → Ejecutar de todas formas*. El script de compilación está en `packaging/` y la
> compilación se hace públicamente en GitHub Actions.

Para **usar la GPU**, instala la versión Python (abajo).

## Instalación con Python

Requiere [Python 3.10+](https://www.python.org/downloads/).

```bash
git clone https://github.com/DanielFA1/revela.git
cd revela
pip install -e .            # conversión y edición
pip install -e ".[ia]"      # + ampliación, rostros y fondo con IA
```

> **Consejo:** sin GPU, instala antes PyTorch solo-CPU, que es mucho más pequeño:
> `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`

### Usar la GPU

Revela detecta la GPU solo; la sección IA de la interfaz muestra "Acelerado por GPU".

| GPU | Qué instalar |
|---|---|
| **NVIDIA** | `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128` — instala **los dos juntos** desde ese índice; si no, el `torchvision` de PyPI no coincide con el `torch` CUDA. Para el fondo: `pip install onnxruntime-gpu` (en lugar de `onnxruntime`). |
| **AMD / Intel (Windows)** | `pip install torch-directml` y `pip install onnxruntime-directml` |
| **Apple Silicon** | nada: PyTorch en Mac ya usa MPS |

En una GTX 1660 SUPER, ampliar 4× con Real-ESRGAN una imagen de 512×512 baja de ~2,9 s (CPU) a ~1,0 s.
Para forzar la CPU: `REVELA_DEVICE=cpu`.

## Uso

```bash
python -m revela --abrir
```

En Windows, basta con hacer doble clic en **`iniciar.bat`**. Luego, en el navegador, haz clic en
**Instalar app** para tener Revela en el menú inicio.

Los modelos de IA se descargan la primera vez que se usa cada función (Real-ESRGAN ~5 MB, fondo ~180 MB,
rostros ~350 MB) y se verifican con SHA-256. La interfaz avisa antes.

### Opciones

| Línea de comandos | Variable de entorno | Por defecto | |
|---|---|---|---|
| `--host` | `REVELA_HOST` | `127.0.0.1` | `0.0.0.0` permite otros dispositivos de la red |
| `--port` | `REVELA_PORT` | `5000` | si está ocupado, usa el siguiente libre |
| `--abrir` / `--sem-abrir` | | | abre (o no) el navegador al iniciar |
| `--dev` | | | modo desarrollo (recarga al guardar) |
| | `REVELA_DEVICE` | `auto` | `cpu`, `cuda`, `mps` o `directml` |
| | `REVELA_WORKERS` | `2` | imágenes procesadas a la vez |
| | `REVELA_FILA_MAX` | `200` | tareas aceptadas esperando en la cola |
| | `REVELA_RESULTADO_MIN` | `15` | minutos que un resultado no descargado queda en memoria |
| | `REVELA_MODELS_DIR` | `./models` | dónde guardar los modelos (en el `.exe`: `%LOCALAPPDATA%\Revela\models`) |
| | `REVELA_MAX_UPLOAD_MB` | `500` | tamaño máximo de un envío |
| | `REVELA_MAX_ENTRADA_MP` | `100` | megapíxeles máximos de la imagen enviada |
| | `REVELA_MAX_SAIDA_MP` | `64` | megapíxeles máximos del resultado |

### API

Todo lo que hace la interfaz está disponible por HTTP. Lo más simple es síncrono:

```bash
curl -F imagens=@foto.jpg -F formato=WEBP -F escala=2 -F metodo=realesrgan \
     http://localhost:5000/processar -o foto.webp
```

Para lotes grandes, usa la **cola** (es lo que usa la interfaz):

```bash
curl -F imagem=@foto.jpg -F escala=4 -F corte=0.25,0,0.5,1 http://localhost:5000/tarefas
# → {"id": "…", "status": "fila", "posicao": 3, …}
curl http://localhost:5000/tarefas/<id>              # estado, paso, progreso
curl http://localhost:5000/tarefas/<id>/resultado -o salida.png
curl -X DELETE http://localhost:5000/tarefas/<id>    # cancela
```

Los mensajes de error siguen el encabezado `Accept-Language` (pt, en, es). Todos los parámetros están
en `revela/pipeline.py` (clase `Opcoes`); `corte` es `x,y,ancho,alto` en fracciones (0–1) de la imagen original.
La marca de agua con logo se envía como archivo en el campo `marca_logo`:

```bash
curl -F imagens=@foto.jpg -F marca=logo -F marca_logo=@logo.png -F marca_pos=br \
     -F proporcao=1:1 -F proporcao_modo=completar http://localhost:5000/processar -o foto.png
```

## Privacidad

- Ningún archivo se escribe en disco: todo se procesa en memoria y se devuelve. Los resultados de la
  cola se borran al descargarse, cancelarse o tras `REVELA_RESULTADO_MIN` minutos.
- Las respuestas con imágenes llevan `Cache-Control: no-store` y el service worker nunca las guarda.
- La página no carga nada externo (fuentes e iconos se sirven en local).
- Tu configuración, tus ajustes rápidos y el logo de la marca de agua (si pesa hasta 1,5 MB) se guardan
  solo en tu navegador (`localStorage`) para la próxima visita. Nada de eso va al servidor.
- La única conexión externa es la descarga de los modelos de IA, desde el repositorio oficial de cada uno.

## Contribuir

Mira el [CONTRIBUTING.md](CONTRIBUTING.md) (en portugués — los PR en español también son bienvenidos),
incluido cómo añadir un idioma. Errores e ideas son bienvenidos en los [issues](https://github.com/DanielFA1/revela/issues).

## Licencia

Código bajo [MIT](LICENSE). Los modelos de IA tienen sus propias licencias: ver [docs/MODELOS.md](docs/MODELOS.md).
