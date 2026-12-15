<div align="center">

# Revela

**Converta, amplie e restaure imagens — 100% no seu computador.**
Sem anúncios, sem fila de site, sem cadastro, sem nada salvo.

**Português** · [English](README.en.md) · [Español](README.es.md)

[![CI](https://github.com/DanielFA1/revela/actions/workflows/ci.yml/badge.svg)](https://github.com/DanielFA1/revela/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/DanielFA1/revela)](https://github.com/DanielFA1/revela/releases/latest)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

![Interface do Revela](docs/preview.png)

</div>

Cansado de site de conversão com anúncio em cima de anúncio, delay artificial e limite de arquivos —
pra algo que leva menos de um segundo? O Revela roda local e entrega na hora. E ainda faz upscale,
restaura rostos e remove fundo com IA, também local — e na GPU, se você tiver uma.

## O que faz

**Conversão**
- PNG, JPG, WEBP, **AVIF**, GIF, TIFF, BMP, **ICO** e **PDF** (várias imagens viram um PDF só)
- Abre **HEIC** do iPhone, TIFF, GIF e o resto que o Pillow lê
- **GIF e WEBP animados** continuam animados (em GIF, WEBP ou PNG), com todas as edições em cada quadro
- **Comprimir até X KB**: acha a melhor qualidade que cabe no tamanho que você quer
- **Nome dos arquivos**: prefixo, sufixo ou numeração em lote (`viagem_01`, `viagem_02`…)

**IA (opcional, local)**
- **Upscale 2×/3×/4×** — Real-ESRGAN (melhor), FSRCNN (rápido) ou Lanczos (sem IA)
- **Restaurar rostos** — GFPGAN 1.4, ótimo para fotos antigas ou borradas
- **Remover fundo** — ISNet, deixa transparente ou com cor sólida
- **GPU**: NVIDIA (CUDA), Apple (MPS) ou AMD/Intel no Windows (DirectML), com volta automática para a CPU

**Edição**
- **Corte manual** arrastando a área na prévia (com trava de proporção 1:1, 4:5, 16:9…), ou corte centralizado
- **Proporção sem cortar**: completa a imagem até 1:1, 9:16… com a cor do fundo, uma cor ou transparente
- **Borda** em volta, nas laterais ou em cima e embaixo, com cor automática que se mistura ao fundo
- Redimensionar por pixels ou %, girar, espelhar, brilho, contraste, saturação, temperatura, nitidez,
  desfoque, preto e branco e **auto-ajuste**, tudo com **prévia ao vivo**
- **Marca d'água** de texto ou logo, em 9 posições ou em mosaico, com tamanho e opacidade
- **Remove metadados EXIF** (GPS, câmera, data) por padrão

**Interface**
- Em **português, inglês e espanhol**
- **Predefinições** prontas (foto de perfil, story, WhatsApp, site, produto, ícone) e as suas próprias
- Lembra as últimas configurações, tem **desfazer/refazer** (Ctrl+Z) e **atalhos de teclado** (tecle `?`)
- **Fila no servidor**: lotes grandes com posição na fila, etapa atual, progresso e **botão de cancelar**
- Comparador **antes × depois** com lupa, download individual ou `.zip`
- **Instalável como app** (PWA) direto do navegador

## Baixar (Windows, sem instalar Python)

Na página de [**Releases**](https://github.com/DanielFA1/revela/releases/latest):

| Arquivo | O que tem |
|---|---|
| `Revela-…-windows-x64.zip` (~25 MB) | Conversão, compressão, corte, ajustes e upscale clássico |
| `Revela-IA-…-windows-x64.zip` | Tudo acima + Real-ESRGAN, FSRCNN, restauração de rostos e remoção de fundo (na CPU) |

Extraia e dê dois cliques em `Revela.exe`: o navegador abre sozinho. Fechar a janela preta encerra o Revela.

> O Windows pode avisar "editor desconhecido" porque o executável não é assinado. Clique em
> *Mais informações → Executar assim mesmo*. O código que gera o executável está em `packaging/` e
> o build roda no GitHub Actions, à vista de todos.

Para **usar a GPU**, instale pela versão Python (abaixo).

## Instalação com Python

Precisa de [Python 3.10+](https://www.python.org/downloads/).

```bash
git clone https://github.com/DanielFA1/revela.git
cd revela
pip install -e .            # conversão e edição
pip install -e ".[ia]"      # + upscale, rostos e fundo com IA
```

> **Dica:** sem GPU, instale antes o PyTorch só-CPU, que é bem menor:
> `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`

### Usando a GPU

O Revela detecta a GPU sozinho; a interface mostra "Acelerado por GPU" na seção IA.

| GPU | O que instalar |
|---|---|
| **NVIDIA** | `pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128` — instale os **dois juntos** desse índice, senão o `torchvision` do PyPI não casa com o `torch` CUDA. Para o fundo: `pip install onnxruntime-gpu` (no lugar do `onnxruntime`). |
| **AMD / Intel (Windows)** | `pip install torch-directml` e `pip install onnxruntime-directml` |
| **Apple Silicon** | nada: o PyTorch do Mac já usa MPS |

Numa GTX 1660 SUPER, o Real-ESRGAN 4× de uma imagem 512×512 cai de ~2,9 s (CPU) para ~1,0 s.
Para forçar a CPU: `REVELA_DEVICE=cpu`.

## Uso

```bash
python -m revela --abrir
```

No Windows, é só dar dois cliques em **`iniciar.bat`**. Depois, no navegador, clique em
**Instalar app** para ter o Revela no menu iniciar.

Os modelos de IA são baixados no primeiro uso de cada recurso (Real-ESRGAN ~5 MB, fundo ~180 MB,
rostos ~350 MB) e conferidos por SHA-256. A interface avisa antes.

### Opções

| Linha de comando | Variável de ambiente | Padrão | |
|---|---|---|---|
| `--host` | `REVELA_HOST` | `127.0.0.1` | `0.0.0.0` libera para outros aparelhos da rede |
| `--port` | `REVELA_PORT` | `5000` | se estiver ocupada, usa a próxima livre |
| `--abrir` / `--sem-abrir` | | | abre (ou não) o navegador ao iniciar |
| `--dev` | | | modo desenvolvimento (recarrega ao salvar) |
| | `REVELA_DEVICE` | `auto` | `cpu`, `cuda`, `mps` ou `directml` |
| | `REVELA_WORKERS` | `2` | imagens processadas ao mesmo tempo |
| | `REVELA_FILA_MAX` | `200` | tarefas aceitas esperando na fila |
| | `REVELA_RESULTADO_MIN` | `15` | minutos que um resultado não baixado fica na memória |
| | `REVELA_MODELS_DIR` | `./models` | onde guardar os modelos (no `.exe`: `%LOCALAPPDATA%\Revela\models`) |
| | `REVELA_MAX_UPLOAD_MB` | `500` | tamanho máximo de um envio |
| | `REVELA_MAX_ENTRADA_MP` | `100` | megapixels máximos da imagem enviada |
| | `REVELA_MAX_SAIDA_MP` | `64` | megapixels máximos do resultado |

### API

Tudo que a interface faz está disponível por HTTP. O jeito mais simples é síncrono:

```bash
curl -F imagens=@foto.jpg -F formato=WEBP -F escala=2 -F metodo=realesrgan \
     http://localhost:5000/processar -o foto.webp
```

Para lotes grandes, use a **fila** (é o que a interface usa):

```bash
curl -F imagem=@foto.jpg -F escala=4 -F corte=0.25,0,0.5,1 http://localhost:5000/tarefas
# → {"id": "…", "status": "fila", "posicao": 3, …}
curl http://localhost:5000/tarefas/<id>              # status, etapa, progresso
curl http://localhost:5000/tarefas/<id>/resultado -o saida.png
curl -X DELETE http://localhost:5000/tarefas/<id>    # cancela
```

Mensagens de erro vêm no idioma do cabeçalho `Accept-Language` (pt, en, es). Todos os parâmetros
estão em `revela/pipeline.py` (classe `Opcoes`); `corte` é `x,y,largura,altura` em frações (0–1)
da imagem original. A marca d'água com logo vai como arquivo no campo `marca_logo`:

```bash
curl -F imagens=@foto.jpg -F marca=logo -F marca_logo=@logo.png -F marca_pos=br \
     -F proporcao=1:1 -F proporcao_modo=completar http://localhost:5000/processar -o foto.png
```

## Privacidade

- Nenhum arquivo é gravado em disco: tudo é processado em memória e devolvido. Resultados da fila
  somem ao serem baixados, cancelados ou depois de `REVELA_RESULTADO_MIN` minutos.
- As respostas com imagens vão com `Cache-Control: no-store`, e o service worker nunca as guarda.
- A página não carrega nada de fora (fontes e ícones são servidos localmente).
- Suas configurações, predefinições e o logo da marca d'água (se tiver até 1,5 MB) ficam guardados
  só no seu navegador (`localStorage`), para a próxima visita. Nada disso vai para o servidor.
- A única conexão externa é o download dos modelos de IA, do repositório oficial de cada um.

## Contribuindo

Veja o [CONTRIBUTING.md](CONTRIBUTING.md) — inclusive como adicionar um idioma. Bugs e ideias são
bem-vindos nas [issues](https://github.com/DanielFA1/revela/issues).

## Licença

Código sob [MIT](LICENSE). Os modelos de IA têm licenças próprias: veja [docs/MODELOS.md](docs/MODELOS.md).
