"""Pipeline de processamento: tudo que acontece com uma imagem entre o upload e o download."""
import io
from dataclasses import dataclass, replace

from PIL import Image, ImageEnhance, ImageOps

from . import ia
from .config import config
from .i18n import Erro
from .ia.util import juntar_alpha, normalizar_modo, separar_alpha
from .progresso import reportar

try:  # fotos de iPhone (HEIC/HEIF)
    from pillow_heif import register_heif_opener
    register_heif_opener()
    TEM_HEIF = True
except ImportError:
    TEM_HEIF = False

EXTENSOES = {'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp', 'AVIF': 'avif', 'BMP': 'bmp',
             'ICO': 'ico', 'GIF': 'gif', 'TIFF': 'tiff', 'HEIF': 'heic', 'PDF': 'pdf'}
MIMES = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp', 'AVIF': 'image/avif',
         'BMP': 'image/bmp', 'ICO': 'image/x-icon', 'GIF': 'image/gif', 'TIFF': 'image/tiff',
         'HEIF': 'image/heic', 'PDF': 'application/pdf'}
FORMATOS_SAIDA = {'ORIGINAL', 'PNG', 'JPEG', 'WEBP', 'AVIF', 'BMP', 'ICO', 'PDF'}
COM_PERDA = {'JPEG', 'WEBP', 'AVIF', 'HEIF'}
SEM_ALPHA = {'JPEG', 'BMP', 'PDF'}
PROPORCOES = {'1:1': 1, '4:3': 4 / 3, '3:4': 3 / 4, '3:2': 3 / 2, '2:3': 2 / 3,
              '16:9': 16 / 9, '9:16': 9 / 16, '4:5': 4 / 5}


@dataclass
class Opcoes:
    formato: str = 'PNG'
    qualidade: int = 90
    alvo_kb: int = 0                # 0 = sem limite
    remover_metadados: bool = True
    # geometria
    rotacao: int = 0                # 0/90/180/270, sentido horário
    espelhar_h: bool = False
    espelhar_v: bool = False
    proporcao: str = ''             # '' = livre
    corte: tuple | None = None      # corte manual (x, y, largura, altura) em frações da imagem original
    redim_modo: str = ''            # '', 'px', 'pct'
    largura: int = 0
    altura: int = 0
    percentual: int = 100
    # ajustes
    brilho: float = 1.0
    contraste: float = 1.0
    saturacao: float = 1.0
    # IA
    escala: int = 1
    metodo: str = 'realesrgan'
    nitidez: float = 0.4
    rostos: bool = False
    remover_fundo: bool = False
    fundo: str = ''                 # '' = transparente, ou '#rrggbb'

    @classmethod
    def do_form(cls, f):
        def num(k, padrao, tipo=int, lo=None, hi=None):
            try:
                v = tipo(f.get(k, padrao) or padrao)
            except (TypeError, ValueError):
                raise Erro('valor_invalido', campo=k) from None
            if lo is not None:
                v = max(lo, v)
            if hi is not None:
                v = min(hi, v)
            return v

        def flag(k):
            return f.get(k, '0') in ('1', 'true', 'on')

        o = cls(
            formato=f.get('formato', 'PNG').upper(),
            qualidade=num('qualidade', 90, int, 1, 100),
            alvo_kb=num('alvo_kb', 0, int, 0, 100_000),
            remover_metadados=f.get('remover_metadados', '1') in ('1', 'true', 'on'),
            rotacao=num('rotacao', 0) % 360,
            espelhar_h=flag('espelhar_h'),
            espelhar_v=flag('espelhar_v'),
            proporcao=f.get('proporcao', ''),
            redim_modo=f.get('redim_modo', ''),
            largura=num('largura', 0, int, 0, 20000),
            altura=num('altura', 0, int, 0, 20000),
            percentual=num('percentual', 100, int, 1, 1000),
            brilho=num('brilho', 1.0, float, 0, 3),
            contraste=num('contraste', 1.0, float, 0, 3),
            saturacao=num('saturacao', 1.0, float, 0, 3),
            escala=num('escala', 1, int, 1, 4),
            metodo=f.get('metodo', 'realesrgan'),
            nitidez=num('nitidez', 0.4, float, 0, 1),
            rostos=flag('rostos'),
            remover_fundo=flag('remover_fundo'),
            fundo=f.get('fundo', ''),
            corte=ler_corte(f.get('corte', '')),
        )
        if o.formato not in FORMATOS_SAIDA:
            raise Erro('formato_invalido', formato=o.formato[:20])
        if o.proporcao and o.proporcao not in PROPORCOES:
            raise Erro('proporcao_invalida', proporcao=o.proporcao[:20])
        if o.fundo and not (len(o.fundo) == 7 and o.fundo.startswith('#')):
            raise Erro('cor_invalida')
        return o

    def com_corte(self, texto):
        """Cópia com o corte manual de um arquivo específico (vazio = mantém o atual)."""
        return replace(self, corte=ler_corte(texto)) if texto else self


def ler_corte(texto):
    """'x,y,w,h' em frações (0–1) da imagem original, antes de girar/espelhar."""
    if not texto:
        return None
    try:
        x, y, w, h = (float(v) for v in texto.split(','))
    except ValueError:
        raise Erro('corte_invalido') from None
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1.0001 and y + h <= 1.0001):
        raise Erro('corte_invalido')
    if (x, y, w, h) == (0, 0, 1, 1):
        return None
    return x, y, w, h


def _cortar_manual(img, corte):
    x, y, cw, ch = corte
    w, h = img.size
    x0, y0 = round(x * w), round(y * h)
    x1, y1 = min(w, max(x0 + 1, round((x + cw) * w))), min(h, max(y0 + 1, round((y + ch) * h)))
    return img.crop((x0, y0, x1, y1))


# ---------------------------------------------------------------- etapas

def _cortar_proporcao(img, prop):
    alvo = PROPORCOES[prop]
    w, h = img.size
    if w / h > alvo:
        nw = round(h * alvo)
        x = (w - nw) // 2
        return img.crop((x, 0, x + nw, h))
    nh = round(w / alvo)
    y = (h - nh) // 2
    return img.crop((0, y, w, y + nh))


def _redimensionar(img, o):
    w, h = img.size
    if o.redim_modo == 'pct' and o.percentual != 100:
        nw, nh = round(w * o.percentual / 100), round(h * o.percentual / 100)
    elif o.redim_modo == 'px' and (o.largura or o.altura):
        if o.largura and o.altura:   # cabe dentro da caixa, mantendo proporção
            f = min(o.largura / w, o.altura / h)
        else:
            f = o.largura / w if o.largura else o.altura / h
        nw, nh = round(w * f), round(h * f)
    else:
        return img
    nw, nh = max(1, nw), max(1, nh)
    if nw * nh / 1e6 > config.max_saida_mp:
        raise Erro('limite_saida', w=nw, h=nh, limite=config.max_saida_mp)
    return img.resize((nw, nh), Image.LANCZOS)


def _ajustar(img, o):
    if (o.brilho, o.contraste, o.saturacao) == (1.0, 1.0, 1.0):
        return img
    rgb, alpha = separar_alpha(img)
    if o.brilho != 1.0:
        rgb = ImageEnhance.Brightness(rgb).enhance(o.brilho)
    if o.contraste != 1.0:
        rgb = ImageEnhance.Contrast(rgb).enhance(o.contraste)
    if o.saturacao != 1.0:
        rgb = ImageEnhance.Color(rgb).enhance(o.saturacao)
    return juntar_alpha(rgb, alpha)


def _achatar(img, cor=(255, 255, 255)):
    """Remove a transparência pintando um fundo sólido."""
    if img.mode != 'RGBA':
        return img.convert('RGB')
    fundo = Image.new('RGB', img.size, cor)
    fundo.paste(img, mask=img.getchannel('A'))
    return fundo


def processar(img, o, info):
    """Aplica todas as etapas na ordem certa. `info` recebe dados para a interface."""
    info['antes'] = f'{img.width}x{img.height}'
    reportar('preparando')
    img = normalizar_modo(ImageOps.exif_transpose(img))

    # 1. geometria e ajustes (o corte manual vale para a imagem como o usuário a vê antes de girar)
    if o.corte:
        img = _cortar_manual(img, o.corte)
    if o.rotacao:
        img = img.rotate(-o.rotacao, expand=True)
    if o.espelhar_h:
        img = ImageOps.mirror(img)
    if o.espelhar_v:
        img = ImageOps.flip(img)
    if o.proporcao and not o.corte:
        img = _cortar_proporcao(img, o.proporcao)
    img = _ajustar(img, o)

    # 2. IA — upscale antes dos rostos: assim o GFPGAN trabalha numa área maior
    if o.escala > 1:
        reportar('upscale')
        img, info['metodo'] = ia.upscale.upscale(img, o.escala, o.metodo, o.nitidez)
    if o.rostos:
        reportar('rostos')
        img, info['rostos'] = ia.rostos.restaurar(img)
    if o.remover_fundo:
        reportar('fundo')
        img = ia.fundo.remover(img)
        if o.fundo:
            cor = tuple(int(o.fundo[i:i + 2], 16) for i in (1, 3, 5))
            img = _achatar(img, cor)

    # 3. tamanho final
    return _redimensionar(img, o)


# ---------------------------------------------------------------- salvar

def _salvar(img, fmt, qualidade, extras):
    buf = io.BytesIO()
    opts = dict(extras)
    if fmt in COM_PERDA:
        opts['quality'] = qualidade
    if fmt == 'PNG':
        opts['optimize'] = True
    if fmt == 'WEBP':
        opts['method'] = 5
    if fmt == 'ICO':
        opts['sizes'] = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(img.size)] or [(16, 16)]
    img.save(buf, format=fmt, **opts)
    return buf.getvalue()


def salvar(img, fmt, o, metadados, info):
    """Codifica a imagem. Se houver alvo de tamanho, procura a melhor qualidade que cabe."""
    reportar('salvando')
    if fmt in SEM_ALPHA:
        img = _achatar(img)
    if fmt == 'ICO' and max(img.size) > 256:
        img = img.copy()
        img.thumbnail((256, 256), Image.LANCZOS)

    extras = {}
    if metadados.get('icc_profile') and fmt not in ('BMP', 'ICO'):
        extras['icc_profile'] = metadados['icc_profile']  # perfil de cor não é dado pessoal
    if not o.remover_metadados and metadados.get('exif') and fmt in ('JPEG', 'WEBP', 'PNG', 'AVIF', 'HEIF', 'TIFF'):
        extras['exif'] = metadados['exif']

    dados = _salvar(img, fmt, o.qualidade, extras)
    alvo = o.alvo_kb * 1024
    if not alvo or len(dados) <= alvo:
        info['qualidade'] = o.qualidade if fmt in COM_PERDA else ''
        return dados

    # --- compressão até o tamanho desejado ---
    melhor, q_melhor = None, None
    atual = img
    for _ in range(10):  # se nem a menor qualidade couber, reduz a resolução e tenta de novo
        if fmt in COM_PERDA:
            lo, hi = 5, o.qualidade
            while lo <= hi:
                q = (lo + hi) // 2
                d = _salvar(atual, fmt, q, extras)
                if len(d) <= alvo:
                    melhor, q_melhor, lo = d, q, q + 1
                else:
                    hi = q - 1
        elif fmt == 'PNG':
            pal = atual.quantize(256, method=Image.Quantize.FASTOCTREE) if atual.mode == 'RGBA' \
                else atual.quantize(256)
            d = _salvar(pal, fmt, 0, extras)
            if len(d) <= alvo:
                melhor, q_melhor = d, 'paleta 256 cores'
        if melhor:
            break
        atual = atual.resize((max(1, int(atual.width * .85)), max(1, int(atual.height * .85))), Image.LANCZOS)

    if not melhor:
        raise Erro('alvo_impossivel', kb=o.alvo_kb)
    info['qualidade'] = q_melhor
    if atual is not img:
        info['depois'] = f'{atual.width}x{atual.height}'
        info['reduzida'] = '1'
    return melhor


def verificar_tamanho(img):
    """Recusa imagens gigantes antes de decodificar (o cabeçalho já traz as dimensões)."""
    mp = img.width * img.height / 1e6
    if mp > config.max_entrada_mp:
        raise Erro('limite_entrada', w=img.width, h=img.height, mp=f'{mp:.0f}', limite=config.max_entrada_mp)


def abrir(arquivo):
    img = Image.open(arquivo)
    verificar_tamanho(img)
    img.load()
    exif = img.getexif()
    if exif:
        exif[0x0112] = 1  # a rotação já é aplicada nos pixels (exif_transpose)
    meta = {'exif': exif.tobytes() if exif else None,
            'icc_profile': img.info.get('icc_profile'), 'formato': img.format}
    return img, meta


def formato_saida(o, meta):
    fmt = o.formato
    if fmt == 'ORIGINAL':
        fmt = meta['formato'] if meta['formato'] in EXTENSOES and meta['formato'] != 'PDF' else 'PNG'
        if fmt == 'HEIF' and not TEM_HEIF:
            fmt = 'JPEG'
    return fmt


def executar(arquivo, o):
    """Abre, processa e codifica um arquivo. Retorna (bytes, formato, info)."""
    info = {}
    img, meta = abrir(arquivo)
    img = processar(img, o, info)
    info.setdefault('depois', f'{img.width}x{img.height}')
    fmt = formato_saida(o, meta)
    return salvar(img, fmt, o, meta, info), fmt, info


def gerar_pdf(imagens):
    paginas = [_achatar(i) for i in imagens]
    buf = io.BytesIO()
    paginas[0].save(buf, format='PDF', save_all=True, append_images=paginas[1:], resolution=150)
    return buf.getvalue()


def miniatura(arquivo, lado=1024):
    """JPEG reduzido para o navegador mostrar formatos que ele não abre (HEIC, TIFF…)."""
    img = Image.open(arquivo)
    verificar_tamanho(img)
    img = ImageOps.exif_transpose(img)
    img = normalizar_modo(img)
    img.thumbnail((lado, lado), Image.LANCZOS)
    buf = io.BytesIO()
    _achatar(img, (240, 236, 228)).save(buf, format='JPEG', quality=85)
    return buf.getvalue(), f'{img.width}x{img.height}'
